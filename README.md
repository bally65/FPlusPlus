# F++ Numerical Lab

## Digit Training Lab · 手寫數字訓練實驗室

[English](https://bally65.github.io/FPlusPlus/ai/?lang=en) · [繁體中文](https://bally65.github.io/FPlusPlus/ai/?lang=zh) · [F++ kernels, data attribution and numerical verification](ai/README.md)

Train two small digit classifiers from the same random initialization. Inspect a neuron, teach both models a new handwritten example or download a local checkpoint. The [standalone HTML](ai/index.html) includes four F++ WebAssembly kernels and the UCI Optdigits samples. All learning takes place on the visitor's device.

## Vibrating String Lab · 弦振動實驗室

[English](https://bally65.github.io/FPlusPlus/waves/?lang=en) · [繁體中文](https://bally65.github.io/FPlusPlus/waves/?lang=zh) · [Kernel and offline source](https://github.com/bally65/FPlusPlus/tree/38758922ef710885894c785ac501e68f9ac80e16/examples/waves)

`waves/index.html` is the self-contained public demo. It starts in the second mode with the probe at ¼ of the string. Press Play, select ½ and then switch to the first mode. The probe trace shows the difference. A CSV snapshot contains all 257 positions at one simulated time. Download the HTML to run the experiment offline.

The hosted interface adds language switching, probe shortcuts and navigation. Its Wave engine and both embedded FP64 WebAssembly modules come unchanged from the source linked above. To refresh the numerical part, take both binaries and the engine together from a verified public build. Check the [physics fixtures](https://github.com/bally65/FPlusPlus/blob/38758922ef710885894c785ac501e68f9ac80e16/examples/waves/physics.mjs) and compare the CSV before publishing.

## Hydrogen 1s Lab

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
