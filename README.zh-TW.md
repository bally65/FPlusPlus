![F++ 1.3 · Apple Silicon 數值運算 · 釷原子模擬能階](assets/fplusplus.svg)

<div align="center">

[English](README.md) · **繁體中文**　 | 　[下載 1.3.0](https://github.com/bally65/FPlusPlus/releases/tag/v1.3.0) · [入門教學](GUIDE.zh-TW.md) · [M5 實測](benchmarks/README.zh-TW.md) · [光譜研究](research/spectra/README.zh-TW.md) · [MIT](LICENSE)

</div>

# F++ 1.4 開發預覽版 12

用縮排、函式和 `@` 描述資料處理與矩陣運算。F++ 會推導形狀和精度並編譯為原生程式。主要編譯器、LLVM IR 產生器與裝置排程器使用 Fortran。另有一套用 F++ 實作的純量編譯器，可以重建自己。

**[48 項互動清單](docs/checklist.html)　·　[完整驗收報告](docs/FPlusPlus_General_Language_Review.md)　·　[M5 六類實測](docs/measurements.html)　·　[12 組效能取捨](benchmarks/results/tradeoffs/explorer.html)　·　[M5 三裝置時間軸](benchmarks/results/ai/heterogeneous/wide/trace/index.html)**

在目前測試範圍內，45 項局部達標，3 項部分完成。已在 M5 實機通過 [38 組測試](compiler/fxx/results/v14/acceptance.log)。其他主機採模擬或轉譯，NVIDIA 仍待實卡驗證，也尚無長期發行者身分和獨立審核。這是本機預覽版，頁首的公開發行連結及歷史數據仍對應 1.3。

**從 1.3 升級**　預覽版 12 修正了共用目錄誤用舊編譯器的問題，新增[語法快取及模組批次核對](docs/cache.zh-TW.md)。另以[不同目錄的完整執行檔](docs/reproducible.zh-TW.md)檢查是否可重現。

## 先跑一個程式

在 macOS 安裝 zsh 與 GNU Fortran，解壓後在專案根目錄執行。下列[短程式](examples/observations.fplus)讀取四筆 [JSON 觀測資料](examples/observations.json)，統計中文站名、計算三個通道的平均值 4、8、12，並逐一印出大於 2⁵³ 的精確整數識別碼。

```sh
./fpp run examples/observations.fplus --cpu --deny-unsafe -- examples/observations.json
./fpp self verify
```

[完整 M5 示範](FPlusPlus-Preview.command)另有動態 CSV、係數驗算、矩陣乘法與符合硬體條件時的 SME 融合乘加。想直接檢查資料，可用 Python 3.12 以上執行 `python3 -B tools/report/verify.py`。它會離線重算已記錄的資料，不會重新下載權重或訓練。Windows 建置請見[原始碼與工具說明](compiler/fxx/tools/windows/README.md)。

| 想了解的功能 | 文件和可執行範例 |
|---|---|
| 語言 | [新語法](compiler/fxx/LANGUAGE.zh-TW.md) · [泛型與函式](docs/language-tools.zh-TW.md) · [i64 迴圈](compiler/fxx/tests/v14/range64.fplus) · [JSON 解析器](compiler/fxx/stdlib/json.fplus) · [讀寫 JSON](examples/json_roundtrip.fplus) |
| 工具 | [自舉與限制](compiler/fxx/tools/bootstrap/README.md) · [編輯器和除錯](docs/editor.zh-TW.md) · [離線套件](examples/local_packages/README.md) · [兩層相依的 Libxc 工程](examples/libxc_package/README.md) |
| 科學運算 | [八組科學對照](benchmarks/scientific/README.md) · [逐次結果](benchmarks/results/scientific/series2) · [矩陣實驗](benchmarks/matrix/README.md) · [科學應用](examples/science/README.md) · [XOR](benchmarks/xor/README.md) |
| AI | [低精度與自動微分](docs/ai.zh-TW.md) · [Qwen3](examples/qwen/README.md) · [MNIST](examples/vision/README.md) · [分工和能耗](examples/heterogeneous/README.md) · [M5 原始數據](benchmarks/results/ai) · [PTX](examples/cuda/README.md) · [NVIDIA 主機驗算](examples/cuda/vision/README.md) |
| 系統 | [記憶體和並行](docs/runtime.md) · [多執行緒工具](examples/workers/README.md) · [HTTP 和資料庫](examples/server/README.md) · [C 和 C++](examples/interop/README.md) · [張量回傳](examples/interop/use_tensor.fplus) · [WebAssembly](examples/waves/README.md) |
| 效能 | [C++ 和 Rust](benchmarks/language/README.md) · [原始資料](benchmarks/results/language) · [Go 和 Rust 服務](benchmarks/service/README.md) · [24 題三語言比較](benchmarks/development/README.md) · [20 萬行工程](benchmarks/scale/README.md) |
| 部署 | [平台矩陣](docs/platforms.zh-TW.md) · [整合測試](ci/README.md) · [簽章與物料清單](tools/release/README.md) · [版本和升級](docs/compatibility.md) |

## 固定形狀的基本用法

```python
def energy(x):
    return sum(x ** 2)

a = [[1, 2, 3], [4, 5, 6]]
b = [[1, 2], [3, 4], [5, 6]]
print(a @ b)
print(energy(a))
print(energy([3, 4]))
```

## 跑第一個範例

在 Apple Silicon Mac 上若尚未安裝 GNU Fortran，可先用 `brew install gcc` 安裝。請在有寫入權限的目錄執行。

```sh
./fpp doctor
./fpp compiler/fxx/samples/quick.fplus
```

前兩列會印出 `22 28` 和 `49 64`，接著是 `91` 與 `25`。輸入 `./fpp repl` 可以逐行試算。執行 `./FPlusPlus-Start.command` 可離線完成[線性迴歸](examples/regression/main.fplus)、自動測試與原生程式建置。

**1.3 新功能**　自訂模組、執行期流程控制、索引檢查、CSV、互動模式、專案指令、[數值函式](compiler/fxx/MATH.zh-TW.md)與可選用的[跨程序排程快取](compiler/fxx/CACHE.zh-TW.md)。

## 哪些工作會送到哪裡

| 指令 | 執行方式 |
| --- | --- |
| `fpp run` / `build` | 產生原生 CPU 程式，可用 `--llvm` 選擇 Flang 和 LLVM。自動模式能把符合條件的大型 FP32 逐元素運算融合後送到 Metal。 |
| `fpp object` | 產生可由其他語言呼叫的 C ABI 核心，例如[能階間距比](research/spectra/native/gap.fplus)。 |
| `fpp adaptive` | 對支援的固定矩陣乘法，試跑 CPU、Metal、Core ML 的不同分工，驗證結果後重用排程。Core ML 決定實際使用的裝置。 |

[語法與限制](compiler/fxx/LANGUAGE.zh-TW.md) · [安裝與專案操作](CLI.zh-TW.md) · [Fortran 原始碼](compiler/fxx/src) · [M5 預覽版驗收通過 38 組](VALIDATION.zh-TW.md)

## Apple M5 實測

以相同輸入做兩次獨立測試。每格為**第一次／第二次**的暖機後中位時間，單位是毫秒。倍率以四執行緒 Clang++ CPU 耗時除以可跨裝置執行的 F++ 耗時。數字大於 1 表示 F++ 較快。

| M × K × N | F++ 自動排程 | C++ CPU × 4 | Accelerate | CPU 耗時 ÷ F++ |
| --- | ---: | ---: | ---: | ---: |
| 1024 × 1024 × 1024 | 3.752 / 4.268 | 8.006 / 8.003 | 1.098 / 1.096 | **2.13× / 1.88×** |
| 512 × 512 × 512 | 1.289 / 1.268 | 1.058 / 1.056 | 0.173 / 0.173 | 0.82× / 0.83× |
| 768 × 512 × 1024 | 3.036 / 3.173 | 3.099 / 3.097 | 0.475 / 0.477 | 1.02× / 0.98× |
| 1024 × 512 × 2048¹ | 1.999 / 1.943 | 8.263 / 8.264 | 1.119 / 1.120 | 4.13× / 4.25× |

¹ 最後一組限制為 0.25 的整數倍，前三組使用一般 FP32。兩次自動排程共 **528,482,304 個輸出值**都與固定累加順序的 CPU 參考值逐位元相同。Accelerate 四組都最快，前三組有位元差異。512 方陣由 C++ CPU 領先。這些數字只涵蓋一台 Mac 和四種工作負載。

[比較方法、相同排程的 C++ 對照與快取耗時 →](benchmarks/README.zh-TW.md) · [原始 CSV](benchmarks/results) · [重算表格](benchmarks/summarize.py)

## 黎曼零點與重原子能階

改變磁場方向，能階之間的間距會怎麼變？我們用鈰、釷的能階表建立簡化模型，將模擬的間距比與 10,000 個黎曼 ζ 函數零點比較。F++ 負責矩陣實部與虛部、塞曼位移和間距比，Python 組織實驗，SciPy 求特徵值。

![鈰、釷在兩個角度下的累積分布，減去黎曼零點的累積分布](assets/gap-ratios.svg)

曲線越靠近水平零線，分布越接近。等效場從 0° 傾斜到 20° 時，釷模型的平均間距比從 **0.528514 升至 0.601367**。保留驗證的零點樣本為 **0.601933**。兩種原子的共同最佳參數需要模型中的 **1,600 T 等效場**。在 1～10 T 的測試中沒有重現相近結果。這項統計比較無法證明黎曼猜想，也尚未得到實驗室量測的驗證。

```sh
./fpp examples/spacing.fplus
./fpp examples/zeeman.fplus -- 1
```

[完整模擬、假設與資料來源 →](research/spectra/README.zh-TW.md) · [13,440 次參數掃描的彙整結果](research/spectra/reference/scan.csv) · [保留樣本驗證](research/spectra/reference/validation.csv)

---

**獨立原始碼發行版**　源自 [fgpu](https://github.com/bally65/fgpu)，已包含所需元件。[MIT 授權](LICENSE) · [第三方聲明](THIRD_PARTY_NOTICES.md)。封面取自同一次模擬中的十四條釷能階軌跡。[重繪圖表](assets/plots.py)。
