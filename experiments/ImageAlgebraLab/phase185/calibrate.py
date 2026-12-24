"""Phase185 (218-221): calibration design for the coverage selection rule.

Offline analysis of the recorded tables in phase182/183/184 READMEs.
No GPU measurement. Run from repo root:
    python experiments/ImageAlgebraLab/phase185/calibrate.py
Writes output/ImageAlgebraLab/phase185/summary.json.
"""
import json
from pathlib import Path

import numpy as np

SEED = 185

# --- Recorded data (transcribed; sources cited per table) -------------------
# phase183 README table: paired diff (partial - full) as % of full time,
# coverage 49.0%..96.0%. Full times from phase183 text: FHD 0.33, 4K 1.38, 8K 5.65 ms.
COV183 = np.array([49.0, 56.2, 64.0, 70.6, 72.2, 74.0, 77.4, 81.0, 84.6, 88.4, 92.2, 96.0]) / 100.0
DIFF183_PCT = {
    "FHD": np.array([-49.9, -42.7, -34.1, -25.6, -23.1, -22.5, -17.7, -13.6, -9.1, -3.5, 0.0, 4.5]),
    "4K": np.array([-27.4, -27.2, -21.1, -10.8, -10.5, -7.9, -0.5, 2.3, 4.5, 12.6, 10.2, 18.6]),
    "8K": np.array([-47.7, -39.9, -33.6, -21.5, -22.8, -22.6, -15.0, -16.2, -12.8, -9.1, -4.5, -0.8]),
}
TFULL183 = {"FHD": 0.33, "4K": 1.38, "8K": 5.65}  # ms, phase183 text

# phase182 README table (4K, fixtures 15-22): paired diff in ms.
COV182 = np.array([70.6, 74.0, 77.4, 81.0, 84.6, 88.4, 92.2, 96.0]) / 100.0
DIFF182_MS = np.array([-0.054, -0.178, -0.105, 0.121, -0.016, 0.071, 0.319, 0.190])
TFULL182 = 1.39  # ms, typical full p50 in phase182 table

# phase184 README table: fixed cost at coverage 0, slope per 100% coverage, full p50.
PHASE184 = {
    "FHD": dict(fixed=0.008, slope100=0.335, tfull=0.318),
    "4K": dict(fixed=0.008, slope100=1.713, tfull=1.301),
    "8K": dict(fixed=0.275, slope100=5.559, tfull=5.395),
}

# phase175 README: 4K full-update p50 per condition within one phase (same path,
# same session family) - evidence for between-run drift of absolute times.
PHASE175_FULL_4K = [1.235, 1.945, 3.827, 2.974, 3.184, 1.366, 1.380, 1.380, 1.401]


def ls_line(c, d):
    """Least-squares d = a + b*c. Returns (a, b, residuals)."""
    A = np.vstack([np.ones_like(c), c]).T
    coef, *_ = np.linalg.lstsq(A, d, rcond=None)
    return coef[0], coef[1], d - A @ coef


def zero_crossing(c, d):
    """Linear interpolation of the sign change of d(c); None if censored."""
    for i in range(len(c) - 1):
        if d[i] < 0.0 <= d[i + 1] or d[i] <= 0.0 < d[i + 1]:
            if d[i + 1] == d[i]:
                continue
            return float(c[i] + (c[i + 1] - c[i]) * (-d[i]) / (d[i + 1] - d[i]))
    if d[-1] < 0.0:
        return None  # still negative at max coverage: crossover is censored above
    return None


def estimate_from_points(c, d_ms):
    """Reference estimator (spec for 221): LS fit of paired diff, zero crossing.
    Returns predicted threshold coverage."""
    a, b, _ = ls_line(np.asarray(c, float), np.asarray(d_ms, float))
    return float(-a / b)


def bootstrap_se(c, d_ms, n_boot=2000, seed=SEED):
    a, b, resid = ls_line(c, d_ms)
    rng = np.random.default_rng(seed)
    base = a + b * c
    preds = []
    for _ in range(n_boot):
        d_star = base + rng.choice(resid, size=len(c), replace=True)
        a_s, b_s, _ = ls_line(c, d_star)
        if b_s > 0:
            preds.append(-a_s / b_s)
    preds = np.array(preds)
    return float(preds.std()), float(np.percentile(preds, 5)), float(np.percentile(preds, 95))


def main():
    out = {}
    results = {}

    # Actual crossovers (ground truth side, from sign-change interpolation)
    actual = {}
    for res in ["FHD", "4K", "8K"]:
        d_ms = DIFF183_PCT[res] / 100.0 * TFULL183[res]
        actual[res] = zero_crossing(COV183, d_ms)
    actual_4k_182 = zero_crossing(COV182, DIFF182_MS)
    results["actual"] = {
        "FHD_phase183": actual["FHD"],
        "4K_phase183": actual["4K"],
        "4K_phase182_primary": actual_4k_182,
        "8K": "censored > 0.96 (diff still negative at 96%)",
    }
    actual_primary = {"FHD": actual["FHD"], "4K": actual_4k_182, "8K": None}

    for res in ["FHD", "4K", "8K"]:
        d_ms = DIFF183_PCT[res] / 100.0 * TFULL183[res]
        tfull = TFULL183[res]
        p184 = PHASE184[res]
        est = {}

        # A: phase184 published rule
        est["A_phase184_two_point"] = (p184["tfull"] - p184["fixed"]) / p184["slope100"]

        # B: LS over all phase183 points
        a_b, b_b, resid_b = ls_line(COV183, d_ms)
        est["B_ls_all"] = float(-a_b / b_b)

        # C: LS over coverage <= 0.75 only
        m = COV183 <= 0.75
        a_c, b_c, _ = ls_line(COV183[m], d_ms[m])
        est["C_ls_low_only"] = float(-a_c / b_c)

        # D: two-point endpoints (49% and 96%)
        slope_d = (d_ms[-1] - d_ms[0]) / (COV183[-1] - COV183[0])
        est["D_two_point_endpoints"] = float(COV183[0] - d_ms[0] / slope_d)

        # E: fixed cost assumed 0; slope from origin through the 96% point.
        # T_partial(0.96) = tfull + d(0.96); pred = tfull / slope.
        slope_e = (tfull + d_ms[-1]) / COV183[-1]
        est["E_fixed_assumed_zero"] = float(tfull / slope_e)

        entry = dict(estimators=est, slope_B_ms_per_coverage=float(b_b),
                     intercept_B_ms=float(a_b), tfull183_ms=tfull)
        entry["resid_B_rms_ms"] = float(np.sqrt(np.mean(resid_b**2)))
        entry["resid_B_rms_frac_of_tfull"] = entry["resid_B_rms_ms"] / tfull
        entry["resid_B_max_ms"] = float(np.max(np.abs(resid_b)))
        # curvature: quadratic fit zero crossing vs linear, and residual sign pattern
        qcoef = np.polyfit(COV183, d_ms, 2)
        roots = np.roots(qcoef)
        real_roots = sorted(r.real for r in roots if abs(r.imag) < 1e-9 and 0.0 < r.real < 1.2)
        entry["quad_zero_crossings"] = [float(r) for r in real_roots]
        entry["resid_B_signs"] = ["+" if r > 0 else "-" for r in resid_b]

        se, lo, hi = bootstrap_se(COV183, d_ms)
        entry["bootstrap_B"] = dict(se=se, p05=lo, p95=hi)
        # repetitions: recorded p50 uses 40 frames/point (FHD/4K) or 20 (8K);
        # SE scales as 1/sqrt(n). Factor needed for SE <= 0.02:
        entry["rep_factor_for_se_0.02"] = float((se / 0.02) ** 2) if se > 0 else 0.0
        entry["frames_per_point_recorded"] = 20 if res == "8K" else 40
        entry["frames_per_point_needed_se0.02"] = entry["rep_factor_for_se_0.02"] * entry["frames_per_point_recorded"]

        # fixed-cost sensitivity: dpred/dfixed = -1/slope (using B slope)
        entry["fixed_sensitivity"] = {
            "fixed_ms_phase184": p184["fixed"],
            "allowed_fixed_error_for_0.02_ms": 0.02 * float(b_b),
            "threshold_shift_if_fixed_off_by_itself": float(p184["fixed"] / b_b),
        }

        # errors vs actual
        act = actual_primary[res]
        entry["errors_vs_actual"] = {}
        for k, v in est.items():
            entry["errors_vs_actual"][k] = (None if act is None else float(v - act))
        results[res] = entry

    # F: LS on phase182 paired diffs (4K)
    a_f, b_f, resid_f = ls_line(COV182, DIFF182_MS)
    se_f, lo_f, hi_f = bootstrap_se(COV182, DIFF182_MS)
    results["4K_phase182_F"] = {
        "pred": float(-a_f / b_f), "slope": float(b_f),
        "resid_rms": float(np.sqrt(np.mean(resid_f**2))),
        "bootstrap": {"se": se_f, "p05": lo_f, "p95": hi_f},
        "rep_factor_for_se_0.02": float((se_f / 0.02) ** 2),
    }

    # session drift evidence
    arr = np.array(PHASE175_FULL_4K)
    results["session_drift"] = dict(
        phase175_full_4K_p50s_ms=PHASE175_FULL_4K,
        min=float(arr.min()), median=float(np.median(arr)), max=float(arr.max()),
        tfull_4K_by_phase=dict(phase175_median=float(np.median(arr)), phase182=TFULL182,
                               phase183=TFULL183["4K"], phase184=PHASE184["4K"]["tfull"]),
    )

    out["results"] = results
    out["inputs"] = dict(cov183=COV183.tolist(), note="see module docstring sources")
    summary = out

    # print tables
    print("actual crossovers:", json.dumps(results["actual"]))
    print()
    print(f"{'res':<5} {'est':<26} {'pred':>8} {'err':>8}")
    for res in ["FHD", "4K", "8K"]:
        for k, v in results[res]["estimators"].items():
            e = results[res]["errors_vs_actual"][k]
            print(f"{res:<5} {k:<26} {v:8.3f} {('%.3f' % e) if e is not None else '  cens':>8}")
    print(f"{'4K':<5} {'F_ls_phase182':<26} {results['4K_phase182_F']['pred']:8.3f} "
          f"{results['4K_phase182_F']['pred'] - actual_primary['4K']:8.3f}")
    print()
    for res in ["FHD", "4K", "8K"]:
        r = results[res]
        print(res, "B resid RMS %.4f ms (%.1f%% of tfull), max %.4f, quad roots %s"
              % (r["resid_B_rms_ms"], 100 * r["resid_B_rms_frac_of_tfull"],
                 r["resid_B_max_ms"], ["%.3f" % x for x in r["quad_zero_crossings"]]))
        print("   resid signs:", "".join(r["resid_B_signs"]))
        print("   bootstrap B: se=%.4f 90%% interval [%.3f, %.3f], rep factor for se<=0.02: %.2f (frames/point needed %.0f vs recorded %d)"
              % (r["bootstrap_B"]["se"], r["bootstrap_B"]["p05"], r["bootstrap_B"]["p95"],
                 r["rep_factor_for_se_0.02"], r["frames_per_point_needed_se0.02"], r["frames_per_point_recorded"]))
        fs = r["fixed_sensitivity"]
        print("   fixed=%.4f ms; allowed fixed error for 0.02 threshold: %.4f ms; shift if fixed off by 100%%: %.4f"
              % (fs["fixed_ms_phase184"], fs["allowed_fixed_error_for_0.02_ms"], fs["threshold_shift_if_fixed_off_by_itself"]))
    f = results["4K_phase182_F"]
    print("4K F (phase182): pred %.3f residRMS %.4f ms bootstrap se %.4f [%.3f, %.3f] repfactor %.2f"
          % (f["pred"], f["resid_rms"], f["bootstrap"]["se"], f["bootstrap"]["p05"], f["bootstrap"]["p95"], f["rep_factor_for_se_0.02"]))
    sd = results["session_drift"]
    print("session drift phase175 4K full p50: min %.3f median %.3f max %.3f ms" % (sd["min"], sd["median"], sd["max"]))
    print("tfull 4K by phase:", sd["tfull_4K_by_phase"])

    root = Path(__file__).resolve().parents[3]
    outdir = root / "output/ImageAlgebraLab/phase185"
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", newline="\n")
    print("\nwrote", outdir / "summary.json")


if __name__ == "__main__":
    main()
