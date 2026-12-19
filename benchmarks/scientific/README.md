# M5 上的 FP64 科學運算

## 預覽版 12 複測

[前後數值核對](../results/scientific/replay12/verification.json) · [新種子](../results/scientific/series12/inputs.csv) · [完整表格](../results/scientific/series12/summary.csv) · [對照條件](../verification12.md)

先重播上一版第二批十組資料，產出陣列的內容雜湊均相同。再對固定的 981201～981210 種子測速。採用會利用三對角結構的強對照。GNU 和 LLVM 的每組數值逐位元相同，對參考最大絕對差為 1.4211e-12。下表數值為吞吐比的中位數。

| 分類 | GNU | LLVM |
|---|---:|---:|
| 矩陣 | 0.9143 | 0.9141 |
| FFT | 1.2072 | 1.1774 |
| 稀疏 | 1.0364 | 1.0894 |
| 求解器 | 0.8232 | 0.7952 |
| 振動 | 1.3224 | 1.1737 |
| 綜合 | 1.0446 | 1.0192 |

在十輪的[個別結果](../results/scientific/series12/groups.csv)中，GNU 和 LLVM 分別有 10 與 10 輪同時通過綜合和兩類強項門檻。矩陣和 FFT 會呼叫 Apple Accelerate。

## 歷史試驗

<!-- /preview12 -->

**兩輪各十組的最新測試，GNU 與 LLVM 均通過 B03。** 逐組同時符合兩個條件的次數為 GNU 20/20，LLVM 19/20。比值採通過精度檢查的最快參考時間除以 F++ 時間。門檻為五類等權幾何平均至少 0.90，且至少兩類的速度優勢達到 10%。分數比較同一台 Apple M5，32 GiB，macOS 27.2.1。

[驗收設定](plan.md) · [第二次驗證規則](verification11.md) · [最新程式](driver.fplus) · [舊版完整頻譜](driver_full.fplus) · [第一批結果](../results/scientific/series1/verification.json) · [第二批結果](../results/scientific/series2/verification.json)

| 吞吐倍數，十組中位數 | GNU 第 1 批 | GNU 第 2 批 | LLVM 第 1 批 | LLVM 第 2 批 |
|---|---:|---:|---:|---:|
| 矩陣 | 0.921 | 0.915 | 0.918 | 0.912 |
| FFT | 1.210 | 1.205 | 1.184 | 1.177 |
| 稀疏 | 0.994 | 0.994 | 1.063 | 1.061 |
| 求解器 | 0.815 | 0.818 | 0.789 | 0.796 |
| 振動模擬 | 1.337 | 1.319 | 1.194 | 1.176 |
| **五類幾何平均** | **1.041** | **1.036** | **1.019** | **1.015** |
| 綜合排序第 2 至第 9 筆 | 1.037–1.051 | 1.025–1.048 | 0.987–1.020 | 0.996–1.036 |
| 最慢一輪綜合 | 1.029 | 1.022 | 0.924 | 0.865 |

[第一批逐組清單](../results/scientific/series1/groups.csv)與[第二批逐組清單](../results/scientific/series2/groups.csv)均保留所有輸入、首次時間、熱執行和較慢變體。第二批第 6 輪的 LLVM 振動時間為 145.875 µs，該輪振動為 0.539 倍、綜合為 0.865 倍。第一批 LLVM 矩陣另有一輪只有 0.619 倍。這些觀測均未排除。沒有足夠證據判定是哪一項系統因素造成。

### 改了哪些運算

- 先用[修改前的程式](../results/scientific/preview11/verification.json)重測。GNU 綜合 0.988 倍，LLVM 0.942 倍，LLVM 的振動只有 1.008 倍。將時間積分獨立量測，31 個內點在兩個編譯器都約 43 µs。改變暫存和迴圈安排有時更慢，保留[七種積分試驗](../results/scientific/diagnostics11/sweep1.csv)。原本的時間積分核心繼續使用。
- 編譯器保留切片的範圍檢查與負步長語意，對結果是一維或二維的切片改用直接位址計算。相同形狀的逐元素運算可省掉廣播描述元。[五種建置的 1,912,360 個數值](../../compiler/fxx/results/quality/strides.log)與獨立的列序索引計算相同。
- [頻率索引](../../compiler/fxx/src/numerics/peak.inc)沿用複數 vDSP FFT，直接把指定實數欄位放入可重用的緩衝區。最後掃過所有非負頻率，含直流和奈奎斯特頻率，傳回計算功率最大的第一個位置。仍會記錄弦的全部時間序列。[對照完整頻譜](../../compiler/fxx/results/quality/peak.log)涵蓋 30 個取樣長度，每個七欄。257 點的單位脈衝在 Bluestein 運算後各頻率會有捨入差，兩版都選到索引 60。全零訊號的平手規則另驗。
- 以[原矩陣重新計算殘差](../../compiler/fxx/src/numerics/residual.inc)，保留幅度縮放、累加順序、正主元和有限值檢查。短向量使用固定工作區，超過 512 個元素才另行配置。[170 組 LDLᵀ 與 340 個殘差檢查](../../compiler/fxx/results/quality/numeric11.log)另覆蓋有號零、次正規數、非有限值和錯誤尺寸。127 階重用分解仍是弱項。第 2 批 GNU 約 0.493 µs、LLVM 0.527 µs、LAPACK 0.257 µs。
- [切片試跑](../results/scientific/diagnostics11/wavepilot1.csv)、[頻譜試跑](../results/scientific/diagnostics11/wavepilot2.csv)、[原求解試跑](../results/scientific/diagnostics11/st1.csv)和[工作區試跑](../results/scientific/diagnostics11/st2.csv)皆用於開發，沒有放入正式統計。

### 一致性與工作量

使用修改前的十組輸入[縮短重複次數重播](../results/scientific/replay11/raw.csv)，核對 340 份陣列與 3,290,520 個 FP64 數值的雜湊，所有結果不變。再用兩批新的矩陣和向量，每批 10 個種子，振動模擬保留同一組物理初值。每批 580 筆計時全部通過個別精度檢查。兩批合計 3,290,520 對 GNU 與 LLVM 數值逐位元相同，對 SciPy 的最大絕對差依序為 1.024 × 10⁻¹² 以內、9.664 × 10⁻¹³ 以內。這個測量使用 Apple Accelerate 的矩陣與 FFT 例程。純 Fortran 核心、F++ 呼叫成本和原生函式庫的分工在下方保留。

## 先前預覽版的基準

以下逐項與分類表來自原始十輪，使用完整頻譜及個別建立的殘差張量。最新兩輪另見上表。


[驗收設定](plan.md) · [早期 F++ 程式](driver_full.fplus) · [獨立 Fortran 對照](reference.f90) · [原生函式庫對照](reference.cpp) · [原始 580 筆計時](../results/scientific/m5/raw.csv) · [數值檢核](../results/scientific/m5/verification.json)

初次驗證的 GNU 後端通過 B03，LLVM 當時還缺第二類超過 1.10 倍的工作。 這裡以較嚴格的對照為主，把事先知道三對角係數的手寫 Fortran 程式也列入競爭。每輪分別選通過精度檢查的最快參考。GNU 的綜合吞吐中位數為 0.985 倍，FFT 為 1.202 倍，弦振動為 1.166 倍。十輪都同時通過兩個條件。這個門檻要求綜合至少 0.90 倍，且至少兩類達 1.10 倍。LLVM 綜合為 0.936 倍，但只有 FFT 超過 1.10 倍，逐輪檢查有三輪同時達標。

### 早期逐項成績

每次執行的時間以微秒表示，越短越好。倍數為同一輪最快參考時間除以 F++ 時間，再取十輪中位數。直接用時間欄的中位數相除，可能和配對結果不同。

| 工作 | 最快對照 | 對照 µs | GNU µs | LLVM µs | GNU 倍數 | LLVM 倍數 |
|---|---|---:|---:|---:|---:|---:|
| 一般 256 階 FP64 矩陣乘法 | Accelerate DGEMM | 77.237 | 84.576 | 84.377 | 0.915 | 0.916 |
| 1024 點複數 FFT | vDSP | 1.656 | 1.804 | 1.873 | 0.918 | 0.883 |
| 1009 點複數 FFT | FFTW MEASURE | 12.348 | 7.840 | 7.938 | 1.573 | 1.556 |
| 4095 階稀疏乘向量 | 專用 Fortran | 0.506 | 0.511 | 0.488 | 1.002 | 1.033 |
| 127 階共軛梯度 | 專用 Fortran | 25.931 | 25.951 | 25.643 | 0.997 | 1.011 |
| 127 階重用 LDLᵀ 分解 | Accelerate LAPACK | 0.257 | 0.698 | 0.950 | 0.367 | 0.270 |
| 80 階一般線性系統 | Accelerate LAPACK | 23.486 | 21.732 | 23.174 | 1.080 | 1.017 |
| 31 個內點，2048 步振動 | Fortran 與 FFTW | 78.861 | 67.610 | 78.389 | 1.166 | 1.006 |

最弱項是重用分解的正定三對角方程組。對照組已經有可直接交給 LAPACK 的因子，F++ 仍做因子檢查、分配結果與重算殘差。兩方都包含真實殘差檢查，分解本身的時間[另計](../results/scientific/m5/setup.csv)。共軛梯度和直接分解分開比較。

### 早期五類等權

類內先取各工作的幾何平均，再給五個類別相同權重。表中為十個獨立程序的配對比值中位數，括號內為排序後的第 2、第 9 筆。[每輪結果](../results/scientific/m5/groups.csv)和[最慢與最快值](../results/scientific/m5/summary.csv)都有保留。

| 分類 | GNU 倍數 | LLVM 倍數 |
|---|---:|---:|
| 矩陣 | 0.915（0.910～0.922） | 0.916（0.905～0.920） |
| FFT | 1.202（1.198～1.232） | 1.172（1.156～1.200） |
| 稀疏 | 1.002（0.941～1.058） | 1.033（0.942～1.165） |
| 求解器 | 0.733（0.729～0.739） | 0.652（0.641～0.657） |
| 模擬 | 1.166（1.144～1.183） | 1.006（0.994～1.021） |
| 五類幾何平均 | 0.985（0.973～1.006） | 0.936（0.929～0.961） |

若把比較對象限制在可接收一般 CSR 的程式、Accelerate Sparse 和 SciPy，GNU 的稀疏項為 8.258 倍，五類綜合會成為 1.552 倍。這包含在準備時辨認三對角係數並壓縮儲存的好處。加入手寫專用版本後，稀疏項變為 1.002 倍。**8.258 倍不能外推到不規則稀疏矩陣。** 檢查和預先整理 4,095 階矩陣耗時中位數約 105 微秒，只乘一次時不一定划算。

### 早期冷啟動和正確性

- [每個方法的第一次呼叫、熱執行時間、上下界及最大誤差](../results/scientific/m5/methods.csv)與[程序整體時間](../results/scientific/m5/process.csv)分開。完整程序時間包含載入資料、建立計畫、跑過所有變體與輸出。不同程序跑的變體數量不同，不能用整體秒數作等工作量吞吐比較。
- 先用舊範例做工程調校。正式測試採用 930001 到 930010 十個新種子，獨立產生矩陣與向量。振動固定為相同的物理初值和時間網格。每輪包含 GNU、Flang／LLVM、原生與 SciPy 四個獨立程序，共 40 個。每兩輪各自交換順序。所有讀入的數值均可往返 FP64。[輸入雜湊](../results/scientific/m5/inputs.csv)及[平台與版本](../results/scientific/m5/environment.json)列出重現條件。
- 17 種 F++ 變體在兩個後端共檢查 3,290,520 個數值。GNU 和 LLVM 在這 1,645,260 對輸出全部逐位元相同。F++ 對 SciPy 的最大絕對差為 6.82 × 10⁻¹³。數值比較以輸出資料重新讀成 FP64 為準，並未要求文字排版相同。初次測試曾遇到 Flang 的文字自動換行，已改用欄位解析。
- [額外 350 組線性系統](../../compiler/fxx/results/scientific/numerical.log)包含 12,645 次換列和 19 項錯誤檢查。13,970 個解向量元素與維持單主元次序的獨立參考逐位元相同。最大相對後向誤差 6.89 × 10⁻¹⁶ 以內。相對後向誤差的分母是 `‖A‖∞‖x‖∞ + ‖b‖∞`。這無法代替病態矩陣的條件數估計。

## 哪些工作由誰執行

- `--science` 使用[純 Fortran 核心](../../compiler/fxx/src/numerics/science.f90)。共軛梯度保留曲率、有限值和原系統殘差檢查。一般線性求解採用四主元分塊消去，依原本順序更新各項。弦振動按半步速度合併迴圈，所有節點仍依序完成 2,048 步。軌跡包含時間、中央位移、解析參考與相對能量。
- `--accelerate` 透過[Fortran 介面](../../compiler/fxx/src/numerics/accelerate.f90)使用 Apple 的 BLAS、LAPACK 和 [vDSP FFT](https://developer.apple.com/documentation/accelerate/vdsp_fft_zipd)。少量 [C 程式](../../compiler/fxx/src/numerics/apple.c)處理 SDK 版本化符號和互斥鎖。矩陣乘法直接使用 DGEMM。FFT 在 1,024 點直接呼叫 vDSP，1,009 點由 F++ 準備 Bluestein 相位與頻譜，Fortran 以兩次 2,048 點 vDSP 變換完成卷積。弦振動的頻率檢查也使用 vDSP。這些數據反映 F++ 與原生程式庫整合後的實際成本。
- 稀疏矩陣先由 [F++ 檢查結構](../../compiler/fxx/stdlib/banded.fplus)。僅能處理有序、不重複的三對角列。一般格式仍可用 `linalg.multiply_csr`。已知係數的專用參考直接使用同樣的二階差分。密集求解採用分塊版本作主比較，另保留原版和透過 F++ 呼叫 DGESV 的結果。
- 原生參考使用系統 Accelerate、獨立 Fortran 迴圈及 [FFTW](https://fftw.org/fftw3_doc/Planner-Flags.html) 的 ESTIMATE、MEASURE 兩種計畫。FFTW 只用於對照。SciPy 使用單執行緒環境設定。[逐項配對](../results/scientific/m5/paired.csv)列出每個實際勝出的參考。沒有套用這些單機結果到其他 CPU 或一般 GPU。

## 保留無效或變慢的調校

[開發階段紀錄](../results/scientific/experiments/totals.csv)與正式樣本分開。舊資料曾與大型建置重疊，重複次數也有不同。不得把它們當作正式的受控比較。`pilot7` 的逐步振動核在三次 GNU 量測約 69 微秒。`pilot8` 將四個時間點的能量並行處理，輸出相同但提高到約 109 微秒。`pilot9` 把空間分成四路加總，耗時約 91 微秒，且末位數改變。兩種改法都未採用。失敗版本的原始碼在 [variants](variants)。`pilot10` 保留逐步振動核，另改用 vDSP 的資料格式轉換。最早一次因測試程式漏做明確整數轉型而無法建置，另一個調校版本漏宣告迴圈變數。修正後才進行後續試驗。

## 重現

從原始碼包根目錄開始。需要 macOS、Xcode SDK、GNU Fortran、Flang、LLVM、NumPy、SciPy，以及提供 `include/fftw3.h` 和 `lib/libfftw3.a` 的 FFTW 3.3.11。工具包沒有附上 FFTW 二進位檔。本次使用 Homebrew 的 Apple Silicon 封包，靜態函式庫的雜湊在平台資料內。

```sh
out=$(mktemp -d)
python3 benchmarks/scientific/checked.py
python3 compiler/fxx/tests/v14/scientific.py --m5
python3 compiler/fxx/tests/v14/native_tensor.py --m5
python3 benchmarks/scientific/run.py "$out/bin" "$out/data" --fftw "$(brew --prefix fftw)" --runs 10 --repeat 96 --start 970001
python3 benchmarks/scientific/summary.py "$out/data"
python3 benchmarks/scientific/run.py "$out/bin2" "$out/data2" --fftw "$(brew --prefix fftw)" --runs 10 --repeat 96 --start 970101
python3 benchmarks/scientific/summary.py "$out/data2"
python3 -B tools/report/verify.py
```

[驗收程式](summary.py)會依原始測次重新選最快對照、核對每個後端輸出、比值、分組及總分。每輪工作量依運算成本使用不同的重複次數，各方法的原始次數在 `raw.csv`。不將重複運算當成獨立樣本。
