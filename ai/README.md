# F++ Digit Training Lab · 手寫數字訓練實驗室

[Train in English](https://bally65.github.io/FPlusPlus/ai/?lang=en) · [繁體中文](https://bally65.github.io/FPlusPlus/ai/?lang=zh) · [Standalone HTML](./index.html)

Start from random weights. Train two small digit classifiers on your device, then draw a digit and compare their predictions. Select a hidden neuron to see how its 64 inputs and weights contribute to the result.

按「訓練 10 輪」，看看剛開始猜錯的 7 能不能認對。接著用手指或滑鼠寫自己的數字。兩個模型的起始權重和每批資料都一樣。點選神經元可以看每一格輸入、權重與乘積。

## Keep a run · 保存進度

- Use **Pause** before **Save run**. The JSON contains both sets of weights and biases, AdamW moments, training options, the batch cursor, the current goal and score history. **Load run** resumes both models. The checksum detects accidental changes. Keep the file private and use files you trust.
- Writing a digit only predicts it. **Teach both once** takes one labeled step of batch size one on both models. Scores are measured again. Test-set examples never go into that update. Checkpoints omit stroke coordinates, although trained parameters can carry information about the examples.
- **Save metrics CSV** exports evaluation points. **Save offline** downloads the untrained page with its data and executable kernels. The app does not persist progress automatically. No account, training server or external scripts are required.
- 請先暫停並匯出進度。JSON 能恢復兩個模型、最佳化器狀態、批次位置與曲線。原始筆跡不會寫進檔案，教學仍會改變權重，請妥善保管。關閉分頁前請自行存檔。
- 換一張測試樣本只會做預測。自己寫字後選答案並按教學，兩個模型才會用這一個字各更新一次。離線網頁與進度檔分開，下載網頁後可在離線環境重新訓練或載入進度。

## Reproduce the default run · 重現預設結果

Open a fresh page and run 10 epochs with no personal lessons. The following is one reproducible run with Node 24 and Chromium on an Apple M5. Other devices and math libraries may differ slightly.

| Model | Rate | Correct out of 1,797 | Accuracy | Mean cross-entropy |
| --- | ---: | ---: | ---: | ---: |
| Initial weights | — | 201 | 11.19% | 2.5999 |
| SGD | 0.1 | 1,694 | 94.27% | 0.1847 |
| AdamW | 0.003 | 1,711 | 95.21% | 0.1515 |

Both models use 64 inputs, 32 ReLU neurons, 10 outputs, 2,410 trainable parameters, seed 20261221 and batches of 32. Each epoch has 119 full batches and one final batch of 15. The same seeded permutation of the training rows is used for both models at each epoch. SGD has no momentum. AdamW uses β₁ = 0.9, β₂ = 0.999, ε = 10⁻⁸ and weight decay 0.01 on weights only. The two default learning rates differ. Training is paced for inspection.

The curves show the full, repeatedly evaluated test split at initialization, after each completed epoch and after each personal lesson. Using those scores to choose settings can overstate generalization. A single drawing's softmax probability and the accuracy over the full split measure different things. The run above covers UCI Optdigits only. It does not measure native training throughput, large models or other datasets.

預設值的兩個學習率不同。這是一組固定種子、固定資料切分的示範。測試集在每一輪結束和手寫教學後重新評量。若根據測試結果反覆調參，可能高估辨識新筆跡的表現。單張手寫的模型機率與整體正確率請分開看。

## Implementation · 計算分工

| Source | Operation |
| --- | --- |
| [dot.fplus](dot.fplus) | FP64 dot product for both dense layers |
| [accumulate.fplus](accumulate.fplus) | Scaled vector addition for hidden errors and gradient rows |
| [sgd.fplus](sgd.fplus) | Apply the mean minibatch gradient |
| [adamw.fplus](adamw.fplus) | Apply the bias-corrected update with decoupled decay |
| [engine.js](engine.js) | Seeded initialization, scheduling of batches, biases, nonlinearities, loss, backpropagation control, moment estimates, evaluation and state validation |
| [ui.js](ui.js) | Drawing, labels, display, file handling and training controls |

The F++ compiler produces fixed-width WebAssembly objects. Each row is padded to 64 doubles with zeroes. Only active parameters are saved. The four kernels share a private memory in one tab. Each output buffer is separate from all inputs. JavaScript handles the operations outside this fixed-shape subset. The visible connections show the contributions to the selected neuron from the eight input rows and its contributions to the ten output logits. All dots belong to the same hidden layer.

The app supports 8, 16, 32 or 64 hidden neurons and batch sizes from 16 to 128. Each run is limited to 100 epochs and 100 personal lessons. Reset before changing the training settings. Local JSON files use this lab's format.

## Verify and rebuild · 驗證與重建

The checked-in HTML is ready to run. In the `ai` folder of the `gh-pages` branch, use Node 20 or newer to verify the embedded code and reproduce the numerical checks offline.

```sh
node verify.mjs
```

Checks cover all four kernels, class counts, an independent scalar forward pass, finite differences for all 610 parameters of an eight-neuron model, both first updates, held-out predictions after 10 epochs, 16 shape and batch combinations, resume after a manual lesson and rejection of malformed states.

To rebuild, use a local [public F++ checkout](https://github.com/bally65/FPlusPlus/tree/dc12b8bd6e714f2e0494c9c8100b5b0270b4949a), LLVM with the WebAssembly target, `unzip` and the [original UCI archive](https://archive.ics.uci.edu/static/public/80/optical+recognition+of+handwritten+digits.zip). The build checks both raw data files against pinned SHA-256 values and compiles each kernel in sequence.

```sh
node build.mjs /path/to/FPlusPlus /path/to/optdigits.zip
node verify.mjs
node build.mjs /path/to/FPlusPlus /path/to/optdigits.zip --verify
```

The published build used LLVM 23.1.7. The builder accepts only single-function wasm32 objects with a single memory import and no relocation sections. It adds the `fplus` export without rewriting instructions. A different LLVM version may produce a different binary or require a different object layout. The final command checks byte reproducibility against the current local HTML.

## Data and license · 資料授權

E. Alpaydin & C. Kaynak (1998). [Optical Recognition of Handwritten Digits](https://doi.org/10.24432/C50P49). UCI Machine Learning Repository. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

[UCI](https://archive.ics.uci.edu/dataset/80/optical+recognition+of+handwritten+digits) supplies 3,823 training examples from 30 writers and 1,797 test examples from 13 other writers. The original order and split are preserved. Each row is packed into 64 pixel counts and a label, then encoded as bytes in the page. Inputs are divided by 16 at runtime. The social preview shows a rendered test sample. New drawings are centered, sampled at 32 × 32, adjusted toward the training median of 314 covered pixels, and reduced to 8 × 8 with block counts. The data license applies to the dataset and reproduced sample.

The [MIT license](../LICENSE) covers the application code. The page ships with no trained model and makes no training or telemetry requests.
