# F++ 通用語言實作與 M5 驗收

**[1.4.0 預覽版 12](https://github.com/bally65/FPlusPlus/releases/tag/v1.4.0-preview.12) 與後續雲端驗收** · Apple M5，32 GiB，macOS 27.2.1 arm64 · 起點為 [1.3.0 的 6bcbb60](https://github.com/bally65/FPlusPlus/tree/6bcbb60913eecd173c606bd5d6bbd1318ca40ef0)。

本版修正從 1.3 升級時可能重用舊編譯器的問題，新增語法快取和 Fortran 批次模組核對。十個應用從 20 個獨立目錄重建，100 對執行檔完全相同。前版的自舉、i64 迭代、切片、訊號峰值、三對角殘差和 NVIDIA 分類器均保留。原始 1.3 審查的 48 條要求逐項保留。

[互動驗收清單](checklist.html) · [M5 效能圖](measurements.html) · [新版語法](../compiler/fxx/LANGUAGE.zh-TW.md) · [48 項對照表](acceptance.tsv) · [功能測試](../compiler/fxx/results/v14/acceptance.log) · [效能原始紀錄](../benchmarks/results/language/series12/raw.csv) · [重現方法](../benchmarks/language/README.md)

## 驗收進度

**47 / 48 項在受測範圍達標（97.92%）**，1 項部分完成。原始預覽版為 45 項，後續新增[六組原生主機與 Tesla T4](cloud.zh-TW.md)。原先半分制的等權試算為 99.0%，不能換算成產品成熟度或剩餘工時。

[泛型與工具](language-tools.zh-TW.md) · [API 與相容性](compatibility.md) · [跨平台結果](platforms.zh-TW.md) · [C / C++](../examples/interop/README.md) · [離線 WebAssembly 應用](../examples/waves/README.md)

## 預覽版 12 的 M5 複測

[六類互動比較](measurements.html) · [原始測量條件](../benchmarks/verification12.md) · [執行檔一致性](reproducible.zh-TW.md) · [38 組回歸](../compiler/fxx/results/v14/acceptance.log)

在同一台 M5 上，將正式計時與本專案的虛擬機及整合測試分開。各組使用相同的精度、資料和參考程式。速度比高於 1 表示 F++ 較快。歷史量測和本輪分開列出。

| 挑戰 | 最新測量 | 判定 |
|---|---|---|
| [B02 原生核心](../benchmarks/results/language/series12/strongest.csv) | 九項逐一對照合格 C++ 與 Rust。綜合 GNU 1.010 倍、LLVM 1.019 倍。最慢項中位數為 0.943 與 0.970 倍 | 本批達標 |
| [B03 科學計算](../benchmarks/results/scientific/series12/verification.json) | 五類綜合 GNU 1.045 倍、LLVM 1.019 倍。兩個後端在十輪中均同時通過整體和強項門檻 | 本批達標 |
| [B04 推論](../benchmarks/results/ai/qwen12/summary.csv) | BF16 提示 1.1007 倍，解碼 1.0026 倍。逐 token 一致 180／180。原生混合精度 80／180 | 本批達標，BF16 共用 MLX |
| [B05 訓練](../benchmarks/results/ai/vision12/summary.csv) | GNU 與 LLVM 相對最快 PyTorch 的配對步速分別為 1.451、1.312 倍。兩者的測試正確率中位數均為 97.89% | 本批達標 |

**如何解讀 1.1007 倍。** 提示處理的配對重抽樣 95% 區間為 1.0995～1.1029 倍，橫跨 1.10 的挑戰值。點估計過線，仍無法證實穩定快 10%。解碼的區間為 1.0015～1.0032 倍。獨立混合精度若只比第一個 token，180 組都一樣，但比到結束只剩 80 組一致。[逐題分歧位置](../examples/qwen/README.md)中，最快在第 5 個 token 分歧。

**數值契約。** [九個核心](../benchmarks/results/language/startup12/translation.csv)在前後兩版產生的 Fortran 及 LLVM 物件檔均相同。[科學計算重播](../benchmarks/results/scientific/replay12/verification.json)採用預覽版 11 第二批的種子。另以十組新輸入核對 1,645,260 對 FP64 數值，對參考的最大絕對誤差為 1.421e-12。與手寫三對角方法對照，FFT 中位數為 1.207 和 1.177 倍，振動為 1.322 和 1.174 倍，求解器為 0.823 和 0.795 倍。

**推論及訓練。** 同一模型的各種方法載入同一份本機權重。三種模型、六個輸入、十輪配對共 540 份輸出，都與前次同方法的序列相同。BF16 的跨案例最小提示和解碼比為 1.008 和 0.979，每組最高 footprint 比值的最大值為 1.021，最差單輪 RSS 比為 0.950。以十組初始值共跑 80 次 MNIST 訓練，F++ 的 20 份檢查點與前次逐一相同。用 PyTorch 重播各份 F++ 檢查點時，20 萬個分類完全相同。各自訓練的融合 SGD 對照與 F++ 有 228 筆分類不同。

**可重現性。** 修正建置路徑及張量步長宣告後，從 20 個獨立目錄建置十個應用，100 對完整執行檔相同。這包含兩個 Qwen3 介面、兩個訓練程式及兩個異質運算程式。使用相同四個已建好的動態函式庫。未比較不同工具鏈間的機器碼。初版的機器碼差異，以及只修正切片後仍未通過的科學程式，都保留在[失敗與修正紀錄](reproducible.zh-TW.md)。

**部署範圍。** B06 服務和 B10 等速能耗仍採原批次。本版另以[實際裝置程式做功能重測](../compiler/fxx/results/quality/model-build.log)，12 個配置各核對 10,000 個分類。較早的硬體取樣只能解釋當時的程式與負載。

## 第 12 份預覽的升級修正

同一目錄內明確共用 `FPLUS_BUILD_DIR` 時，預覽版 11 可能把新程式交給 1.3 的舊前端。先前[已能跑舊程式卻無法解析新版 JSON](../compiler/fxx/results/quality/upgrade/preview11-shared.log)。本版改用[依內容分開的快取](cache.zh-TW.md)。已用 1.3 原始碼驗證[預設目錄](../compiler/fxx/results/quality/upgrade/preview12-standard.log)與[共用目錄](../compiler/fxx/results/quality/upgrade/preview12-shared.log)兩種安裝。在同一專案升級、執行新語法、還原和保留使用者檔案都成功。

### M5 上核對內容的成本

[命令列 150 次記錄](../benchmarks/results/language/startup12/trials.csv)使用相同的 `print(4+3)`。每個設定暖機兩次再跑 30 個獨立程序，逐輪打亂順序。耗時包含啟動、轉譯、檢查、結束和必要的執行。數值越低越好。

| 每次命令 | 預覽版 11 | 預覽版 12 |
|---|---:|---:|
| 完整 `check` | 33.50 ms | 42.01 ms |
| `check --cache` | 當時未提供 | 27.02 ms |
| `run --cpu --cache` | 62.81 ms | 66.52 ms |

完整 `check` 仍會執行外部 Fortran 語法檢查。`check --cache` 命中時仍會處理 F++ 的來源、變更的相依、未使用函式與所選安全政策。這是小程式啟動成本，不能當成應用內數值核心的速度。[完整統計](../benchmarks/results/language/startup12/summary.csv)包含最慢觀察值。

### 20 萬行的逐檔和批次比較

對 203,584 行的 [Libxc 非官方移植](../benchmarks/scale/README.md)，以同版驅動、相同快取起點和四個編譯工作，交替先跑逐檔或批次。全程不使用完整程式快取。下表為十輪中位數，速度比為各輪逐檔時間除以批次時間後的中位數。末欄列出排序第 2 與第 9 筆。

| 分離編譯 | 逐檔 | 批次 | 配對速度比 | 區間 |
|---|---:|---:|---:|---:|
| 未修改 | 6.264 秒 | 5.996 秒 | 1.047 倍 | 1.029／1.058 |
| 修改一個檔案 | 9.618 秒 | 9.331 秒 | 1.033 倍 | 1.012／1.039 |

批次核對在未修改和單檔變更兩種情境各十輪都比較快。同一批[四十次建置](../benchmarks/results/scale/paired12/trials.csv)共 1,137,760 個 FP64 值，都和對應的 C++ 版本逐位元相符。20 對執行檔逐位元組相同。修改時只編譯 1／114 個單元。先行的[單次全量建置](../benchmarks/results/scale/paired12/initial.json)為 120.601 秒，僅作準備，不能代表十輪冷建置。原先與 C++ 的 10 輪全量及增量差距仍保留在 B07。

[第一次的測試](../benchmarks/results/scale/paired12/initial-attempt/failure.log)誤以為只有第一個輸出應該改變。實際上，十種修改分別影響 162 個函式與 5,254 個值。修正比較方式後，每次都在 C++ 做相同的修改，並用完整輸出判定。第一次的測試沒有混入正式統計。

## 這一版能獨立完成的工作

- [純量編譯器](../compiler/fxx/tools/bootstrap/README.md)的詞法與語法解析、型別與名稱檢查、控制流程和 Fortran 產碼由兩個 F++ 模組完成。`./fpp self kit NEW_FOLDER` 可匯出獨立工具包。用 GNU Fortran 和 zsh 從啟動原始碼開始，不需完整的 F++ 工具鏈或 Python。十輪三代共 30 份輸出與啟動檔逐位元組相同。
- [離線套件庫](../examples/libxc_package/README.md)從第三方 Libxc 的非官方移植做出兩層相依。113 份來源、114 個編譯單元、2,115 個函式在新建置後完整核對。極小常數乘積仍有下溢警告。10 組輸入中的 284,440 個結果均與對照相同。
- [數值效能](../benchmarks/scientific/README.md)在預覽版 11 的兩批共 20 輪中，GNU 有 20 輪、LLVM 有 19 輪同時達到綜合 90% 及兩類領先 10% 的門檻。矩陣及 FFT 使用 Apple Accelerate。綜合結果無法外推為一般程式都有相同優勢。

### 原先三項缺口的驗證進度

| 項目 | 現有證據 | 還缺什麼 |
|---|---|---|
| S07 平台支援 | [六組 GitHub 託管主機](cloud.zh-TW.md)原生建置與執行成功 | CPU 功能範圍達標。跨機效能及完整 Windows 系統模組未驗 |
| A05 裝置擴展 | M5 三路取樣與 [Tesla T4 逐位元比對和計時](cloud.zh-TW.md) | 裝置執行與追蹤達標。T4 測試限固定三層網路與合成資料 |
| E04 供應鏈與生態 | [GitHub 簽署聲明](cloud.zh-TW.md)、預覽簽章、[離線驗證](../tools/release/README.md)、修補政策及第三方移植 | 獨立安全審查、實際外部採用和長期維護證據 |

V08 在預覽版 11 從部分完成升到局部達標，依據是獨立工具包可由兩個 F++ 模組重建編譯器，再建置真正用於 `fpp migrate --self` 的工具。這個判定只涵蓋純量編譯器。完整的張量、泛型和裝置工具鏈仍以 Fortran 為主。

## 新版檢查的重點

[12 組取捨互動圖](../benchmarks/results/tradeoffs/explorer.html) · [M5 逐批硬體時間軸](../benchmarks/results/ai/heterogeneous/wide/trace/index.html) · [24 題三語言實驗](../benchmarks/development/README.md) · [品質門檻](../ci/README.md) · [簽章與物料清單](../tools/release/README.md)

| 這次想確認的事 | 已驗證的結果 | 使用限制 |
|---|---|---|
| 一般程式能否更好寫 | 字串切割、計數、預設鍵值、列舉和 JSON 指標可以直接用。三種語言共寫 72 份程式，1,440 組驗收輸入皆正確 | 同一個 AI 寫所有版本，第一輪完工時間比 1.165 未過，第二輪 1.088，合併 1.095。文字與資料流八題為 1.196 |
| 不改加總順序能否省時間 | 在動態陣列的 `sum(x * f64(0.5) + b)` 省掉兩份中間陣列。十次配對中位數，GNU 為 2.10 倍，LLVM 為 2.30 倍 | 分母是明確存下兩個中間結果的寫法。這個比值只適用於此算式，沒有與 MLX 比較 |
| 手動指定八路加總有何代價 | 在這批精確輸入上，GNU 與 LLVM 的吞吐是手寫八路 Fortran 的 87.9% 及 90.6%。五種建置共 3,500 個捨入結果符合各自的順序 | 切換為八路後，50 例中 FP32 有 26 例和循序不同，FP64 有 20 例。預設保留循序 |
| 實際有三路一起運算嗎 | 寬模型 702 批有 CPU 執行取樣落在 GPU 與 ANE 硬體交集。三個區間的頭尾各留 5 微秒後有 672 批，其中 637 批的堆疊包含 SGEMM | 取樣只能確認當下。小模型與兩組循序對照都沒有符合的取樣點 |
| 跨平台有哪些實證 | 相同 CPU 前端在 M5、Rosetta、兩種 Linux 和兩種 Windows PE 執行環境產生程式並執行 | Windows 採 Wine，Linux 採 QEMU。只有 macOS arm64 的 M5 是這次的原生硬體 |

[覆蓋率清單](../compiler/fxx/results/quality/coverage/coverage.json)記錄 6,754 行可執行程式碼，其中觸及 6,246 行。以 [10,000 份語法輸入](../compiler/fxx/results/quality/grammar-10k/grammar.json)進行正反例測試，內容相異者有 9,683 份。另用新種子產生 320 份有獨立判定值的程式，五種模式共 1,600 次。受管記憶體在正常及錯誤回傳時都需要清理，並以[原生檢查](../compiler/fxx/results/quality/sanitizers.log)確認受測操作的行為。一般來源可啟用 `--deny-unsafe`。這個選項不提供作業系統隔離。

表格將舊案例和新增案例分開解讀。既有模型、電力與大專案測試皆保留當時的工具鏈、試驗條件和失敗紀錄，沒有在每次編譯器變更後重新訓練或重算全部歷史項目。本次獨立重跑的項目請見文首的預覽版 12 複測。

## 先前科學運算的嚴格對照

[新版第一批](../benchmarks/results/scientific/series1/summary.csv)和[第二批](../benchmarks/results/scientific/series2/summary.csv)各有十組輸入。依同一組內的最快合格參考比較，包含事先知道三對角結構的手寫版本。數值大於 1 代表 F++ 較快。

| 預覽版 11 中位數 | GNU 第 1 批 | GNU 第 2 批 | LLVM 第 1 批 | LLVM 第 2 批 |
|---|---:|---:|---:|---:|
| 矩陣 | 0.921 | 0.915 | 0.918 | 0.912 |
| FFT | 1.210 | 1.205 | 1.184 | 1.177 |
| 稀疏 | 0.994 | 0.994 | 1.063 | 1.061 |
| 求解器 | 0.815 | 0.818 | 0.789 | 0.796 |
| 振動模擬 | 1.337 | 1.319 | 1.194 | 1.176 |
| **五類等權** | **1.041** | **1.036** | **1.019** | **1.015** |

[改動前的複測](../benchmarks/results/scientific/preview11/verification.json)中 LLVM 只有一輪同時通過。更新版直接讀取實數訊號欄位，照樣計算完整 FFT 和所有非負頻率，保留原始方程組的殘差檢查。[重播同一批資料](../benchmarks/results/scientific/replay11/verification.json)時 3,290,520 個值完全相同。新一輪則換用兩批新輸入。第二批的第 6 輪 LLVM 振動降到 0.539 倍，綜合 0.865 倍，保留在正式成績中。求解器仍有差距，不能宣稱一般科學計算穩定領先。

### 原始完整頻譜版本

以下是較早的十輪結果，保留當時 LLVM 未達標的紀錄。

[測量方式與完整表格](../benchmarks/scientific/README.md) · [逐輪資料](../benchmarks/results/scientific/m5/paired.csv) · [完整性核對](../benchmarks/results/scientific/m5/verification.json) · [額外數值測試](../compiler/fxx/results/scientific/numerical.log)

在 M5 用 10 批新輸入，將直接使用已知矩陣結構的手寫程式也包括在內。每輪先找精度合格的最快對照，組內和五類之間分別取幾何平均。下表是十次配對速度比的中位數及排序第 2 到第 9 筆。數值大於 1 表示 F++ 較快。

| 工作類別 | GNU 倍數 | LLVM 倍數 |
|---|---:|---:|
| 矩陣 | 0.915（0.910～0.922） | 0.916（0.905～0.920） |
| FFT | 1.202（1.198～1.232） | 1.172（1.156～1.200） |
| 稀疏 | 1.002（0.941～1.058） | 1.033（0.942～1.165） |
| 求解器 | 0.733（0.729～0.739） | 0.652（0.641～0.657） |
| 模擬 | 1.166（1.144～1.183） | 1.006（0.994～1.021） |
| 五類幾何平均 | 0.985（0.973～1.006） | 0.936（0.929～0.961） |

GNU 在 10 輪中每一次都達到綜合 90% 及兩類至少快 10% 的條件。LLVM 只有 3 輪同時通過。最快的相對項目是 GNU 的 1,009 點 FFT，1.573 倍。最慢為三對角分解後重複求解，GNU 為 0.367 倍，LLVM 為 0.270 倍。兩個 F++ 後端共 1,645,260 對輸出逐位元相同。這組工作中，矩陣使用 Accelerate BLAS，FFT 使用 vDSP，振動使用 Fortran 積分與 vDSP 主峰檢查。沒有把外部程式庫的峰值歸給 F++。

## 從編輯器到 20 萬行工程

[編輯與除錯](editor.zh-TW.md) · [離線套件](../examples/local_packages/README.md) · [自舉編譯器](../compiler/fxx/tools/bootstrap/README.md) · [科學專案方法](../benchmarks/scale/README.md) · [建置明細](../benchmarks/results/scale/official/builds.csv)

| 每輪操作 | F++ 秒 | C++ 秒 | F++ 耗時倍數 |
|---|---:|---:|---:|
| 全量建置 | 121.188（119.640～121.362） | 12.774（12.617～12.955） | 9.53 |
| 無修改再建置 | 6.083（6.017～6.159） | 0.058（0.057～0.060） | 104.89 |
| 單一函式修改 | 9.531（9.448～9.595） | 0.478（0.476～0.497） | 19.91 |

每一欄為十次獨立建置的中位數，括號為排序後第 2 到第 9 筆，倍數使用同一輪的配對比值。每次變更只重編一個單元，F++ 重用 113 個，C++ 重用 111 個。F++ 為 22.91 MiB，C++ 為 7.07 MiB。十次全量建置的執行檔在每一種語言中分別逐位元組相同。

大型工程採用 Libxc 7.2.1 的真實公式，按內容和相依關係去重。自動翻譯 2,115 個函式，含 157,326 行數學指派，仍有 282 個函式未轉換。第一批壓力輸入兩邊同時出現 3,266 個非有限值，未列為成功。依定義域調整並改用新種子，284,440 個輸出皆有限且逐位元相同。10 次除錯比較了完整文字輸出。

[另外開啟整個專案的快取](../benchmarks/results/scale/official/whole-project.csv)，十次命中中位數為 0.173 秒。對同一份未修改程式，早一輪增量模式為 6.083 秒。兩組中位數相差約 35 倍，仍慢於 C++ 的 0.058 秒。新測試包含其他本機工作，單次未命中為 138.707 秒。改動原始碼時沒有這項加速。

[名稱查找測試](../benchmarks/results/scale/front/front.csv)由 6.877 秒降至 4.699 秒，十組配對速度中位數為 1.468 倍，20 次生成的 114 份 Fortran 原始碼都相同。這項改善只計前端，整體建置仍慢於 Clang++。

## 裝置並行、計時和能量

[寬網路時間軸](../benchmarks/results/ai/heterogeneous/wide/trace/index.html) · [小網路時間軸](../benchmarks/results/ai/heterogeneous/trace/index.html) · [方法與逐次資料](../examples/heterogeneous/README.md) · [NVIDIA 後端](../examples/cuda/README.md)

| 每批 10,000 張 MNIST | 主要結果 | 判讀限制 |
|---|---|---|
| 寬模型，隱藏層 512 和 256 | 十次重複自動選擇 CPU 1,808 張、GPU 6,144 張、Core ML 2,048 張。每次重複 1,200 批，純推論為最快單裝置的 1.540 倍 | 整個程序首次為 0.941 倍，使用既有快取並重新檢查後為 1.473 倍。分類逐張一致，沒有聲稱浮點分數完全相同 |
| 小模型，隱藏層 128 和 64 | 240 批時自動分工純推論 1.149 倍，1,200 批降到 0.943 倍 | 無法外推為所有模型穩定加速 |
| 寬模型硬體區間 | 3,600 批中有 3,583 批看到 GPU 與 ANE 活動重疊，循序對照為 0 批 | 按主機區間和執行緒 CPU 時間修正，估計 3,565 批三路重疊。另有 672 批取得離各端點至少 5 微秒的 CPU 直接樣本 |
| 固定每秒 100 萬張 | 三路對 GPU 的整機能量估計中位數為 1.079 倍，4／10 組高於 1.10 | [原始計數](../examples/heterogeneous/power.md)含其他程式和顯示器，並未用外部電表。速度和能耗不能混為同一項達標 |
| 減少 CPU 運算 | GPU 7,952、Core ML 2,048 張，純推論 1.171 倍，等速整機能量估計中位數 0.993 倍 | 3／10 組超過 1.10，區間 0.961～1.165。保留一組與編譯重疊的資料，另列敏感度分析 |
| 獨立程序複測 | 70 個程序的最終分類全同。兩路 1.173 倍，三路 1.540 倍。等速兩路整機能量比 0.981，重抽樣區間 0.966～1.020 | 混合模式 112 批逾時，GPU 52 批。這組刻意避開其他重運算，保留所有先前測量 |
| NVIDIA PTX | 8 種架構和 11 個案例共 88 份，NVIDIA ptxas 兩次組譯一致。[三層分類器](../examples/cuda/vision/README.md)在 M5 做十輪執行緒中間碼驗算，77,800,000 個 FP32 元素符合對照，10,000 張影像分類與先前 M5 相同 | [T4 實卡](cloud.zh-TW.md)另用合成資料，不沿用 M5 的正確率 |

## 前一批的 AI 驗證

[精度與計算圖](ai.zh-TW.md) · [Qwen3 比對方式](../examples/qwen/README.md) · [MNIST 訓練與品質](../examples/vision/README.md) · [能源測量限制](../examples/vision/energy/README.md)

- 同一份 Qwen3 權重，三種大小、六個題目、十次獨立重複。F++ 組裝模型並呼叫 MLX 陣列運算，BF16 路徑 180／180 組與 mlx-lm 逐 token 一致。讀取提示速度幾何平均 1.104 倍，解碼 1.003 倍。這是同一運算庫的兩種調用方式。原生 Fortran／Metal 混合精度只有 80／180 組一致，未符合品質要求。
- MNIST 的 80 個程序測試用 10 組初始權重和排列。F++ GNU 和 LLVM 相對每組最快 PyTorch 的訓練步速中位數為 1.447 和 1.313 倍，測試正確率中位數同為 97.89%。兩個編譯器的十對檢查點完全相同。不同框架分別訓練仍有 228／100,000 筆分類差異。
- 下載包不含任何訓練資料或權重。一般回歸可直接跑精度、梯度、異常輸入和存檔續訓測試。完整模型另用本機資料跑，所需版本和方法見上述連結。

## 系統功能和代價

[系統 API](runtime.md) · [檔案工具](../examples/workers/README.md) · [本機 HTTP、TLS 和 SQL](../examples/server/README.md) · [與 Go 和 Rust 的完整比較](../benchmarks/service/README.md)

- 受管理記憶體採用可檢查的代號與世代。已驗證過期視窗、重複釋放及容量限制。五種模式共有 2,560 個並行程序測試，通過 14,748,000 筆工作。兩種架構的模擬 Linux 都另測系統模組。
- [一小時壓測](../compiler/fxx/results/system/hour/summary.log)以 4 個常駐工作執行緒交替處理 128 筆工作和約 40 毫秒間隔，總計 10,697,600 件。RSS 取樣範圍 2,368～3,056 KiB，結束時受管代號和保留位元組均為零。這項長測沒有讓 CPU 持續滿載。
- 新版再用 GNU 及 LLVM [同時跑 600 秒](runtime.md)，將批次間隔縮到 4 毫秒。處理 11,254,528 和 11,968,000 件，結束時受管配置和代號均歸零。主機同時執行模擬器，不以這批數字比較速度。另有[五個模式共 2,560 次程序](../compiler/fxx/results/system/repeat11/stress.csv)全部完成，與先前相同種子及件數。
- 512 條連線的明文與 TLS 各十輪，核對 81,920 筆查詢。另測錯誤主機名、錯誤信任鏈、客戶端停止讀取與逾時。這批案例只開本機回送介面。
- B06 兩批各 300 個程序的計時測試共 4,915,200 筆，錯誤 0 筆。GNU 各組配對中位數的最低吞吐比為 95.0%，最高 P99 比為 109.2%。GNU LTO 亦過門檻，LLVM 各批有三組未過。個別輪次仍可能超出門檻。
- 檔案工具和 HTTP 路由用 F++ 撰寫，編譯器為 Fortran。選用 `--system` 時會連入 POSIX 與 C11 平台程式。`--services` 另用 OpenSSL、SQLite 及 libpq。資料庫查詢及 TLS 函式庫的效能不能單獨歸功於語言。

## 現在可以做什麼

- 泛型函式可以要求一組欄位，或接受一般整數、文字、容器與張量。測試同一簽章的 512 次呼叫只產生一個原生程序。可將函式當值，或使用 `bind` 捕捉環境。無號整數四種寬度每種模式共比對 131,072 個結果。[型別與錯誤測試](../compiler/fxx/results/v14/features.log)
- `--incremental` 和 `--lto` 可獨立編譯檔案。三檔案例各十輪，修改一個函式的建置中位時間由 394 降到 161 毫秒。只重編一個單元，另三個重用。[建置資料](../compiler/fxx/results/v14/modules.csv)
- 同一個 FP64 波動核心在 M5 原生、Rosetta、兩種 WebAssembly 以及 iOS 模擬器共核對 13,056,000 個結果。另在 QEMU 的兩個 Linux 架構從原始碼建置前端，測語言、函式庫和增量建置。Wine 是相容層，Cortex-M4 和 iOS 為模擬器。Windows 的 x86-64 與 ARM64 都在 Wine 執行前端、外部 Fortran 工具和連結後的應用程式。

## 原生 CPU 的兩批複測

九個核心逐項選最快受測 C++ 或 Rust 版本。[第一批](../benchmarks/results/language/series1/strongest.csv)的 GNU 和 LLVM 相對吞吐為 1.012、1.007 倍，[第二批](../benchmarks/results/language/series2/strongest.csv)為 1.012、1.010 倍。最慢單項中位數低至 0.947。綜合接近持平，不能保證每一項都比 C++ 快。

## 較早的核心比較與現行功能測試

| 問題 | 結果 | 證據範圍 |
|---|---|---|
| 負的 FP64 常數有沒有算錯 | `f64(-0.995)` 與 `-f64(0.995)` 的差由 4.76837 × 10⁻⁹ 降為 0 | GNU 及 LLVM 各開 10 個獨立程序，[舊版](../compiler/fxx/results/v14/precision-before.csv)與[新版](../compiler/fxx/results/v14/precision-after.csv)分開保存 |
| 新語言能力能否穩定使用 | M5 通過[38 組回歸](../compiler/fxx/results/v14/acceptance.log)。11 個新案例在兩條後端各跑 10 次，共 220 次通過 | [案例與執行檔大小](../compiler/fxx/results/v14/repeat.csv)及[各項斷言](../compiler/fxx/tests/v14) |
| 是否已超過 C++ | 九組核心接近持平，GNU 為受測最快 C++ 的 100.2%，LLVM 為 100.9% | 同一台 M5、相同資料與精度。另有 [Rust、Clang、GCC 取最快](../benchmarks/results/language/rust-m5/strongest.csv)的測試，GNU 100.1%、LLVM 101.3%。不代表任意專案。這裡採預設乘加順序。另測融合乘加的 16 組 SME 矩陣 |

## 快速試用

下載原始碼包後從根目錄執行。一般 CPU 程式使用 zsh 和 gfortran，JSON 解析本身由 F++ 實作。

```sh
./fpp --version
./fpp run examples/json_inspect.fplus --cpu -- examples/profile.json
./fpp run compiler/fxx/tests/v14/recursive.fplus --debug
./fpp run compiler/fxx/tests/v14/tensors.fplus --llvm
./fpp build examples/json_inspect.fplus --cpu --cache --stats -o inspect
./inspect examples/profile.json
```

`/sample/id` 這一欄會保留 `9007199254740993` 的完整十進位文字。解析失敗時，`JsonDoc` 回傳錯誤和以零起算的位元組位置。檔案寫入只會建立新檔。超過整數範圍、下標越界及未處理的執行錯誤仍會結束程式。

## 矩陣乘法的實用結論

**預設 `@` 保持原本的非融合累加。明確選用 `--sme` 才會在合格靜態圖使用 M5 的融合乘加。** 兩者的數值契約不同。這次沒有替換使用者原來的嚴格模式，也沒有把框架呼叫的速度當成新語言的演算法成績。

- [Fortran 產生器](../compiler/fxx/src/sme.inc)直接發出 LLVM 的 SME 指令。四個 16 × 16 區塊共同計算一個 32 × 32 區域，分段重排資料。這條路徑本身不呼叫 Accelerate。
- 16 種尺寸各啟動十次獨立程序。按試驗編號彙整 F++ SME 相對於 Accelerate 的各尺寸吞吐比值，再跨尺寸取幾何平均，最後取十個值的中位數。整體為 **99.8%**，描述區間 **98.0%～102.3%**。移除最有利的 32 方陣後為 **94.7%**。只看 3,072 到 8,192 的四種大矩陣為 **86.8%**。
- 計時使用可精確表示的二進位小數，逐區塊比較輸出。另在兩種非二進位分母資料上比較 F++ SME 和 Accelerate，合計 **279,590,912** 個 FP32 元素，這些輸入沒有發現位元差異。常規有序 FP32 在 128 方陣一般小數資料中與 SME 有 12,748 個元素的位元不同。不可據此推論任意輸入相等。
- 在這台 M5 上，即使只清空硬體矩陣暫存器，進出串流模式也會改變例外旗標。新入口會還原呼叫前的浮點旗標，呼叫者須直接檢查輸出值。另有 [12 種形狀、兩種排列、兩種輸入](../compiler/fxx/results/v14/sme.csv)的邊界、數值及狀態檢查。

### 第一輪，固定輸入形狀的 FP32 矩陣

以下時間單位是微秒。比值大於 1 代表 F++ SME 在這次測試更快。欄內時間與配對比值分開取中位數。破折號代表該組沒跑有序純軟體版本。

| 方陣邊長 | 有序 GNU | F++ SME | Accelerate | 相對吞吐 | 配對區間 |
|---:|---:|---:|---:|---:|---:|
| 32 | 1.100 | 0.092 | 0.199 | 2.169 | 2.081～2.232 |
| 64 | 8.507 | 0.490 | 0.503 | 1.022 | 1.005～1.067 |
| 96 | 26.978 | 1.257 | 1.233 | 0.993 | 0.960～1.037 |
| 128 | 68.237 | 3.293 | 3.401 | 1.037 | 1.019～1.055 |
| 160 | 124.931 | 4.860 | 4.901 | 1.008 | 0.947～1.138 |
| 256 | 562.429 | 21.979 | 21.845 | 0.996 | 0.944～1.070 |
| 384 | 1,831.500 | 74.357 | 69.095 | 0.952 | 0.821～1.078 |
| 512 | 4,352.000 | 196.812 | 183.125 | 0.915 | 0.869～0.994 |
| 768 | 13,808.500 | 484.250 | 478.250 | 0.985 | 0.959～1.007 |
| 1,024 | 34,137.000 | 1,232.000 | 1,331.500 | 1.080 | 1.065～1.267 |
| 1,536 | 125,356.500 | 4,602.000 | 4,258.500 | 0.924 | 0.905～0.941 |
| 2,048 | 384,246.500 | 10,154.000 | 9,317.500 | 0.918 | 0.912～0.924 |
| 3,072 | — | 37,883.000 | 33,313.500 | 0.881 | 0.876～0.883 |
| 4,096 | — | 92,119.500 | 79,431.500 | 0.862 | 0.858～0.865 |
| 6,144 | — | 310,801.000 | 267,132.500 | 0.859 | 0.858～0.864 |
| 8,192 | — | 740,296.500 | 643,815.000 | 0.869 | 0.868～0.870 |

[完整 CSV](../benchmarks/results/matrix/raw.csv) · [誤差與樣本數](../benchmarks/results/matrix/error.csv) · [速度區間](../benchmarks/results/matrix/paired.csv) · [測試規格與限制](../benchmarks/matrix/README.md)

### 第二輪，七次乘法在什麼時候值得用

同一個區塊流程可把八次子矩陣乘法減為七次。額外加減、工作區和資料搬移可能抵消節省的乘法。下表單位是毫秒。最後一欄採用 Apple SGEMM 作為子程序，和完全由 F++ 產生的 SME 版本分開列出。

| 方陣邊長 | 直接 SME | SME＋Strassen | SME＋Winograd | 直接 Accelerate | Accelerate＋Winograd |
|---:|---:|---:|---:|---:|---:|
| 1,024 | 1.28 | 1.64 | 1.59 | 1.29 | 1.59 |
| 1,536 | 4.75 | 5.31 | 5.16 | 4.31 | 5.12 |
| 2,048 | 10.48 | 12.10 | 11.74 | 9.62 | 13.43 |
| 3,072 | 38.63 | 40.60 | 39.34 | 34.12 | 36.79 |
| 4,096 | 94.00 | 88.31 | 86.32 | 81.38 | 79.92 |
| 6,144 | 318.38 | 304.61 | 298.97 | 273.28 | 268.12 |
| 8,192 | 814.64 | 797.13 | 753.12 | 726.04 | 755.93 |

4,096 方陣的 SME＋Winograd 比直接 SME 快，仍慢於直接 Accelerate。第一輪 8,192 方陣的 Accelerate＋Winograd 約 599.68 毫秒，直接 Accelerate 為 643.82 毫秒。第二輪的配對吞吐比值區間為 0.885～1.180，包含持平，**目前不能說穩定超越**。[第二輪數據](../benchmarks/results/matrix/seven/paired.csv)

[精度研究](https://arxiv.org/abs/1507.00687)提示應檢查尺度差異。我把內軸兩側分別乘上相反方向的二次方因子，保持數學乘積不變。128 方陣中，普通 Strassen 最大絕對誤差為 50.2965。採用 `scaled_strassen` 後降到 7.64 × 10⁻⁶。縮放增加工作量，無法保證所有矩陣的結果都和有序版相同。[縮放程式](../compiler/fxx/src/runtime/balance.inc)

### OpenAI Math 的角色

[第 107.03 篇的整數係數構造](https://github.com/openai/math/blob/d8a83e95f2784780115951f4e26343f0de305676/preprints/Staggered-extraction-for-exact-matrix-multiplication-over-every-field-September-24-2026/build/sections/foundations.tex#L152-L220)已用 [F++ 範例](../examples/tensor_certificate.fplus)另做有限核對。q = 5 時列舉 343 個單項式位置，驗證負次數抵消和 18 個非零常數項，並計算冪次上界。2 × 2 方陣另以 16 個基底輸入對核對兩種七次乘法。預印本[明列沒有實際交叉尺寸估計](https://github.com/openai/math/blob/d8a83e95f2784780115951f4e26343f0de305676/preprints/Staggered-extraction-for-exact-matrix-multiplication-over-every-field-September-24-2026/build/sections/introduction.tex#L65-L69)。本機測的是具體核心與一層分解，不把漸近指數算成 M5 實測加速倍數。

## 執行期張量、互動狀態及開發工具

同一個程式反覆做 `relu(a @ b + 0.125)`，每種尺寸分別跑十次。每份結果轉回數字後逐項核對，並核對每輪加總。下表是每次迭代的中位數，單位為微秒，包含控制流程、配置及必要複製。時間不含啟動和 CSV。

| 邊長 | 靜態 GNU | 動態 GNU | 靜態 LLVM | 動態 LLVM | 靜態 SME |
|---:|---:|---:|---:|---:|---:|
| 32 | 1.26 | 1.64 | 1.17 | 1.60 | 0.68 |
| 64 | 9.34 | 10.24 | 8.84 | 9.11 | 1.56 |
| 128 | 81.01 | 75.05 | 68.23 | 65.63 | 9.25 |
| 256 | 754.82 | 613.01 | 555.14 | 536.29 | 38.96 |

[最佳化前](../benchmarks/results/language/shapes-1/summary.csv) · [本版時間和 RSS](../benchmarks/results/language/shapes/summary.csv) · [完整輸出雜湊](../benchmarks/results/language/shapes/raw.csv)

- 互動模式會存下成功的變更。外部檔案改動後，查詢既有變數仍看到舊值，重新讀檔可取得新值。`:undo` 可回復變數，不能撤銷外部寫入。十個獨立工作階段共 [140 個檢查點](../compiler/fxx/results/v14/session.csv)通過。這是舊版本，每次仍需重新解析和編譯，簡單運算式中位數為 373 毫秒。新增語意圖執行後 [190 個檢查點](../compiler/fxx/results/v14/interactive.csv)通過，同一算式中位數降到 14 毫秒，讀取複合結構仍約 450 毫秒。
- [純 F++ 寫的運算式前端](../examples/expression.fplus)能分詞、處理運算順序、查詢變數型別並產生後序表示式。這是一個純量子集的實作示範，主編譯器仍用 Fortran。
- LLVM 預設在最佳化前後驗證中間碼。需要逐步檢查時設定 `FPP_VERIFY_EACH=1`。六組代表核心的兩種設定產生[相同機器指令](../compiler/fxx/results/v14/llvm-pipeline.log)。大型合成案例曾在每一步完整驗證時極慢。使用新流程時，單次獨立重測的最佳化階段為 3.84 秒，尚未作為十次統計。

## 有條件的矩陣加速與科學運算

[Walsh 結構化乘法](../benchmarks/xor/README.md)要求左矩陣的每一列都能由第一列依 XOR 索引重排。採 FP64，連同結構及有效位數檢查，2048 階相對 Accelerate 的中位吞吐是 2.25 倍，最低 1.91 倍。4096 階是 4.40 倍，最低 3.86 倍。精確資料逐位相同。任意小數若強制走快速路徑會有捨入差異。32 階連檢查只有 0.18 倍，4096 × 1 只有 0.40 倍。[最終 10 組結果](../benchmarks/results/xor/panel16/summary.csv)與[先前的版本](../benchmarks/results/xor/guarded/summary.csv)分別保存。

[科學案例](../examples/science/README.md)的四個入口在偵錯、GNU 與 LLVM 下各跑十次。兩種 FFT、稀疏乘向量、共軛梯度、一般線性系統與弦振動的 [FP64 檢查](../benchmarks/results/science/quiet/summary.csv)均在容差內，兩條 F++ 後端對這批資料逐位一致。測得最大絕對差 3.20 × 10⁻¹³。可重用根表的 1024 點 FFT 中位時間 4.55 微秒，SciPy 為 4.12 微秒。SciPy 比較含 Python 呼叫開銷。此表為舊版實驗，B03 最新判定採用上方的原生對照。

## 正確性

- [獨立差分紀錄](../compiler/fxx/results/v14/differential.log)涵蓋每個後端 245 份有效 JSON 解析與寫回、86 份無效輸入、1,303 個 JSON Pointer、248 個靜態與 248 個執行期張量斷言和 1,152 個整數與常數斷言。使用固定種子和獨立 Python 對照。初版對照將位移零位的 i8 負數當作無號值，已修正取位寬後的符號解讀並重新執行。
- [整數錯誤紀錄](../compiler/fxx/results/v14/overflow.log)涵蓋 12 組錯誤，兩條後端均在對應來源行報錯。另拒絕七種不合法的 UTF-8 並核對重複寫入不會變更原檔。
- 在編譯器偵錯模式測過動態擴容。10 萬行生成程式只驗證容量。早期 JSON 工具只有 275 行。大型工程的正式對照另見[Libxc 轉譯試驗](../benchmarks/scale/README.md)。
- 1.3 原版初跑的 Core ML 快取與自適應測試缺 NumPy，指定已安裝的 `CORE_PY` 環境後[全 11 組通過](../compiler/fxx/results/v14/baseline.log)。1.4 增加語言測試。Metal 回歸執行成功，沒有從 Core ML 裝置偏好推論實際 ANE 占用。

## 預設數值路徑的九組核心實測

時間單位是微秒，越小越快。最後一欄是相對於受測最快 C++ 的吞吐量，順序為 GNU／LLVM。相對值取各程序配對結果的中位數，因此可能略異於直接相除表內的中位數。

| 核心 | C++ | F++ GNU | F++ LLVM | Accelerate | F++ 相對吞吐 |
|---|---:|---:|---:|---:|---:|
| 融合逐元素 FP32 | 5.958 | 5.931 | 5.955 | — | 100.2%／100.0% |
| 有序內積 FP32 | 30.784 | 32.568 | 30.801 | — | 94.6%／100.0% |
| 逐元素 FP64 | 5.867 | 5.914 | 5.942 | — | 99.5%／99.1% |
| 128 方陣 FP32 | 62.476 | 64.940 | 62.774 | 3.310 | 96.1%／99.2% |
| 96 方陣 FP64 | 51.159 | 51.250 | 52.795 | 3.830 | 99.8%／96.9% |
| 31 × 47 × 35 FP32 | 1.771 | 1.729 | 1.775 | 0.325 | 102.6%／99.9% |
| 批次矩陣乘法 | 29.473 | 28.089 | 29.438 | 2.786 | 104.9%／100.1% |
| 廣播偏置與 ReLU | 4.317 | 4.333 | 4.107 | — | 99.8%／105.4% |
| 轉置後相加 | 0.962 | 0.919 | 0.883 | — | 104.7%／108.9% |

每組由相同的 [Fortran 呼叫端](../benchmarks/language/compare.f90)啟動，對照為 Clang++ 和 G++ 的 C++17 程式。每個程序先量第一次呼叫，再跑七輪取中位數。每個程序先把九項配對比值取幾何平均，再對十個程序取中位數。將十個結果排序，第 2 至第 9 項作為中位數的描述區間。GNU 為 100.0%～100.5%，LLVM 為 100.7%～101.9%。同機調校、同場選取對照及機器狀態會影響結果。

計時資料選用可精確表示的小數，另用非二進位分母的輸入檢查誤差。每條 F++ 後端在後一組共對照 2,176,440 個輸出值，與有序參考的位元差異為零。Accelerate 在計時資料也逐位相同，額外輸入有捨入差異，最大絕對差見[逐方法統計](../benchmarks/results/language/m5opt4/measurements.csv)。本表沿用前一次 C++ 比較。新增的 [Rust 對照](../benchmarks/results/language/rust-m5/rust.csv)與 [三者合併](../benchmarks/results/language/rust-m5/strongest.csv)另列。後者最弱單項分別是 GNU 的有序內積 93.8% 與 LLVM 的 FP64 矩陣 96.6%。本組沒有測 MLX 或完整模型。

### 保留失敗的最佳化版本

| 階段 | GNU／LLVM 的幾何平均 | 觀察 |
|---|---:|---|
| [初版](../benchmarks/results/language/m5pilot2/comparison.csv) | 69.2%／72.1% | 廣播逐元素取餘數，轉置產生額外陣列 |
| [第一輪](../benchmarks/results/language/m5opt1/comparison.csv) | 100.3%／55.9% | LLVM 在 35 欄的短列累加裡反覆配置 140 位元組，速度下降 |
| [第二輪](../benchmarks/results/language/m5opt2/comparison.csv) | 100.4%／98.3% | 明寫獨立欄更新，移除該配置 |
| [第三輪](../benchmarks/results/language/m5opt3/comparison.csv) | 100.2%／98.1% | 直接產生 LLVM 廣播迴圈，展開過度使暫存器寫回記憶體 |
| [第四輪](../benchmarks/results/language/m5opt4/comparison.csv) | 100.2%／100.9% | 限制完整展開至八個向量，保留尾端處理 |

## 建置與啟動

下表為十次獨立試驗的中位數。每次使用新的建置目錄，首次 `check` 需建置前端，耗時 3,310.39 毫秒。重用前端需 58.40 毫秒。沒有清除作業系統的磁碟快取。

| 模式 | 未命中 ms | 命中 ms | 首啟 ms | 再次啟動 ms | 產物 KiB |
|---|---:|---:|---:|---:|---:|
| GNU | 1,987.35 | 39.07 | 239.00 | 10.18 | 134.7 |
| LLVM | 1,592.01 | 111.33 | 238.53 | 9.87 | 130.4 |
| GNU 偵錯 | 741.27 | 39.50 | 242.29 | 10.10 | 353.3 |

[逐次紀錄](../benchmarks/results/language/builds/builds.csv)包含雜湊、產物大小及系統工具回報的 RSS。[統計區間](../benchmarks/results/language/builds/summary.csv)涵蓋程式啟動、檔案讀取和輸出。命中後仍重新分析來源並執行程式，只有主機編譯和連結被重用。套件也測過修改匯入模組、損壞快取和切換偵錯模式。

## 原始 48 項檢核

局部達標 45 項、部分完成 3 項。局部達標只指明列的量測子集。部分完成表示有可核對的功能，仍有缺口。未達標表示已有反例或尚未符合既定門檻。未驗收表示缺乏足夠證據。完整原門檻保存在 [acceptance.tsv](acceptance.tsv)。

### 語言與編譯器

| 編號與項目 | 判定 | 已有證據和限制 |
|---|---|---|
| [L01 固定形狀與維度](../compiler/fxx/results/quality/strides.log) | 局部達標 | 執行期尺寸、任意受資源預算限制的秩、負步長與靜態特化均有實作。五種模式共驗 1,912,360 個切片與廣播值，另核對 73,440 個軸向歸約值及 1,800 組形狀。 |
| [L02 控制流程](../compiler/fxx/results/v14/range64.log) | 局部達標 | 迭代、雙向步長、提前回傳及遞迴已實測。明寫 for i: i64 可走過完整的有號 64 位元範圍。六種編譯配置各驗 152 個案例。一般 range 維持 FP64。 |
| [L03 文字與資料](../compiler/fxx/results/quality/fields.log) | 局部達標 | Unicode、位元組、字典、串列、集合、JSON 讀取及序列化。新增欄位切割、合併、詞頻、按索引走訪、鍵預設值及 JSON 子節點。五種模式各驗 100 組 Unicode 資料。 |
| [L04 型別與抽象](../compiler/fxx/tests/v14/generic_check.py) | 局部達標 | 具名泛型、結構介面、列舉、泛型串列和張量、遞迴已測。介面目前只要求欄位名稱和型別，沒有動態方法表。 |
| [L05 函式與模組](../compiler/fxx/results/v14/unused.log) | 局部達標 | 一級函式、閉包、命名空間和分離編譯已驗。check 逐一檢查舊式未呼叫函式，對未標型別參數試代表型別，實際呼叫時重新檢查。另驗零次迴圈及回傳後的錯誤。 |
| [L06 錯誤語意](../compiler/fxx/tests/v14/results.fplus) | 局部達標 | Result[T]、try、defer 及錯誤堆疊已測。清理限有型別函式外層及正常或可恢復的回傳，致命錯誤會停止。 |
| [L07 數值語意](../compiler/fxx/results/quality/lanes.log) | 局部達標 | 定寬有號及無號整數、溢位、位元與轉型檢查。GNU 和 Flang 各驗 2,048 個浮點常數。五種模式 3,500 個歸約結果逐位符合指定順序，切換順序會改變部分結果。 |
| [L08 規模上限](../compiler/fxx/tests/v14/budgets.py) | 局部達標 | 資源限制可設。已驗 512 軸、144 個參數、298 個欄位、36 個核心輸入與具名超額診斷。仍受工具鏈及記憶體所限。 |
| [L09 編譯策略](../docs/cache.zh-TW.md) | 局部達標 | 平行建置、可調特化、LTO、增量及完整專案快取。新增純 Fortran 批次模組核對。十種單檔更動均只重編 1／114 個單元。 |
| [L10 互動環境](../compiler/fxx/results/v14/interactive7-quiet.csv) | 局部達標 | REPL 支援直接與原生路徑互換、歷史、查型別、計時和復原。兩套比對共 109 行輸出一致。另跑 190 個檢查點，張量讀寫約 9～11 毫秒，首次 JSON 匯入仍約一秒。 |

### 系統與平台

| 編號與項目 | 判定 | 已有證據和限制 |
|---|---|---|
| [S01 記憶體](../compiler/fxx/tests/system/memory_cases.fplus) | 局部達標 | 具直接與池式配置、世代代號、可失效借用、對齊、行列佈局和額度。適用於受管理的資料區，沒有替代所有語言配置。 |
| [S02 記憶體安全](../docs/runtime.md) | 局部達標 | 受管代號以世代、長度、邊界和清零檢查。作用域借用在成功與傳回錯誤時都清理。ASan、UBSan 及 TSan 測過指定操作。--deny-unsafe 拒絕直接與相依的原生宣告，未涵蓋任意外部程式。 |
| [S03 並行模型](../compiler/fxx/tests/system/thread_cases.fplus) | 局部達標 | 五種模式 2,560 次程序壓測，含工作執行緒、原子、互斥、有限容量的通道、逾時、取消與合併。未聲稱任意使用者程式都不會死鎖。 |
| [S04 非同步 I/O](../examples/server/fanout.py) | 局部達標 | 非阻塞事件迴圈、連線上限及背壓、逾時、取消和關閉已驗。512 條連線同時進行，HTTP 與 TLS 各十次。資料庫查詢和名稱解析仍為同步。 |
| [S05 通用 I/O](../docs/runtime.md) | 局部達標 | POSIX 檔案串流、目錄、權限、子程序、雙向 IPC、socket 和 TLS 已在 M5 與模擬 Linux 執行。沒有驗證 Windows 原生系統模組。 |
| [S06 跨語言整合](../examples/interop/README.md) | 局部達標 | C 與 C++ 雙向互通、結構、同步回呼、指標、文字、例外轉換以及靜態和動態庫已測。新增由 F++ 管理的同形張量輸出與錯誤狀態檢查。原生程式仍須遵守 unsafe 契約。 |
| [S07 平台支援](../docs/cloud.zh-TW.md) | 局部達標 | GitHub 託管主機六組通過。Windows、Linux、macOS 各自以 x86-64 與 ARM64 建置和執行。Windows 另查十個程式、PE 架構、UTF-8、i64 和純量自舉。驗證範圍限 CPU 工具與列出的案例。 |
| [S08 部署形式](../docs/platforms.zh-TW.md) | 局部達標 | 命令列、常駐 HTTP 服務、靜態庫、動態庫、WebAssembly、iOS 模擬器和 Cortex-M4 模擬板有執行紀錄。後三者為固定運算核心。 |
| [S09 執行期成本](../compiler/fxx/results/system/allocation/summary.csv) | 局部達標 | 有啟動、整體 RSS、緩衝區配置與重用次數、限額、P99 和 P99.9。數字區分受管資料區與整體程序，尚無全域每次 malloc 的總表。 |
| [S10 可維護性](../docs/compatibility.md) | 局部達標 | 版本化語意、C ABI v1、診斷代碼和遷移工具。修正自訂共用目錄誤用 1.3 前端，驗證升級和備份還原，十個同時請求只建置一次。 |

### AI 與計算

| 編號與項目 | 判定 | 已有證據和限制 |
|---|---|---|
| [A01 張量與精度](../docs/ai.zh-TW.md) | 局部達標 | 新增任意秩 FP16、BF16 封包與按列分組的 INT4、INT8 量化投影。窮舉兩種 16 位元格式的解碼，五種建置結果一致。一般算術仍為 FP32／FP64。 |
| [A02 訓練與推論](../compiler/fxx/results/ai/autodiff.log) | 局部達標 | FP32 反向計算圖、共享支路、交叉熵、SGD、AdamW、檢查點與模型重放。六個配置驗證梯度與續訓。只涵蓋列出的矩陣算子，單程序一張圖。 |
| [A03 GPU 覆蓋率](../examples/heterogeneous/kernels.f90) | 局部達標 | Qwen3 自訂 Metal 核心已涵蓋量化矩陣、歸約、注意力與融合。視覺版再驗 3×3 卷積、偏置和 ReLU 每程序 100,352 個值。僅驗列出的操作。 |
| [A04 異質排程](../examples/heterogeneous/README.md) | 局部達標 | F++ 用驗證集選最多 17 個候選，考量常駐輸入、完成依賴、暫存與搬移量、CPU 能量估計及溫度。只涵蓋分支和合併圖，沒有任意模型自動切圖。 |
| [A05 裝置擴展](../docs/cloud.zh-TW.md) | 局部達標 | M5 有 672 批在 GPU、ANE 硬體交集內取樣到 CPU 工作。Tesla T4 實卡十輪合成測試比對 7,780,000 個 FP32 值，逐位元差異 0 個。CUDA 事件和 CUPTI 分別記錄 33 次核心啟動。 |
| [A06 真實效能](../examples/qwen/README.md) | 局部達標 | Qwen3 三種規模與 MNIST 各以相同輸入對照 MLX 與 PyTorch，含速率、輸出及高峰記憶體。BF16 相容模式共用 MLX，獨立原生混合精度仍有分歧。 |

### 開發工具

| 編號與項目 | 判定 | 已有證據和限制 |
|---|---|---|
| [E01 套件與建置](../docs/reproducible.zh-TW.md) | 局部達標 | 鎖定套件、離線還原和來源核對。十個應用各從 20 個獨立目錄重建，100 對執行檔均相同。指定 M5、同版工具鏈與相同外部程式庫。 |
| [E02 開發工具](../docs/editor.zh-TW.md) | 局部達標 | 語言伺服器 10 次連線及 250 次請求，涵蓋補全、跳轉、重命名和多檔診斷。新增符號連結路徑與相依檔的回歸。斷點、堆疊、逐行時間及記憶體分析已測。 |
| [E03 測試與品質](../ci/README.md) | 局部達標 | 10,000 份語法輸入、1,600 次跨模式執行、差分與本機 CI。編譯器可執行行 92.48%，函式 89.64%，分支 53.24%。新版門檻提高為 90%、85%、50%。 |
| [E04 供應鏈與生態](../docs/cloud.zh-TW.md) | 部分完成 | GitHub 以固定工作流程身分簽署 10 個發布檔的驗證聲明和來源 SPDX 清單。保留預覽簽章、修補政策與第三方移植。尚無獨立安全審查、實際外部採用或長期維護的證據。 |

### 量化門檻

| 編號與項目 | 判定 | 已有證據和限制 |
|---|---|---|
| [B01 語言正確性](../compiler/fxx/results/v14/acceptance.log) | 局部達標 | M5 通過 38 組整合回歸，另有 GNU 和 LLVM 正反例差分。跨工具鏈 9 份轉譯一致，兩邊各驗 2,048 個浮點常數。模擬平台的受測範圍另列。 |
| [B02 原生運算](../benchmarks/results/language/series12/strongest.csv) | 局部達標 | 九項運算逐項對照實測最快的 C++ 或 Rust。最新複測 GNU／LLVM 綜合 1.010／1.019 倍，最慢單項中位數 0.943／0.970 倍。僅限指定核心。 |
| [B03 科學運算](../benchmarks/results/scientific/series12/verification.json) | 局部達標 | 含手寫三對角參考的五類中位數，GNU 1.045 倍、LLVM 1.019 倍。兩個後端各十輪均同時通過兩項條件。矩陣及 FFT 使用 Accelerate，保留求解器差距。 |
| [B04 AI 推論](../benchmarks/results/ai/qwen12/summary.csv) | 局部達標 | BF16 共用 MLX，180／180 逐 token 一致。提示 1.1007 倍，95% 區間 1.0995～1.1029，解碼 1.0026 倍。各組尖峰 footprint 比最高 1.021，最差單輪 RSS 比 0.950。獨立混合精度只對上 80／180。 |
| [B05 AI 訓練](../benchmarks/results/ai/vision12/summary.csv) | 局部達標 | MNIST 以各組最快 PyTorch 訓練步速為對照。GNU 1.451 倍、LLVM 1.312 倍。兩者各十組均通過品質條件。同權重重播 20 萬筆一致，各自訓練對融合 SGD 仍有 228／10 萬筆分類差異。 |
| [B06 系統服務](../benchmarks/service/README.md) | 局部達標 | 兩批合計 4,915,200 個本機計時請求，零內容錯誤。GNU 與 LTO 六組配對中位數同時達標。LLVM 每批有三項未過，單輪 P99 仍會波動。 |
| [B07 編譯與規模](../benchmarks/scale/README.md) | 局部達標 | 203,584 行工程原先 F++／C++ 全量 121.188／12.774 秒，產物 22.91／7.07 MiB。新版 F++ 批次核對，未修改 6.264 → 5.996 秒，單檔修改 9.618 → 9.331 秒。仍慢於先前 C++ 對照。 |
| [B08 開發效率](../benchmarks/development/README.md) | 局部達標 | 同一 AI 兩輪 24 題、72 份程式，1,440 組輸入通過。F++ 與每題較快對照的完工時間比中位數為 1.0954，第一輪 1.1646 未過。合併 13／24 題在門檻內，95% 重抽樣區間上緣 1.1695。 |
| [B09 安全與穩定](../ci/README.md) | 局部達標 | M5 與五種轉譯或模擬環境跑過列出的測試。3,600 秒舊測及兩個 600 秒高頻長測合計 33,920,128 件。前版五種模式再跑 2,560 個程序，另驗語法、ASan、UBSan 與 TSan。Windows 原生建置另見 S07，尚未在 Windows 重跑上述長測。 |
| [B10 能效與移植](../examples/heterogeneous/power.md) | 局部達標 | 寬模型減少 CPU 分工後達 1.173 倍。十個獨立程序等速整機能量比中位數 0.981，最高 1.052。逾時 112 批，GPU 52 批。較早兩輪仍有超過 1.10 倍的紀錄，僅為控制器估算。 |

### 代表性工程

| 編號與項目 | 判定 | 已有證據和限制 |
|---|---|---|
| [V01 JSON／編譯器前端](../compiler/fxx/tests/v14/json_cases.fplus) | 局部達標 | 純 F++ JSON 解析器、具名純量的運算式解析器和型別檢查器均已執行。後者只檢查語言子集。 |
| [V02 HTTP／資料庫服務](../examples/server/README.md) | 局部達標 | 已由 F++ 實作 HTTP 請求解析與路由。測 SQLite、PostgreSQL、TLS、逾時、背壓與結束流程。僅限本機 GET 子集。 |
| [V03 系統工具](../examples/workers/README.md) | 局部達標 | 工作池以 1～32 條執行緒統計 86 個檔案，50 份輸出逐位元組一致。另有程序、IPC 及兩種模擬 Linux 測試。 |
| [V04 應用與部署](../examples/waves/README.md) | 局部達標 | 已交付單檔 WebAssembly 弦振動應用，附跨平台打包與升級方法。瀏覽器實測控制、375 像素版面及 257 筆 CSV。 |
| [V05 科學計算](../benchmarks/verification12.md) | 局部達標 | 新版重播先前 340 份結果。新種子有 1,645,260 對 FP64 輸出在 GNU 與 LLVM 間逐位元一致。對參考最大絕對誤差 1.421e-12。 |
| [V06 AI 引擎](../benchmarks/results/ai/heterogeneous/wide/trace/index.html) | 局部達標 | 完整 Qwen3 推論、MNIST 訓練、檢查點與 M5 追蹤。寬模型每一輪都有 CPU 執行矩陣計算時 GPU 和 ANE 同時活動的點，10 輪循序對照為 0。小模型未取樣到三路同時活動。 |
| [V07 大型工程](../benchmarks/results/scale/paired12/trials.csv) | 局部達標 | 113 份來源、114 個編譯單元，涵蓋除錯及鎖定相依。十種修改各有 5,254 個值跟著變。新測試的 40 次建置與相應 C++ 對照共核對 1,137,760 個 FP64 值，差異為零。 |
| [V08 自舉挑戰](../compiler/fxx/tools/bootstrap/README.md) | 局部達標 | 獨立純量編譯器的詞法、語法、型別、匯入與產碼由 844 行 F++ 實作，實際建置統計程式和遷移工具。十輪三代均重現 61,396 bytes 的原始碼。機器碼仍需 Fortran，日常版完整張量與裝置編譯器沒有自舉。 |

## 同時檢查兩端

[12 組互動圖](../benchmarks/results/tradeoffs/explorer.html) · [完整規則與結果](../benchmarks/tradeoffs/README.md) · [376 個選項的前緣計算](../benchmarks/results/tradeoffs/analysis/frontiers.csv)。51 組同條件比較中共有 149 個未被其他選項全面超越的點。圖示保留全部點，不把「位於前緣」當作原驗收門檻通過。

| 取捨 | 本輪判讀 |
|---|---|
| 靜態與動態 | 同一模型在四種尺寸比較靜態特化及執行期尺寸，保留兩者的時間與峰值 RSS。 |
| 抽象與底層控制 | 泛型相對直接索引的迴圈時間，GNU 0.983 倍，LLVM 1.033 倍。串列連同初始化為 1.041 和 1.518 倍。 |
| 安全與速度 | 安全八路表達式與手寫原生 Fortran 以同一加總順序驗算。原生介面的呼叫成本與輸入契約另列。 |
| 建置與執行 | 同一輸入比較偵錯、最佳化、首次建置與快取命中。 |
| 特化與體積 | 固定 64 個呼叫點。從一種到 64 種型別，最佳化建置時間增加約 41%，檔案增加 96 位元組。偵錯版增至 1.97 倍。 |
| 自動管理與延遲 | 配置與釋放的 P99、P99.9、最高值和峰值 RSS 已分別記錄，未含所有一般物件。 |
| 並行與正確性 | 已有通道取消、等待、結束、連線背壓、競態檢查及兩批服務速度測試。 |
| 可攜性與硬體 | 列出原生 M5、兩個 Linux 模擬系統、Rosetta、Wine、WebAssembly 與模擬板。模擬時間不作原生效能證據。 |
| 數值與速度 | 嚴格有序參考逐元素檢查。Accelerate 的速度和捨入差異各自呈現。 |
| 裝置與能耗 | 已分開量測重疊、吞吐、每張程序 CPU 能量和整機負載估計。前三者的改善不保證整機節能。 |
| 相容與演進 | 16 份原版程式，三種配置各十次，480 次標準輸出與 CSV 相同。另測過暫存前綴升級及遷移。舊版拒絕的 257 次迴圈改成正例，分數界線保留負例。 |
| 操作與可觀測性 | 圖統計、逐行計時、計時加記憶體的全程時間比分別為 0.996、1.152 和 1.118。保留兩個模型在 Instruments 的時間和取樣資料。 |

## 核對整套資料

在已確認來源的主目錄，執行 `python3 -B tools/report/verify.py` 可重算 48 列、覆蓋率分母、長測件數和取樣、三批語言和科學量測、推論、訓練、裝置與能源、服務、建置、開發任務和互動圖。它利用現有輸出，不會重新下載模型、重跑訓練或啟動虛擬機。[驗證程式](../tools/report/verify.py)與[操作說明](../ci/README.md)一併提供。

另外按[簽章說明](../tools/release/README.md)比對來源、補丁、自舉工具、兩份 Libxc 檔案、NVIDIA 測試包和服務原始時間。五批服務資料涵蓋 12,288,000 筆請求，可重新計算每個程序的 P50、P99、P99.9 及最慢時間。正式 B06 只用最後兩批。一次性簽章涵蓋原始預覽，另有 [GitHub 身分的發行檔驗證](cloud.zh-TW.md)。

## 重現與版本辨識

先在解壓後的來源資料夾執行 `python3 -B tools/report/verify.py`，離線重算已發行的資料表與證據。若要重跑應用和效能測試，以下命令會重新編譯或執行測量。兩份 F++ 純量原始碼、外部套件庫與主專案的比對，另見[發行驗證](../tools/release/README.md)。

```sh
shasum -a 256 -c MANIFEST.sha256
./test.sh
CORE_PY=/path/to/coreml-environment/bin/python ./test.sh --m5
compiler/fxx/tests/v14/repeat.sh
python3 compiler/fxx/tests/quality/manuals.py
python3 compiler/fxx/tests/v14/axis.py --m5 --numpy
python3 compiler/fxx/tests/v14/lanes.py --m5
python3 compiler/fxx/tests/v14/strides.py --m5
python3 compiler/fxx/tests/v14/range64.py --m5 --seed
python3 compiler/fxx/tests/bootstrap/standalone.py --trials 100
./fpp self verify
python3 benchmarks/development/combine.py /tmp/fpp-24-new.csv
python3 benchmarks/tradeoffs/summary.py benchmarks/results/tradeoffs/official /tmp/fpp-measures-new
python3 examples/heterogeneous/cpu_samples.py benchmarks/results/ai/heterogeneous/wide/trace
python3 compiler/fxx/tests/v14/differential.py --m5
python3 compiler/fxx/tests/v14/modules.py --runs 10
python3 compiler/fxx/tests/v14/native_tensor.py --m5
python3 compiler/fxx/tests/v14/scientific.py --m5
python3 benchmarks/scientific/checked.py
compiler/fxx/tests/ai/check.sh --m5
compiler/fxx/tests/ptx/check.sh
python3 compiler/fxx/tests/v14/unreferenced.py
./fpp bootstrap
python3 compiler/fxx/tests/bootstrap/check.py --runs 10
python3 compiler/fxx/tests/packages/resolve.py --build
python3 compiler/fxx/tests/lsp/protocol.py 10
python3 compiler/fxx/tests/lsp/debug.py
compiler/fxx/tests/system/check.sh --m5
compiler/fxx/tests/system/sanitize.sh
python3 examples/server/fanout.py /tmp/clients-new.csv --clients 512
python3 benchmarks/service/run.py /tmp/service-new --include-all
FPP_RUST=1 ./benchmarks/language/run.sh /tmp/fpp-rust-new
node examples/waves/physics.mjs
./benchmarks/language/run.sh /tmp/fpp-kernels-new
python3 benchmarks/language/builds.py /tmp/fpp-builds-new
python3 benchmarks/language/shapes.py /tmp/fpp-shapes-new
python3 compiler/fxx/tests/v14/session.py 10
./fpp test examples/science
python3 examples/science/compare.py /tmp/fpp-science-new --fpp ./fpp --runs 10 --repeat 6
./benchmarks/xor/run.sh /tmp/fpp-xor-new
./benchmarks/matrix/run.sh /tmp/fpp-matrix-new
./fpp run benchmarks/matrix/summarize.fplus --std=m1 --cpu --deny-unsafe -- /tmp/fpp-matrix-new
FPP_COMPARE_SME7=1 ./benchmarks/matrix/run.sh /tmp/fpp-seven-new
./fpp run benchmarks/matrix/summarize.fplus --std=m1 --cpu --deny-unsafe -- /tmp/fpp-seven-new
```

M5 完整測試需 Xcode Metal、GNU Fortran、Flang、LLVM 與可匯入 NumPy、coremltools 的 Python。C++ 比較另需 Clang++ 和 G++。MLX 對照、資料準備、PyTorch 訓練、統計報表與 Core ML 封裝另用 Python。新增系統測試需要 POSIX、C11、pkg-config、OpenSSL、SQLite 及 libpq 的開發環境。明列的 M5 成績沒有套用到其他 OS 或處理器。檔案清單是內容雜湊，沒有第三方簽章。
