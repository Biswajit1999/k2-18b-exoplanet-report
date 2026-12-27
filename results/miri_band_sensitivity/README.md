# K2-18 b MIRI/LRS band sensitivity

## Research question

How large are the transit-depth contrasts in the 6.8–7.3 µm and 8.5–9.0 µm regions, and what idealised amplitude could this particular MIRI spectrum detect? The intervals come from the discussion of wavelength sensitivity in [Stevenson et al. (2025), §2.1.1](https://doi.org/10.3847/1538-3881/ae0338). They were identified using existing observations, so this is a retrospective sensitivity study. The repository's earlier flatness and blind feature-scan results address different questions.

## Observations and likelihood

The input is the 28-bin Eureka! MIRI/LRS spectrum re-released by [Jaziri & Drant (2025)](https://doi.org/10.1051/0004-6361/202556905), [Zenodo 16277833](https://doi.org/10.5281/zenodo.16277833), archive member `Spectra/K2-18b_miri_lrs_eureka_taurex.txt`. The script checks the [canonical SHA-256](../../data/SOURCE.md). It uses the published depths in ppm and retains 27 bins whose lower edges are above the existing near-infrared spectrum's 5.174292 µm endpoint. The retained centres span 5.375–11.875 µm. No display offset is applied.

Fit an intercept and, in the primary case, a wavelength slope and two signed top-hat amplitudes. Each template uses the fraction of the published wavelength bin inside the reported region. This assumes a rectangular response within a bin and uses a phenomenological continuum. For each design the bin-depth covariance is fixed to `C[i,j] = sigma[i] sigma[j] rho**|i-j| + floor**2 delta[i,j]`. Indices refer to the original wavelength bins. The AR(1) coefficient and white floor are imposed stress tests. Neither is estimated from the observation.

Generalised least squares gives the two amplitudes and their covariance `V`, including continuum fitting. The two-amplitude statistic is `a.T @ inv(V) @ a` with a conditional chi-square null on two degrees of freedom. The figure's intervals are projections of the conditional 95% joint confidence ellipse. For a specified injected amplitude vector, the same statistic is noncentral chi-square with noncentrality `a_true.T @ inv(V) @ a_true`. The power calculation uses a fixed 5% false-positive rate, an exactly specified shape and Gaussian errors. The equal-band threshold assumes a positive feature of identical amplitude in both bands. The two other directions in the CSV inject only the shorter- or longer-wavelength band.

## Results

![Published spectrum, contrast intervals under four noise scenarios, and idealised power](miri_band_sensitivity.png)

| Nominal windows and linear continuum | 6.8–7.3 µm (ppm) | 8.5–9.0 µm (ppm) | Conditional joint p | Equal amplitude at 80% power (ppm) |
|---|---:|---:|---:|---:|
| Published diagonal errors | +132.5 | −220.9 | 0.000272 | 143.5 |
| Diagonal, omit 5.375 µm | +103.7 | −216.7 | 0.00126 | 144.3 |
| Assumed adjacent correlation 0.6 | +92.2 | −175.9 | 0.00347 | 125.9 |
| Assumed correlation 0.6 and 100 ppm floor | +123.9 | −202.8 | 0.0662 | 233.8 |

The primary conditional standard errors are 55.6 ppm and 73.0 ppm. The reported independent-bin p-value remains below 0.05 after omitting the blue edge bin, even though the repository's separate omnibus flatness test fails that deletion. The two tests have different alternatives and degrees of freedom.

Across 324 combinations of two continua, two masks, three correlations, three floors and independent shifts of −0.125, 0 or +0.125 µm per window, the p-value spans 0.000101–0.224. In 213 designs it is below 0.05. The corresponding 80%-power thresholds for equal positive bands span 125–282 ppm per band. The grid varies assumptions on the same observation. Its rows are statistically dependent, and their fraction below 0.05 has no probabilistic interpretation. A positive spectral correlation can improve local contrast precision by reducing differential error even when it increases uncertainty on averages.

Stevenson et al. report reduction and bin-origin sensitivity in these regions using time-series data. The present calculation starts from one published reduction and probes the implications of explicit spectral error assumptions. The bands do not encode molecular opacities. These p-values and power thresholds cannot establish molecular evidence, independently reproduce a retrieval, or predict the number of transits needed for confirmation.

## Validation and reproduction

The tests verify integrated fractional-bin responses, exact recovery on a known injected spectrum, agreement of the joint statistic with a direct nested likelihood-ratio calculation, and the real-data result. Synthetic validation separately draws 40,000 Gaussian coefficient vectors using the primary fit covariance and seed 20261227. It recovers 4.92% null rejection and 80.07% rejection at the analytically predicted equal-band threshold. This verifies the conditional power calculation using the assumed likelihood.

From the repository root:

```bash
python -m pip install -r requirements.txt
python scripts/miri_band_sensitivity.py
python -m pytest -q tests/test_miri_band_sensitivity.py
```

[All designs](designs.csv) · [Summary and input hash](summary.json) · [PDF](miri_band_sensitivity.pdf) · [SVG](miri_band_sensitivity.svg) · [300 DPI PNG](miri_band_sensitivity.png)

Analysis code and documentation were developed with computational assistance.
