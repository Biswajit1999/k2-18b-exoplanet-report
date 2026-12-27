"""Check the band integration, GLS inference and archived input regression."""

import json
import unittest

import numpy as np

import miri_band_sensitivity as bands


class BandSensitivityTests(unittest.TestCase):
    def test_fractional_bin_boundaries(self):
        weights = bands.integrated_templates(
            np.array([6.75, 7.0, 7.25, 7.5, 8.625, 8.875]),
            np.full(6, 0.125),
            (0, 0),
        )
        np.testing.assert_allclose(weights[:, 0], [.3, 1, .7, 0, 0, 0])
        np.testing.assert_allclose(weights[:, 1], [0, 0, 0, 0, 1, 1])
        self.assertAlmostEqual(weights[:, 0].sum() * .25, .5)

    def test_known_model_and_gaussian_likelihood_ratio(self):
        w = np.arange(5.375, 12, .25)
        x = np.column_stack([np.ones(len(w)), w - 8, bands.integrated_templates(
            w, np.full(len(w), .125), (0, 0)
        )])
        expected = np.array([2700, 12, 180, -75])
        cov = bands.covariance(np.linspace(45, 110, len(w)), np.arange(len(w)), .6, 45)
        data = x @ expected + np.sin(w * 6) * 35
        beta, vb = bands.solve_gls(data, x, cov)
        recovered, _ = bands.solve_gls(x @ expected, x, cov)
        np.testing.assert_allclose(recovered, expected, rtol=1e-12, atol=1e-12)
        base, _ = bands.solve_gls(data, x[:, :2], cov)
        residual0, residual1 = data - x[:, :2] @ base, data - x @ beta
        delta = residual0 @ np.linalg.solve(cov, residual0)
        delta -= residual1 @ np.linalg.solve(cov, residual1)
        self.assertAlmostEqual(delta, beta[-2:] @ np.linalg.solve(vb[-2:, -2:], beta[-2:]))

    def test_archived_input_and_seeded_power(self):
        rows, primary = bands.calculate()
        summary = json.loads((bands.OUT / "summary.json").read_text(encoding="utf-8"))
        self.assertEqual(len(rows), 324)
        for key, value in primary[0].items():
            expected = summary["primary"][key]
            if isinstance(value, float):
                np.testing.assert_allclose(value, expected, rtol=1e-10)
            else:
                self.assertEqual(value, expected)
        self.assertTrue(all(0 < row["joint_p"] <= 1 for row in rows))
        self.assertAlmostEqual(primary[0]["blue_amplitude_ppm"], 132.49759257, places=6)
        self.assertAlmostEqual(primary[0]["red_amplitude_ppm"], -220.883521931, places=6)
        rates = bands.verify_power(primary[-1])
        self.assertLess(abs(rates["null_rejection_fraction"] - .05), .005)
        self.assertLess(abs(rates["equal_band_80pct_rejection_fraction"] - .8), .009)
