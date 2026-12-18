# Riemann zeros and heavy-atom spectra

[Home](../../README.md) · [繁體中文](README.zh-TW.md) · [F++ kernels](native) · [Input provenance](sources.csv) · [Numerical results](reference)

**How close can a tunable spectrum get to the spacing statistics of the Riemann zeros?** In this model the orientation of the effective magnetic field matters. The closest joint fit in the tested grid required an effective 1,600 T. The low-field controls did not reproduce it.

![Cumulative distribution differences at zero and twenty degrees](../../assets/gap-ratios.svg)

The vertical axis is the fraction of simulated ratios ≤ r minus the corresponding fraction for the held-out zeros. Values near zero show close agreement at that threshold. The two upper curves use a field in the xz plane. Tilting out of that plane moves both curves toward zero.

| Held-out case | Mean r at 0° | Mean r at 20° | 95% bootstrap interval at 20° | Distance score at 20° |
| --- | ---: | ---: | ---: | ---: |
| Cerium, Ce I | 0.530467 | 0.596561 | 0.591725–0.601145 | 0.003693 |
| Thorium, Th I | 0.528514 | 0.601367 | 0.596147–0.606622 | 0.002389 |

The target mean is **0.601933** for 9,998 ratios from 10,000 consecutive positive ordinates after index 10²². Intervals resample the 96 independent disorder realizations 5,000 times. They only capture variability within the simulation. [Full results](reference/validation.csv) · [Paired differences](reference/paired.csv) · [Empirical distributions](reference/cdfs.csv)

## Two ways to try it

**Offline** · Run both small F++ programs from the repository root. The first uses the lowest three positive zero ordinates. The second evaluates the nine magnetic sublevels of the Ce I ground level at 1 T in the linear Zeeman approximation.

```sh
./fpp examples/spacing.fplus
./fpp examples/zeeman.fplus -- 1
```

Expect a ratio around 0.57915432 and a symmetric range from −1.76555 to +1.76555 cm⁻¹. These small examples are separate from the high-index comparison above.

**Full experiment** · Use the [LLVM toolchain](../../CLI.md) on Apple Silicon, Clang, curl and Python 3.12. From the repository root, create a dedicated environment and run the experiment.

```sh
python3.12 -m venv .venv-spectra
source .venv-spectra/bin/activate
python -m pip install -r research/spectra/requirements.txt
PYTHON="$(command -v python)" ./research/spectra/run.sh --fetch
python assets/plots.py
```

The first run downloads five tables from NIST and the University of Minnesota and checks each SHA-256 in [sources.csv](sources.csv). If a source has changed, verify the upstream revision before updating the pin. Omit `--fetch` for offline reruns after the inputs are present. Local tables stay in `data/`. Outputs go under `build/results/`. [Reference results](reference) contain aggregate statistics. Independent library versions can change final digits.

## Calculation

1. **Measure gaps.** For ordered levels, let `d[i] = E[i+k] − E[i]`. Compare `d[i]` with `d[i+k]` by dividing the smaller by the larger. We use k = 1 and 2. Ratios cancel uniform shifts and scales. The [F++ kernel](native/gap.fplus) is checked against NumPy. See [Atas et al.](https://arxiv.org/abs/1212.5611) for adjacent spacing ratios.
2. **Construct two models.** The [isolated-atom control](physics.py) uses tabulated Landé factors and [linear Zeeman shifts](native/zeeman.fplus). It groups by J, parity and magnetic quantum number. The [mixed model](model.py) uses the central 48 levels with J = 2 and known Landé factors, even parity for Ce and odd for Th. Five sublevels per parent give a 240 × 240 matrix. Two random real symmetric mixing matrices couple to normalized quadrupole operators. F++ builds the [real](native/field.fplus) and [imaginary](native/phase.fplus) parts. SciPy/LAPACK finds eigenvalues. Retain the central 60% before computing ratios.
3. **Choose on a separate block.** The [scan](sweep.py) uses 5 mixing scales × 12 field strengths × 7 tilts × 16 seeds × 2 atoms, for 13,440 spectra. The score averages Wasserstein distances of the two ratio distributions from zeros following index 10²¹. Minimize the mean score across both species. The [selected grid point](reference/locked.csv) has W = 300 cm⁻¹, B = 1,600 T and tilt = 20°. This selection is specific to the grid.
4. **Validate.** [Validation](validate.py) uses seeds 1000–1095 at 48 levels, with additional 32- and 64-level checks, and zero blocks following 10¹² and 10²². [Verification](verify.py) checks seed separation, extracted ratios, scores and geometry. [Symmetry tests](reference/symmetry.csv) check Hermiticity, field reversal and selected antiunitary symmetries. At a fixed in-plane field a real representation remains possible. A generic tilt removes the tested residual symmetries in this construction.

## Physical limits

At 10 T the [linear isolated-atom calculation](reference/isolated.csv) gives 0.518154 for Ce and 0.514007 for Th. In the mixed model the selected setting restricted to B ≤ 10 T gives 0.414242 and 0.405702 on validation. The 1,600 T fit extrapolates far beyond a reliable isolated J = 2 approximation. [Nearby levels with different J](reference/validity.csv) can mix. Random couplings are hypothetical. A shift from GOE-like to GUE-like statistics in this ensemble cannot establish a physical realization of the zeros or prove the Riemann hypothesis.

**Sources** · [NIST Atomic Spectra Database](https://physics.nist.gov/asd) · [NIST Zeeman effect](https://physics.nist.gov/Pubs/AtSpec/node12.html) · [A. M. Odlyzko, tables of zeta zeros](https://www-users.cse.umn.edu/~odlyzko/zeta_tables/). The source tables are retrieved separately under their providers’ terms.
