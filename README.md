# F++ Numerical Lab

[Open the lab](https://bally65.github.io/FPlusPlus/) · [繁體中文](https://bally65.github.io/FPlusPlus/?lang=zh) · [Language source and limits](https://github.com/bally65/FPlusPlus/tree/298672df4a5bea58e9b300fbbd4cae9330a53b6e)

Open `index.html` in a WebAssembly-capable browser. The standalone HTML contains everything required for the calculation. The page does not need an account or external scripts. To report a public performance case, use the GitHub draft link in the collaboration section. The report is sent only if the visitor submits it on GitHub. Do not share private inputs or contact details in issues.

The [F++ pivot](pivot.fplus) performs one FP64 elimination step. The [browser host](engine.js) supplies the bisection and inverse iteration loops. All five energy values must exactly match the native F++ run before the page displays results. The separate SciPy values, numerical tolerance and finite-grid error are visible to the reader. The chart uses the radial probability density in atomic units.

To rebuild, check out the linked F++ revision, install its CPU and WebAssembly prerequisites, and run these commands in this branch. Regenerating with a different toolchain can change the module bytes.

```sh
python3 -B build.py /path/to/FPlusPlus
node verify.mjs
python3 -B build.py /path/to/FPlusPlus --verify
```

The verifier checks 4,000 pivots, five reference energies, normalization and residuals. The open-source compiler has an experimental M1 profile. All reported performance measurements are limited to their linked workloads.
