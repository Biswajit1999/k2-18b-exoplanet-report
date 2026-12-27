"""Fit two literature-defined MIRI bands and quantify conditional sensitivity."""

from __future__ import annotations

import itertools
import json

import matplotlib
import numpy as np
from scipy.linalg import cholesky, solve_triangular
from scipy.optimize import brentq
from scipy.stats import chi2, ncx2

from analyze_spectrum import (
    MIRI_PATH,
    ROOT,
    canonical_sha256,
    load_spectrum,
    stable_float,
    write_csv,
)

matplotlib.use("Agg")
from matplotlib import pyplot as plt  # noqa: E402

OUT = ROOT / "results" / "miri_band_sensitivity"
MIRI_SHA256 = "1b0959ba7513ee2c4ff14b8c6060cec05670a547d85f1fd99b8a6fb6eae0e7c2"
NIR_ENDPOINT = 5.174292
BANDS = ((6.8, 7.3), (8.5, 9.0))
SHIFTS = (-0.125, 0.0, 0.125)
RHO = (0.0, 0.3, 0.6)
FLOORS = (0.0, 50.0, 100.0)
TEST_THRESHOLD = chi2.ppf(0.95, 2)
NCP_80 = brentq(lambda value: ncx2.sf(TEST_THRESHOLD, 2, value) - 0.8, 0, 100)
DIRECTIONS = {"both": np.ones(2), "blue": np.array([1, 0]), "red": np.array([0, 1])}


def integrated_templates(wavelength, half_width, shifts):
    """Average each unit-height top-hat over the recorded native bin edges."""
    lo = wavelength[:, None] - half_width[:, None]
    hi = wavelength[:, None] + half_width[:, None]
    bands = np.asarray(BANDS) + np.asarray(shifts)[:, None]
    return np.maximum(0, np.minimum(hi, bands[:, 1]) - np.maximum(lo, bands[:, 0])) / (
        hi - lo
    )


def covariance(error, index, rho, floor):
    lag = np.abs(index[:, None] - index[None, :])
    return error[:, None] * error[None, :] * rho**lag + np.eye(len(error)) * floor**2


def solve_gls(depth, design, cov):
    chol = cholesky(cov, lower=True)
    x = solve_triangular(chol, design, lower=True)
    y = solve_triangular(chol, depth, lower=True)
    q, r = np.linalg.qr(x, mode="reduced")
    if np.linalg.matrix_rank(r) != r.shape[0]:
        raise ValueError("Rank-deficient model")
    r_inverse = solve_triangular(r, np.eye(r.shape[0]))
    coefficients = r_inverse @ (q.T @ y)
    return coefficients, r_inverse @ r_inverse.T


def minimum_amplitude(cov, direction):
    return np.sqrt(NCP_80 / (direction @ np.linalg.solve(cov, direction)))


def calculate():
    if canonical_sha256(MIRI_PATH) != MIRI_SHA256:
        raise ValueError("MIRI source hash differs from the pinned Zenodo member")
    s = load_spectrum(MIRI_PATH, 4)
    if len(s.wavelength) != 28 or s.half_width is None:
        raise ValueError("Expected 28 source bins and explicit bin edges")
    rows = []
    primary = None
    for drop_edge, linear, rho, floor, blue_shift, red_shift in itertools.product(
        (False, True), (False, True), RHO, FLOORS, SHIFTS, SHIFTS
    ):
        # Full bin must be longward of the NIR endpoint.
        mask = s.wavelength - s.half_width >= NIR_ENDPOINT
        if drop_edge:
            mask &= s.wavelength != 5.375
        w, h = s.wavelength[mask], s.half_width[mask]
        if len(w) != 27 - int(drop_edge):
            raise ValueError("Unexpected non-overlap bin count")
        y, sigma = s.depth[mask] * 1e6, s.error[mask] * 1e6
        baseline = np.ones((len(w), 1))
        if linear:
            baseline = np.column_stack([baseline, w - 8.0])
        t = integrated_templates(w, h, (blue_shift, red_shift))
        x = np.column_stack([baseline, t])
        cov = covariance(sigma, np.flatnonzero(mask), rho, floor)
        beta, v = solve_gls(y, x, cov)
        a, v_a = beta[-2:], v[-2:, -2:]
        se = np.sqrt(np.diag(v_a))
        stat = a @ np.linalg.solve(v_a, a)
        half_ci = np.sqrt(TEST_THRESHOLD) * se
        row = {
            "drop_5p375": drop_edge,
            "baseline": "linear" if linear else "constant",
            "rho_adjacent": rho,
            "white_floor_ppm": floor,
            "blue_shift_um": blue_shift,
            "red_shift_um": red_shift,
            "bins": len(w),
            "blue_amplitude_ppm": a[0],
            "red_amplitude_ppm": a[1],
            "blue_1se_ppm": se[0],
            "red_1se_ppm": se[1],
            "blue_simultaneous_halfwidth_ppm": half_ci[0],
            "red_simultaneous_halfwidth_ppm": half_ci[1],
            "joint_chi2_df2": stat,
            "joint_p": chi2.sf(stat, 2),
            **{f"power80_{key}_ppm": minimum_amplitude(v_a, direction)
               for key, direction in DIRECTIONS.items()},
        }
        rows.append({k: stable_float(v) if isinstance(v, np.floating) else v
                     for k, v in row.items()})
        if not drop_edge and linear and rho == floor == blue_shift == red_shift == 0:
            primary = (rows[-1], w, h, y, sigma, baseline @ beta[:-2], x @ beta, v_a)
    if primary is None:
        raise RuntimeError("Primary design is missing")
    return rows, primary


def verify_power(v_a):
    rng = np.random.default_rng(20261227)
    draws = rng.multivariate_normal(np.zeros(2), v_a, size=40000)
    amplitude = minimum_amplitude(v_a, DIRECTIONS["both"])

    def rejection_rate(samples):
        statistic = np.einsum("ij,ji->i", samples, np.linalg.solve(v_a, samples.T))
        return np.mean(statistic > TEST_THRESHOLD)

    return {
        "seed": 20261227,
        "synthetic_coefficient_draws": len(draws),
        "null_rejection_fraction": stable_float(rejection_rate(draws)),
        "equal_band_80pct_rejection_fraction": stable_float(rejection_rate(draws + amplitude)),
    }


def plot(primary, rows):
    _, w, h, y, sigma, baseline, fitted, _ = primary
    plt.rcParams.update({"svg.hashsalt": "k218b-miri-fixed-bands", "pdf.fonttype": 42,
                         "svg.fonttype": "none", "font.size": 10})
    fig, (spectrum, forest, power) = plt.subplots(
        3, 1, figsize=(7.4, 8.4), layout="constrained",
        gridspec_kw={"height_ratios": [1.4, 1.3, 1.0]},
    )
    colors = ("#0072B2", "#D55E00")
    for (lo, hi), color in zip(BANDS, colors, strict=True):
        spectrum.axvspan(lo, hi, color=color, alpha=.14)
    spectrum.errorbar(w, y, xerr=h, yerr=sigma, fmt="o", lw=.8, ms=3,
                      color="#394955", label="Published bins ±1σ")
    spectrum.plot(w, baseline, "--", lw=1.1, color="#777777", label="Fitted continuum")
    spectrum.plot(w, fitted, "D", ms=3, color="#0072B2", label="Fitted bin averages")
    spectrum.set(xlabel="Wavelength (µm)", ylabel="Transit depth (ppm)",
                 title="(a) K2-18 b MIRI/LRS and literature bands")
    spectrum.set_ylim(top=spectrum.get_ylim()[1] + 80)
    spectrum.legend(frameon=False, ncol=3, fontsize=8, loc="upper left")
    cases = ((False, 0., 0., "Diagonal errors"), (True, 0., 0., "Drop 5.375 µm"),
             (False, .6, 0., "ρ = 0.6"), (False, .6, 100., "ρ = 0.6 + 100 ppm floor"))
    for i, (drop, rho, floor, label) in enumerate(cases):
        row = next(r for r in rows if r["drop_5p375"] == drop and r["baseline"] == "linear"
                   and r["rho_adjacent"] == rho and r["white_floor_ppm"] == floor
                   and r["blue_shift_um"] == r["red_shift_um"] == 0)
        for band, color, dy, name in zip(
            ("blue", "red"), colors, (-.13, .13), ("6.8–7.3 µm", "8.5–9.0 µm"), strict=True
        ):
            forest.errorbar(row[f"{band}_amplitude_ppm"], i+dy,
                            xerr=row[f"{band}_simultaneous_halfwidth_ppm"],
                            fmt="o", capsize=2.5, lw=1.1, color=color,
                            label=name if i == 0 else None)
        power.barh(i, row["power80_both_ppm"], color="#397d78", height=.54)
        power.text(row["power80_both_ppm"]+4, i, f"{row['power80_both_ppm']:.0f}",
                   va="center", fontsize=9)
    forest.axvline(0, color=".4", lw=.8, ls="--")
    forest.set(xlabel="Band amplitude (ppm), projected 95% joint intervals",
               title="(b) Contrast sensitivity under fixed noise scenarios")
    power.set(xlabel="Equal amplitude in each band (ppm)",
              title="(c) Idealised 80% power at 5% false-positive rate")
    power.set_xlim(0, power.get_xlim()[1]*1.12)
    for ax in (forest, power):
        ax.set_yticks(range(len(cases)), [case[3] for case in cases])
        ax.invert_yaxis()
        ax.spines[["top", "right"]].set_visible(False)
    forest.legend(frameon=False, loc="upper center", bbox_to_anchor=(.5, -.20),
                  fontsize=8, ncol=2)
    for ext, metadata in (
        ("svg", {"Date": None, "Title": "K2-18 b MIRI fixed-band sensitivity"}),
        ("pdf", {"CreationDate": None, "Title": "K2-18 b MIRI fixed-band sensitivity"}),
        ("png", {"Title": "K2-18 b MIRI fixed-band sensitivity"}),
    ):
        fig.savefig(OUT / f"miri_band_sensitivity.{ext}", dpi=300, metadata=metadata)
    plt.close(fig)


def main():
    rows, primary = calculate()
    OUT.mkdir(parents=True, exist_ok=True)
    write_csv(OUT / "designs.csv", rows)
    payload = {
        "dataset_doi": "10.5281/zenodo.16277833",
        "canonical_sha256": MIRI_SHA256,
        "source_member": "Spectra/K2-18b_miri_lrs_eureka_taurex.txt",
        "source_bins": 28,
        "minimum_bin_lower_edge_um": NIR_ENDPOINT,
        "nominal_bands_um": BANDS,
        "literature_windows": "Stevenson et al. (2025) doi:10.3847/1538-3881/ae0338, section 2.1.1",
        "design_count": len(rows),
        "primary": primary[0],
        "minimum_joint_p": min(row["joint_p"] for row in rows),
        "maximum_joint_p": max(row["joint_p"] for row in rows),
        "designs_p_below_0p05": sum(row["joint_p"] < .05 for row in rows),
        "minimum_power80_both_ppm": min(row["power80_both_ppm"] for row in rows),
        "maximum_power80_both_ppm": max(row["power80_both_ppm"] for row in rows),
        "synthetic_validation": verify_power(primary[-1]),
    }
    (OUT / "summary.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    plot(primary, rows)
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
