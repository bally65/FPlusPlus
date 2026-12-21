# F++ 1.4 預覽版

**[手寫數字訓練實驗室 ↗](https://bally65.github.io/FPlusPlus/ai/?lang=zh)** · [弦振動](https://bally65.github.io/FPlusPlus/waves/?lang=zh) · [氫原子 1s](https://bally65.github.io/FPlusPlus/?lang=zh) · [English](README.md)

**F++（FPlusPlus）** 是一門數值程式語言。[編譯器](compiler/fxx/src)以 Fortran 寫成，會推導張量的形狀與精度，將矩陣乘法等運算編譯成原生程式。三個 WebAssembly 實驗都能直接在瀏覽器操作，免安裝、免登入。

**模型認得你的字嗎？** 在[手寫數字訓練實驗室](https://bally65.github.io/FPlusPlus/ai/?lang=zh)訓練 10 輪，寫一個數字，再點選神經元看它的權重。SGD 與 AdamW 從相同的權重出發，逐批讀取相同樣本。兩個模型都可以匯出到本機，下次接著訓練。[四個 F++ 核心與數值驗證](https://github.com/bally65/FPlusPlus/tree/gh-pages/ai)

[![開啟 F++ 弦振動實驗室。橘色測點位於弦長四分之一處的波峰。](assets/wave-lab.zh-TW.svg)](https://bally65.github.io/FPlusPlus/waves/?lang=zh)

**為什麼弦的中央幾乎不動？** 在[弦振動實驗室](https://bally65.github.io/FPlusPlus/waves/?lang=zh)按「播放」，把測點從 **¼** 移到 **½**，再從「二次諧波」切換到「基頻」。看中央的位移怎麼變化，也可以將這一刻的 257 個位置和位移匯出成 CSV。

<details>
<summary>展開波動模擬的 8 行 F++ 核心</summary>

[FP64 核心](examples/waves/step.fplus)更新兩個固定端點之間的 255 個內點。JavaScript 負責操作介面與繪圖。[純量與 SIMD 核對](compiler/fxx/results/platform/physics.log)涵蓋 36 組情境，4,608 筆取樣全部相同。[模型假設與重現方式](examples/waves/README.md)

```python
u = input64(257)
previous = input64(255)
cfl_squared = input64(255)
loss = input64(255)
center = u[1:256]
twice = center + center
laplace = u[0:255] - twice + u[2:257]
export((twice - (1-loss)*previous + cfl_squared*laplace)/(1+loss))
```

</details>

**再做一個實驗**　到[氫原子 1s 實驗室](https://bally65.github.io/FPlusPlus/?lang=zh)調整網格密度，比較計算結果與 SciPy 參考值、理論值 −0.5 Hartree 的差距。

## 執行第一個 F++ 程式

[入門指南](GUIDE.zh-TW.md) · [下載 1.4 預覽版](https://github.com/bally65/FPlusPlus/releases/tag/v1.4.0-preview.12) · [M5 實測](#apple-m5-實測) · [MIT](LICENSE)

這份[入門範例](compiler/fxx/samples/quick.fplus)用同一個函式計算向量和矩陣的平方和。

```python
def energy(x):
    return sum(x ** 2)

a = [[1, 2, 3], [4, 5, 6]]
b = [[1, 2], [3, 4], [5, 6]]
print(a @ b)
print(energy(a))
print(energy([3, 4]))
```

在備有 zsh 和 GNU Fortran 的 macOS 上，解壓縮預覽版或[主分支原始碼](https://github.com/bally65/FPlusPlus/archive/refs/heads/main.zip)，然後在專案根目錄執行下列指令。

```sh
./fpp doctor
./fpp compiler/fxx/samples/quick.fplus
```

前兩列會印出 `22 28` 和 `49 64`，接著是 `91` 與 `25`。輸入 `./fpp repl` 可以逐行試算。執行 `./FPlusPlus-Start.command` 可離線完成[線性迴歸](examples/regression/main.fplus)、自動測試與原生程式建置。

<details>
<summary>更多範例、下載與版本差異</summary>

下列[短程式](examples/observations.fplus)讀取四筆 [JSON 觀測資料](examples/observations.json)，統計中文站名、計算三個通道的平均值 4、8、12，並逐一印出大於 2⁵³ 的精確整數識別碼。

```sh
./fpp run examples/observations.fplus --cpu --deny-unsafe -- examples/observations.json
./fpp self verify
```

[完整 M5 示範](FPlusPlus-Preview.command)另有動態 CSV、係數驗算、矩陣乘法與符合硬體條件時的 SME 融合乘加。想直接檢查資料，可用 Python 3.12 以上執行 `python3 -B tools/report/verify.py`。它會離線重算已記錄的資料，不會重新下載權重或訓練。Windows 建置請見[原始碼與工具說明](compiler/fxx/tools/windows/README.md)。

**[下載雲端補驗版原始碼](https://github.com/bally65/FPlusPlus/archive/1a59f2197210691ce689554ce4e6864a8e873607.zip) · [下載原始完整整合包](https://github.com/bally65/FPlusPlus/releases/download/v1.4.0-preview.12/FPlusPlus-1.4.0-preview12-bundle.zip)**　完整整合包解壓後可開啟 `START-HERE.md`。整合包保留第 12 版的原始 M5 紀錄。主分支另有 GNU Fortran 13 的 CUDA 相容性修正與後續雲端驗證。這是預覽版。

**從 1.3 升級**　預覽版 12 修正了共用目錄誤用舊編譯器的問題，新增[語法快取及模組批次核對](docs/cache.zh-TW.md)。另以[不同目錄的完整執行檔](docs/reproducible.zh-TW.md)檢查是否可重現。

**1.3 新功能**　自訂模組、執行期流程控制、索引檢查、CSV、互動模式、專案指令、[數值函式](compiler/fxx/MATH.zh-TW.md)與可選用的[跨程序排程快取](compiler/fxx/CACHE.zh-TW.md)。

</details>

## 哪些工作會送到哪裡

| 指令 | 執行方式 |
| --- | --- |
| `fpp run` / `build` | 產生原生 CPU 程式，可用 `--llvm` 選擇 Flang 和 LLVM。自動模式能把符合條件的大型 FP32 逐元素運算融合後送到 Metal。 |
| `fpp wasm` | 把支援的數值核心編譯成瀏覽器可執行的 WebAssembly。[弦振動實驗室](examples/waves/README.md)提供純量與 SIMD 兩種版本。 |
| `fpp ptx` | [指定目標的 NVIDIA PTX](examples/cuda/README.md)，實卡核對固定三層分類器。 |
| `fpp object` | 產生可由其他語言呼叫的 C ABI 核心，例如[能階間距比](research/spectra/native/gap.fplus)。 |
| `fpp adaptive` | 對支援的固定矩陣乘法，試跑 CPU、Metal、Core ML 的不同分工，驗證結果後重用排程。Core ML 決定實際使用的裝置。 |

[語法與限制](compiler/fxx/LANGUAGE.zh-TW.md) · [安裝與專案操作](CLI.zh-TW.md) · [Fortran 原始碼](compiler/fxx/src) · [M5 預覽版驗收通過 38 組](VALIDATION.zh-TW.md)

## Apple M5 實測

下列 1.4 預覽版 12 的結果來自同一台 Apple M5，記憶體為 32 GiB。各欄為對照耗時除以 F++ 耗時，1.00× 表示速度相同。[量測方法](benchmarks/verification12.md)列出輸入、環境與精度檢查。

| 工作負載 | GNU | LLVM | 比較基準 |
|---|---:|---:|---|
| [9 個原生核心對照 C++](benchmarks/results/language/series12/comparison.csv) | 1.010× | 1.020× | 每題在已測過的 Clang 與 GCC C++ 實作中取最快者 |
| [9 個原生核心](benchmarks/results/language/series12/strongest.csv) | 1.010× | 1.019× | 各題最快的合格 C++ 或 Rust 版本 |
| [5 類科學計算](benchmarks/results/scientific/series12/verification.json) | 1.045× | 1.019× | 同組科學計算對照 |
| [MNIST 訓練步速](benchmarks/results/ai/vision12/summary.csv) | 1.451× | 1.312× | 受測最快 PyTorch，F++ 測試正確率中位數 97.89% |

前兩列使用相同的 9 個核心，分別與兩組基準比較。計時只含暖機後的核心運算，不含編譯與程序啟動。[完整計時與適用範圍](benchmarks/language/README.md)

[Qwen3 BF16](benchmarks/results/ai/qwen12/summary.csv) 路徑共用 MLX，180/180 次逐 token 一致。相對 MLX，提示處理 1.1007×，解碼 1.0026×。原生混合精度只有 80/180 次一致。科學計算中的求解器為 0.823× 和 0.795×。目前資料無法支持普遍快兩倍的說法。

## 實際跑過哪些硬體

[![F++ 1.4 · Apple M5 第一次並行測試第三批的 CPU 工作區間、GPU 與 ANE 硬體時間，白點為 CPU 取樣](assets/preview14.svg)](docs/cloud.zh-TW.md)

- **Apple M5**　[38 組測試](docs/results/m5-1a59f21.json)通過。[三裝置追蹤](benchmarks/results/ai/heterogeneous/wide/trace/cpu_summary.csv)在 672 批的 GPU 與 ANE 硬體重疊期間取樣到 CPU 工作。上圖展示其中一批。
- **Windows、Linux、macOS**　[六組託管主機測試](https://github.com/bally65/FPlusPlus/actions/runs/50451870171)全數通過。每種系統都測了 x86-64 和 ARM64，驗證 CPU 建置、執行與純量自舉。
- **NVIDIA Tesla T4**　[Colab 實測](docs/cloud.zh-TW.md)以 1,000 筆合成影像跑十輪，778 萬個 FP32 值逐位元比對零差異。另一組 30 次配對中，共用 CUDA 環境相對十次分開呼叫的中位加速為 9.12×。[在專用 GPU 執行階段重跑](https://colab.research.google.com/github/bally65/FPlusPlus/blob/dd8973a05565a2871593d03384160dc36ba2bb6e/ci/accelerator/FPlusPlus_CUDA.ipynb)，完成或失敗時會釋放執行階段。
- **發行驗證**　[GitHub 簽署聲明](https://github.com/bally65/FPlusPlus/actions/runs/50449564463)涵蓋十個下載檔的核對與來源 SPDX 清單。[48 項中有 47 項](docs/FPlusPlus_General_Language_Review.md)在所列範圍達標，獨立審查和外部採用仍待證明。

<details>
<summary>數值精度、歷次紀錄與獨立審查</summary>

**數值精度**　[與 Rattle 的比較](docs/rattle.zh-TW.md)涵蓋自舉、形式證明與 31 個捨入難例。選用的 F++／Fortran 高精度範例對照 MPFR，兩條後端各有 658,463 組完全一致。這是有限測試。

**[驗收表](docs/acceptance.tsv) · [逐項報告](docs/FPlusPlus_General_Language_Review.md) · [光譜研究](research/spectra/README.zh-TW.md)**　下載後可離線開啟 [48 項互動清單](docs/checklist.html)、[M5 比較圖](docs/measurements.html)及[三裝置時間軸](benchmarks/results/ai/heterogeneous/wide/trace/index.html)。

</details>

## 主分支的 M1 實驗功能

[原生工具與自舉](docs/native-tools.zh-TW.md) · [純量自舉編譯器](compiler/fxx/tools/bootstrap/README.md)可以建置弦振動網頁的封裝程式。Core ML 投影與驗收報表也已改由 F++ 產生。完整的張量編譯器仍用 Fortran 實作。

M1 是語言開發里程碑，原有 1.4 預覽版仍是預設模式。請用[主分支原始碼](https://github.com/bally65/FPlusPlus/archive/refs/heads/main.zip)試用新功能。[中文實測與限制](docs/m1.zh-TW.md) · [語言規格](spec/m1/LANGUAGE.md) · [重跑方式](conformance/m1/README.md)

<details>
<summary>M1 指令、五項實測和限制</summary>

```sh
./fpp --features
./fpp run conformance/m1/feedback/hydrogen.fplus --std=m1 -- 400
./fpp check conformance/m1/borrow/valid.fplus --borrow-check
```

| 改動 | 實測 | 適用範圍 |
|---|---|---|
| 固定位移與條件計數 | [GNU 從 0.518 降至 0.141 秒，C 為 0.146 秒](benchmarks/results/m1/scalar3/times.json) | Apple M5，5,000 萬次蒙地卡羅取樣，15 輪配對 |
| 受檢 i32 矩陣迴圈 | [核心速度為 Rattle 的 2.76～11.72 倍](benchmarks/results/m1/README.md) | 三台 Linux 主機各自在同一核心比較。完整程序為 1.00～5.68 倍，F++ 峰值記憶體為 1.17～1.97 倍 |
| M5 小矩陣批次 | [同一支 F++ 程式，整批快 4.04～4.09 倍](benchmarks/m1_batch/README.md) | 16 筆 128 階矩陣，與分開啟動 16 個程序比較 |
| 原生緩衝區 | [37 個拒絕案例和 1,546 次範圍判定](conformance/m1/borrow/README.md) | 僅涵蓋受檢的 Buffer、View 與 MatrixStorage |
| 合成 FP32 分類器 | [63,018,000 個數值逐位相符](docs/results/m1/t4-energy.json) | NVIDIA T4，包含隱藏層。未衡量模型準確率 |

[![三輪整數矩陣核心、完整程序和記憶體成本](assets/m1-matrix.svg)](docs/rattle.zh-TW.md)

[先前版本](benchmarks/matrix_i32/README.md)在八個條件都落後 Rattle。這次的改善來自緊密的 i32 儲存、可證明安全的迴圈特化，以及同時計算多個獨立欄位。結果只適用於這些程式和輸入。

</details>

## 文件與範例

| 想了解的功能 | 文件和可執行範例 |
|---|---|
| 語言 | [新語法](compiler/fxx/LANGUAGE.zh-TW.md) · [泛型與函式](docs/language-tools.zh-TW.md) · [i64 迴圈](compiler/fxx/tests/v14/range64.fplus) · [JSON 解析器](compiler/fxx/stdlib/json.fplus) · [讀寫 JSON](examples/json_roundtrip.fplus) |
| 工具 | [自舉與限制](compiler/fxx/tools/bootstrap/README.md) · [編輯器和除錯](docs/editor.zh-TW.md) · [離線套件](examples/local_packages/README.md) · [兩層相依的 Libxc 工程](examples/libxc_package/README.md) |
| 科學運算 | [八組科學對照](benchmarks/scientific/README.md) · [預覽版 12](benchmarks/results/scientific/series12) · [先前結果](benchmarks/results/scientific/series2) · [矩陣實驗](benchmarks/matrix/README.md) · [科學應用](examples/science/README.md) · [XOR](benchmarks/xor/README.md) |
| AI | [低精度與自動微分](docs/ai.zh-TW.md) · [Qwen3](examples/qwen/README.md) · [MNIST](examples/vision/README.md) · [分工和能耗](examples/heterogeneous/README.md) · [M5 原始數據](benchmarks/results/ai) · [PTX](examples/cuda/README.md) · [NVIDIA 主機驗算](examples/cuda/vision/README.md) |
| 系統 | [記憶體和並行](docs/runtime.md) · [多執行緒工具](examples/workers/README.md) · [HTTP 和資料庫](examples/server/README.md) · [C 和 C++](examples/interop/README.md) · [張量回傳](examples/interop/use_tensor.fplus) · [WebAssembly](examples/waves/README.md) |
| 效能 | [C++ 和 Rust](benchmarks/language/README.md) · [原始資料](benchmarks/results/language) · [Go 和 Rust 服務](benchmarks/service/README.md) · [24 題三語言比較](benchmarks/development/README.md) · [20 萬行工程](benchmarks/scale/README.md) |
| 部署 | [平台矩陣](docs/platforms.zh-TW.md) · [整合測試](ci/README.md) · [簽章與物料清單](tools/release/README.md) · [版本和升級](docs/compatibility.md) |

<details>
<summary>黎曼零點與重原子能階</summary>

改變磁場方向，能階之間的間距會怎麼變？我們用鈰、釷的能階表建立簡化模型，將模擬的間距比與 10,000 個黎曼 ζ 函數零點比較。F++ 負責矩陣實部與虛部、塞曼位移和間距比，Python 組織實驗，SciPy 求特徵值。

![鈰、釷在兩個角度下的累積分布，減去黎曼零點的累積分布](assets/gap-ratios.svg)

曲線越靠近水平零線，分布越接近。等效場從 0° 傾斜到 20° 時，釷模型的平均間距比從 **0.528514 升至 0.601367**。保留驗證的零點樣本為 **0.601933**。兩種原子的共同最佳參數需要模型中的 **1,600 T 等效場**。在 1～10 T 的測試中沒有重現相近結果。這項統計比較無法證明黎曼猜想，也尚未得到實驗室量測的驗證。

```sh
./fpp examples/spacing.fplus
./fpp examples/zeeman.fplus -- 1
```

[完整模擬、假設與資料來源 →](research/spectra/README.zh-TW.md) · [13,440 次參數掃描的彙整結果](research/spectra/reference/scan.csv) · [保留樣本驗證](research/spectra/reference/validation.csv)

</details>

<details>
<summary>1.3 歷史紀錄 · Apple M5 固定矩陣</summary>

以相同輸入做兩次獨立測試。每格為**第一次／第二次**的暖機後中位時間，單位是毫秒。倍率以四執行緒 Clang++ CPU 耗時除以可跨裝置執行的 F++ 耗時。數字大於 1 表示 F++ 較快。

| M × K × N | F++ 自動排程 | C++ CPU × 4 | Accelerate | CPU 耗時 ÷ F++ |
| --- | ---: | ---: | ---: | ---: |
| 1024 × 1024 × 1024 | 3.752 / 4.268 | 8.006 / 8.003 | 1.098 / 1.096 | **2.13× / 1.88×** |
| 512 × 512 × 512 | 1.289 / 1.268 | 1.058 / 1.056 | 0.173 / 0.173 | 0.82× / 0.83× |
| 768 × 512 × 1024 | 3.036 / 3.173 | 3.099 / 3.097 | 0.475 / 0.477 | 1.02× / 0.98× |
| 1024 × 512 × 2048¹ | 1.999 / 1.943 | 8.263 / 8.264 | 1.119 / 1.120 | 4.13× / 4.25× |

¹ 最後一組限制為 0.25 的整數倍，前三組使用一般 FP32。兩次自動排程共 **528,482,304 個輸出值**都與固定累加順序的 CPU 參考值逐位元相同。Accelerate 四組都最快，前三組有位元差異。512 方陣由 C++ CPU 領先。這些數字只涵蓋一台 Mac 和四種工作負載。

[比較方法、相同排程的 C++ 對照與快取耗時 →](benchmarks/README.zh-TW.md) · [原始 CSV](benchmarks/results) · [重算表格](benchmarks/summarize.fplus)

</details>

有想重現的計算案例嗎？歡迎[提供公開測例](https://bally65.github.io/FPlusPlus/?lang=zh#share)或[回報問題](https://github.com/bally65/FPlusPlus/issues)。請使用合成資料，避免公開私人程式、憑證或模型權重。

---

**獨立原始碼發行版**　源自 [fgpu](https://github.com/bally65/fgpu)，已包含所需元件。[MIT 授權](LICENSE) · [第三方聲明](THIRD_PARTY_NOTICES.md)。[重畫 M5 時間軸](assets/preview.py) · [重畫光譜圖](assets/plots.py)。
