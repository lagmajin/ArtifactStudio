"""Phase 2/3 参照プロトタイプ: 標準RCカスケードマージとHRC短区間再利用.

場の定義: 放射係数 j(x)（単位長あたりの放射、source フィールド）と sigma_t(x) を
ピクセルグリッド上に持ち、レイ行進は中点サンプリング＋Beer区間（厳密解）の
逐次結合で行う。区間放射はチャンネル毎に
  L_seg = (j / sigma) * (1 - exp(-sigma*ds))   (sigma > 0)
  L_seg = j * ds                                (sigma = 0 の極限)
であり、平衡源輝度 S = j/sigma を使う Phase 1 の segment_interval と同一モデルである。
Brute-force は全方向レイの直接行進による参照定義であり、
RC は階層プローブ区間のマージ、HRC-lite は短区間キャッシュの結合で近似する。
3者は同じ放射モデルの下で比較され、画質指標は同一の意味付けで出す。

限界 (THEORY.md §7, PHASE2_RC_HRC_RESULTS.md):
- これは論文の定数・レイアウトを再現したものではなく、カスケードマージ構造の
  簡略化参照実装である。
- 方向積分は等間隔角度クォドラチャであり、正規化は全手法共通の便宜定義。
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field as dc_field

Vec3 = tuple[float, float, float]
ZERO: Vec3 = (0.0, 0.0, 0.0)
ONE: Vec3 = (1.0, 1.0, 1.0)


def combine_t(a_l: Vec3, a_t: Vec3, b_l: Vec3, b_t: Vec3) -> tuple[Vec3, Vec3]:
    return (
        (a_l[0] + a_t[0] * b_l[0], a_l[1] + a_t[1] * b_l[1], a_l[2] + a_t[2] * b_l[2]),
        (a_t[0] * b_t[0], a_t[1] * b_t[1], a_t[2] * b_t[2]),
    )


class Field:
    """source / sigma のピクセルグリッド場。範囲外はゼロ（透明・無放射）。"""

    def __init__(self, w: int, h: int) -> None:
        self.w = w
        self.h = h
        self.source: list[Vec3] = [ZERO] * (w * h)
        self.sigma: list[Vec3] = [ZERO] * (w * h)

    def set_disk(self, cx: float, cy: float, r: float, source: Vec3) -> None:
        for y in range(self.h):
            for x in range(self.w):
                if (x - cx) ** 2 + (y - cy) ** 2 <= r * r:
                    self.source[y * self.w + x] = source

    def set_rect_sigma(self, x0: int, x1: int, y0: int, y1: int, sigma: Vec3,
                       exclude: tuple[int, int, int, int] | None = None) -> None:
        for y in range(max(0, y0), min(self.h, y1 + 1)):
            for x in range(max(0, x0), min(self.w, x1 + 1)):
                if exclude is not None and exclude[0] <= x <= exclude[1] and exclude[2] <= y <= exclude[3]:
                    continue
                self.sigma[y * self.w + x] = sigma

    def global_source_max(self) -> Vec3:
        mx = my = mz = 0.0
        for s in self.source:
            mx = max(mx, s[0])
            my = max(my, s[1])
            mz = max(mz, s[2])
        return (mx, my, mz)


def march(field: Field, ox: float, oy: float, dx: float, dy: float,
          length: float, step: float = 1.0) -> tuple[Vec3, Vec3, int]:
    """レイを Beer 区間で逐次結合する。戻り値: (L, T, サンプル評価回数)。"""
    lum = ZERO
    trans = ONE
    evals = 0
    w = field.w
    h = field.h
    src_grid = field.source
    sig_grid = field.sigma
    d = 0.5 * step
    while d < length:
        ds = min(step, length - (d - 0.5 * step))
        if ds <= 0.0:
            break
        px = ox + dx * d
        py = oy + dy * d
        # 範囲外は恒等区間しか寄与しないため早期終了（場は範囲外ゼロ定義）
        if px < -0.5 or px > w - 0.5 or py < -0.5 or py > h - 0.5:
            break
        ix = int(px + 0.5)
        iy = int(py + 0.5)
        ix = 0 if ix < 0 else (w - 1 if ix >= w else ix)
        iy = 0 if iy < 0 else (h - 1 if iy >= h else iy)
        idx = iy * w + ix
        evals += 1
        source = src_grid[idx]
        sigma = sig_grid[idx]
        if source == ZERO and sigma == ZERO:
            d += step
            continue
        # Beer 区間: T = exp(-sigma*ds), L = (j/sigma)*(1-T)（sigma=0 は j*ds）
        t0 = math.exp(-sigma[0] * ds)
        t1 = math.exp(-sigma[1] * ds)
        t2 = math.exp(-sigma[2] * ds)
        l0 = source[0] * ds if sigma[0] == 0.0 else source[0] * (1.0 - t0) / sigma[0]
        l1 = source[1] * ds if sigma[1] == 0.0 else source[1] * (1.0 - t1) / sigma[1]
        l2 = source[2] * ds if sigma[2] == 0.0 else source[2] * (1.0 - t2) / sigma[2]
        lum = (
            lum[0] + trans[0] * l0,
            lum[1] + trans[1] * l1,
            lum[2] + trans[2] * l2,
        )
        trans = (trans[0] * t0, trans[1] * t1, trans[2] * t2)
        d += step
    return lum, trans, evals


def direction_set(k: int) -> list[tuple[float, float, float]]:
    return [(math.cos(2.0 * math.pi * i / k), math.sin(2.0 * math.pi * i / k),
             2.0 * math.pi * i / k) for i in range(k)]


def nearest_bin(angle: float, k: int) -> int:
    a = angle % (2.0 * math.pi)
    return int(round(a / (2.0 * math.pi) * k)) % k


def render_from_ray_interval(ray_fn, w: int, h: int, dirs, albedo: Vec3 = (0.8, 0.8, 0.8)):
    """各ピクセル・各方向に ray_fn(x, y, dir_index) -> L を適用し平均を取る。"""
    out: list[list[Vec3]] = []
    inv_k = 1.0 / len(dirs)
    for y in range(h):
        row: list[Vec3] = []
        for x in range(w):
            r = g = b = 0.0
            for di in range(len(dirs)):
                lum = ray_fn(float(x), float(y), di)
                r += lum[0]
                g += lum[1]
                b += lum[2]
            row.append((albedo[0] * r * inv_k, albedo[1] * g * inv_k, albedo[2] * b * inv_k))
        out.append(row)
    return out


def brute_render(field: Field, k_dirs: int = 32, r_max: float = 96.0, step: float = 1.0):
    dirs = direction_set(k_dirs)
    stats = {"segment_evals": 0}

    def ray_fn(x: float, y: float, di: int) -> Vec3:
        dx, dy, _ = dirs[di]
        lum, _trans, ev = march(field, x, y, dx, dy, r_max, step)
        stats["segment_evals"] += ev
        return lum

    return render_from_ray_interval(ray_fn, field.w, field.h, dirs), stats


# ---------------------------------------------------------------------------
# 標準RC簡略参照: カスケードプローブ区間の階層マージ
# ---------------------------------------------------------------------------

@dataclass
class CascadeConfig:
    s0: int = 2                 # 最細カスケードのプローブ間隔 (px)
    a0: int = 32                # 最細カスケードの方向数
    cascades: int = 4
    ell_factor: float = 4.0     # 区間長 ell_c = ell_factor * s_c
    min_dirs: int = 4


@dataclass
class Cascade:
    spacing: int
    n_dirs: int
    ell: float
    nx: int
    ny: int
    intervals: list[tuple[Vec3, Vec3]] = dc_field(default_factory=list)  # [probe][dir]
    evals: int = 0

    def sample(self, x: float, y: float, angle: float) -> tuple[Vec3, Vec3]:
        ix = int(round(x / self.spacing))
        iy = int(round(y / self.spacing))
        ix = 0 if ix < 0 else (self.nx - 1 if ix >= self.nx else ix)
        iy = 0 if iy < 0 else (self.ny - 1 if iy >= self.ny else iy)
        di = nearest_bin(angle, self.n_dirs)
        return self.intervals[(iy * self.nx + ix) * self.n_dirs + di]


def build_cascades(field: Field, cfg: CascadeConfig) -> list[Cascade]:
    """各カスケードにローカル区間（長さ ell_c）のみを格納する。

    ギャザ時はレイを ell_0 + ell_1 + ... のセグメントに分割し、順序結合する。
    構築時に次階層を畳み込んだ区間をギャザで全結合すると二重計上になる
    ことを実測で確認済みのため（PHASE2_RC_HRC_RESULTS.md）、本簡略版RCは
    セグメント分割型ギャザを採用する。論文のマージ手順そのものではない。
    """
    cascades: list[Cascade] = []
    for c in range(cfg.cascades):
        spacing = cfg.s0 * (2 ** c)
        n_dirs = max(cfg.min_dirs, cfg.a0 // (2 ** c))
        ell = cfg.ell_factor * spacing
        nx = (field.w + spacing - 1) // spacing
        ny = (field.h + spacing - 1) // spacing
        cascades.append(Cascade(spacing, n_dirs, ell, nx, ny))

    for c in range(cfg.cascades):
        casc = cascades[c]
        dirs = direction_set(casc.n_dirs)
        intervals: list[tuple[Vec3, Vec3]] = []
        for py in range(casc.ny):
            for px in range(casc.nx):
                x = float(px * casc.spacing)
                y = float(py * casc.spacing)
                for dx, dy, ang in dirs:
                    lum, trans, ev = march(field, x, y, dx, dy, casc.ell)
                    casc.evals += ev
                    intervals.append((lum, trans))
        casc.intervals = intervals
    return cascades


def rc_query_interval(cascades: list[Cascade], x: float, y: float,
                      dx: float, dy: float, angle: float) -> Vec3:
    lum = ZERO
    trans = ONE
    px, py = x, y
    for casc in cascades:
        il, it = casc.sample(px, py, angle)
        lum, trans = combine_t(lum, trans, il, it)
        px += dx * casc.ell
        py += dy * casc.ell
    return lum


def rc_render(field: Field, cascades: list[Cascade]):
    finest = cascades[0]
    dirs = direction_set(finest.n_dirs)
    stats = {
        "segment_evals": sum(c.evals for c in cascades),
        "stored_intervals": sum(c.nx * c.ny * c.n_dirs for c in cascades),
        "query_combines": field.w * field.h * finest.n_dirs * len(cascades),
    }

    def ray_fn(x: float, y: float, di: int) -> Vec3:
        dx, dy, ang = dirs[di]
        return rc_query_interval(cascades, x, y, dx, dy, ang)

    return render_from_ray_interval(ray_fn, field.w, field.h, dirs), stats


# ---------------------------------------------------------------------------
# HRC-lite: 短区間キャッシュの再利用と Sparse 枝刈り
# ---------------------------------------------------------------------------

@dataclass
class HRCache:
    k_dirs: int
    seg_len: float
    intervals: list[tuple[Vec3, Vec3]] = dc_field(default_factory=list)  # [pixel][dir]
    evals: int = 0

    def sample(self, field_w: int, x: float, y: float, di: int) -> tuple[Vec3, Vec3] | None:
        ix = int(round(x))
        iy = int(round(y))
        h = len(self.intervals) // (field_w * self.k_dirs)
        if ix < 0 or iy < 0 or ix >= field_w or iy >= h:
            return None
        return self.intervals[(iy * field_w + ix) * self.k_dirs + di]


def build_hr_cache(field: Field, k_dirs: int, seg_len: float, step: float = 1.0) -> HRCache:
    cache = HRCache(k_dirs, seg_len)
    dirs = direction_set(k_dirs)
    intervals: list[tuple[Vec3, Vec3]] = []
    for y in range(field.h):
        for x in range(field.w):
            for dx, dy, _ang in dirs:
                lum, trans, ev = march(field, float(x), float(y), dx, dy, seg_len, step)
                cache.evals += ev
                intervals.append((lum, trans))
    cache.intervals = intervals
    return cache


def hrc_ray(cache: HRCache, field_w: int, x: float, y: float, di: int,
            dirs: list[tuple[float, float, float]], total_len: float,
            global_smax: Vec3 = ZERO, abs_eps: float = 0.0,
            stats: dict | None = None) -> Vec3:
    """キャッシュ短区間を順序結合して長レイを組む。abs_eps>0 で Sparse 枝刈り。

    枝刈りバウンド: 残り区間の放射は単位長あたり最大放射 j_max から
    L_tail <= j_max * remaining を満たすため、切断誤差 <= T_acc * j_max * remaining。
    """
    dx, dy, _ = dirs[di]
    lum = ZERO
    trans = ONE
    px, py = x, y
    remaining = total_len
    while remaining > 1e-9:
        if abs_eps > 0.0:
            bound = max(trans[0] * global_smax[0], trans[1] * global_smax[1],
                        trans[2] * global_smax[2]) * remaining
            if bound < abs_eps:
                if stats is not None:
                    stats["hops_skipped"] = stats.get("hops_skipped", 0) + 1
                break
        seg = cache.sample(field_w, px, py, di)
        if seg is None:
            break
        lum, trans = combine_t(lum, trans, seg[0], seg[1])
        if stats is not None:
            stats["hops_combined"] = stats.get("hops_combined", 0) + 1
        px += dx * cache.seg_len
        py += dy * cache.seg_len
        remaining -= cache.seg_len
    return lum


def hrc_render(field: Field, cache: HRCache, total_len: float = 96.0,
               abs_eps: float = 0.0):
    dirs = direction_set(cache.k_dirs)
    smax = field.global_source_max()
    stats: dict = {"cache_evals": cache.evals, "hops_combined": 0, "hops_skipped": 0}

    def ray_fn(x: float, y: float, di: int) -> Vec3:
        return hrc_ray(cache, field.w, x, y, di, dirs, total_len, smax, abs_eps, stats)

    return render_from_ray_interval(ray_fn, field.w, field.h, dirs), stats


def compare_grids(a: list[list[Vec3]], b: list[list[Vec3]]) -> dict:
    """a を参照として b と比較する。"""
    se = 0.0
    ae = 0.0
    mx = 0.0
    n = 0
    peak = 0.0
    for y in range(len(a)):
        for x in range(len(a[0])):
            for c in range(3):
                ref = a[y][x][c]
                d = b[y][x][c] - ref
                se += d * d
                ae += abs(d)
                mx = max(mx, abs(d))
                peak = max(peak, ref)
                n += 1
    mse = se / n
    psnr = 999.0 if mse == 0.0 else 10.0 * math.log10((peak * peak) / mse)
    return {
        "mae": ae / n,
        "rmse": math.sqrt(mse),
        "max_abs": mx,
        "psnr_db_vs_peak": psnr,
        "ref_peak": peak,
        "ref_mean": sum(a[y][x][c] for y in range(len(a)) for x in range(len(a[0])) for c in range(3)) / n,
    }
