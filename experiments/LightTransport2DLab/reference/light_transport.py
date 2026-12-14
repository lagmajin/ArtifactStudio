"""2D光輸送の参照実装（純Python標準ライブラリのみ）.

区間結合モノイド (L, T) と Beer-Lambert 区間、逐次/木/prefix scan の等価性、
誤差バウンド付き切断、点光源直接光の離散参照モデルを提供する。
理論の根拠は ../THEORY.md を参照。本モジュールの点光源カーネルは
Lab参照用の離散モデルであり、物理的正解とは主張しない (THEORY.md §7)。
"""
from __future__ import annotations

import math
from dataclasses import dataclass

Vec3 = tuple[float, float, float]

ZERO: Vec3 = (0.0, 0.0, 0.0)
ONE: Vec3 = (1.0, 1.0, 1.0)


def vadd(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def vmul(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] * b[0], a[1] * b[1], a[2] * b[2])


def vscale(a: Vec3, s: float) -> Vec3:
    return (a[0] * s, a[1] * s, a[2] * s)


def vmax_abs(a: Vec3) -> float:
    return max(abs(a[0]), abs(a[1]), abs(a[2]))


def vdist_inf(a: Vec3, b: Vec3) -> float:
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]), abs(a[2] - b[2]))


@dataclass(frozen=True)
class Interval:
    """放射区間 (L, T). L: 区間内放射, T: 透過率 (チャンネル別).

    手前区間Aの後に奥区間Bを置く結合:
        L_AB = L_A + T_A * L_B
        T_AB = T_A * T_B
    """

    L: Vec3
    T: Vec3

    def __post_init__(self) -> None:
        for v in (*self.L, *self.T):
            if not math.isfinite(v):
                raise ValueError(f"non-finite interval component: {v!r}")
        for t in self.T:
            if t < 0.0 or t > 1.0 + 1e-12:
                raise ValueError(f"transmittance outside [0, 1]: {t!r}")


IDENTITY = Interval(ZERO, ONE)


def combine(a: Interval, b: Interval) -> Interval:
    """区間A（手前）と区間B（奥）の結合。非可換・結合法則あり。"""
    return Interval(vadd(a.L, vmul(a.T, b.L)), vmul(a.T, b.T))


def segment_interval(source: Vec3, sigma: Vec3, ds: float) -> Interval:
    """一定の源項 source と消衰 sigma の Beer-Lambert 区間（厳密解）.

    T = exp(-sigma * ds), L = source * (1 - T)
    """
    if ds < 0.0:
        raise ValueError("ds must be >= 0")
    if any(s < 0.0 for s in sigma):
        raise ValueError("sigma must be >= 0")
    trans = (math.exp(-sigma[0] * ds), math.exp(-sigma[1] * ds), math.exp(-sigma[2] * ds))
    lum = (
        source[0] * (1.0 - trans[0]),
        source[1] * (1.0 - trans[1]),
        source[2] * (1.0 - trans[2]),
    )
    return Interval(lum, trans)


def sequential_reduce(segments: list[Interval]) -> Interval:
    """手前から逐次結合する基準実装。"""
    acc = IDENTITY
    for seg in segments:
        acc = combine(acc, seg)
    return acc


def tree_reduce(segments: list[Interval]) -> Interval:
    """隣接ペア結合の木リダクション。順序を保ち、結果は逐次結合と一致する。"""
    if not segments:
        return IDENTITY
    level = list(segments)
    while len(level) > 1:
        nxt: list[Interval] = []
        for i in range(0, len(level) - 1, 2):
            nxt.append(combine(level[i], level[i + 1]))
        if len(level) % 2 == 1:
            nxt.append(level[-1])
        level = nxt
    return level[0]


def prefix_scan(segments: list[Interval]) -> list[Interval]:
    """包含的 prefix scan（各位置までの結合）。GPU scan の参照定義。"""
    out: list[Interval] = []
    acc = IDENTITY
    for seg in segments:
        acc = combine(acc, seg)
        out.append(acc)
    return out


def truncated_sequential(
    segments: list[Interval], source_bound: float, abs_eps: float
) -> tuple[Interval, int]:
    """誤差バウンド付き切断: 残り寄与の上限 T_acc * source_bound < abs_eps で停止.

    保証: 切断による絶対誤差は全チャンネルで < abs_eps（THEORY.md §3.4）。
    戻り値: (切断後の区間, 使用した区間数)。
    """
    if source_bound < 0.0 or abs_eps < 0.0:
        raise ValueError("bounds must be >= 0")
    acc = IDENTITY
    used = 0
    for seg in segments:
        if vmax_abs(vmul(acc.T, (source_bound, source_bound, source_bound))) < abs_eps:
            break
        acc = combine(acc, seg)
        used += 1
    return acc, used


def march_segments(sample_fn, origin: tuple[float, float], direction: tuple[float, float],
                   max_dist: float, step: float) -> list[Interval]:
    """レイを等ステップで刻み、各ステップを Beer 区間に変換する.

    sample_fn(pos) -> (source: Vec3, sigma: Vec3)。direction は単位ベクトル前提。
    """
    if step <= 0.0 or max_dist < 0.0:
        raise ValueError("step must be > 0 and max_dist >= 0")
    segments: list[Interval] = []
    d = 0.5 * step
    while d < max_dist:
        ds = min(step, max_dist - (d - 0.5 * step))
        pos = (origin[0] + direction[0] * d, origin[1] + direction[1] * d)
        source, sigma = sample_fn(pos)
        segments.append(segment_interval(source, sigma, ds))
        d += step
    return segments


def ray_transmittance(sigma_fn, from_pt: tuple[float, float], to_pt: tuple[float, float],
                      step: float = 0.5) -> Vec3:
    """from→to のレイ上の透過率 exp(-∫sigma ds)（中点行進）。"""
    dx = to_pt[0] - from_pt[0]
    dy = to_pt[1] - from_pt[1]
    dist = math.hypot(dx, dy)
    if dist == 0.0:
        return ONE
    n = max(1, math.ceil(dist / step))
    ds = dist / n
    tau = [0.0, 0.0, 0.0]
    for i in range(n):
        t = (i + 0.5) / n
        sigma = sigma_fn((from_pt[0] + dx * t, from_pt[1] + dy * t))
        tau[0] += sigma[0] * ds
        tau[1] += sigma[1] * ds
        tau[2] += sigma[2] * ds
    return (math.exp(-tau[0]), math.exp(-tau[1]), math.exp(-tau[2]))


def point_light_kernel(dist: float, falloff_scale: float) -> float:
    """Lab参照用減衰カーネル 1/(1+(d/d0)^2)。物理的正解とは主張しない。"""
    return 1.0 / (1.0 + (dist / falloff_scale) ** 2)


def point_light_contribution(receiver: tuple[float, float], light_pos: tuple[float, float],
                             intensity: Vec3, sigma_fn, falloff_scale: float,
                             albedo: Vec3 = (1.0, 1.0, 1.0), step: float = 0.5) -> Vec3:
    """点光源の直接寄与 = albedo * intensity * kernel(d) * T_ray（離散参照モデル）。"""
    dist = math.hypot(light_pos[0] - receiver[0], light_pos[1] - receiver[1])
    trans = ray_transmittance(sigma_fn, receiver, light_pos, step=step)
    k = point_light_kernel(dist, falloff_scale)
    return (
        albedo[0] * intensity[0] * k * trans[0],
        albedo[1] * intensity[1] * k * trans[1],
        albedo[2] * intensity[2] * k * trans[2],
    )
