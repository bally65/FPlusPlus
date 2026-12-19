# F++ 和 Rattle 的差距

[English experiment](../benchmarks/rounding/README.md) · [M5 結果](../benchmarks/results/rounding/m5.json) · [重跑程式](../benchmarks/rounding/run.py) · [Rattle 參照版本](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56)

**Rattle 領先的地方是編譯器的可證明性和自舉範圍。F++ 已實測的優勢在數值運算部署與多種裝置。** 這兩個專案沒有共同的總分。下表區分公開支援範圍、實測結果與形式證明。

| 問題 | F++ 1.4 預覽 | Rattle 研究預覽 |
|---|---|---|
| 哪些 CPU 環境跑過 | [六個託管環境](cloud.zh-TW.md)，Windows、Linux、macOS 各有 x86-64 和 ARM64。各平台驗收範圍有別 | [官方列出 x86-64 Linux](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md)，需要 AVX2 |
| 能否用自己重建編譯器 | [純量子集](../compiler/fxx/tools/bootstrap/README.md)可重建。完整編譯器以 Fortran 為主 | [完整編譯器以 Rattle 實作](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/bootstrap/README.md)，由 AnTT 起步，最後兩代要求逐位元相同 |
| 正確性的依據 | 比對參考答案、性質測試、錯誤注入、覆蓋率與可重現建置。沒有整個後端的語意保存定理 | 以 AnTT 表達前後條件，對 MIR 建立證明義務。[後端定理](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/compiler/backend/refinement/README.md)可在指定前提下連到 x86 執行檔。前端語意、AnTT 與外部程式碼有[信任邊界](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md) |
| 加速器 | [Apple M5](../examples/heterogeneous/README.md) 有 CPU、GPU、ANE 三路活動取樣。[Tesla T4](cloud.zh-TW.md)驗過固定三層 FP32 網路 | 本次查到的[官方目標](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md)是 x86-64 Linux，未據此推論 GPU 能力或速度 |
| 效能能否直接比較 | [M5 測量](../benchmarks/verification12.md)有 C++、Rust、MLX、PyTorch 等對照 | [官方首頁](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56)的 Rust 偵錯建置 10 倍是目標。下方有實際的整數迴圈對照，未比較兩套編譯器對其他應用的吞吐量 |

## M1 的三輪同機整數矩陣實測

使用同一份公開題目與原有門檻，每輪固定在一台 Linux 主機的同一個邏輯 CPU，交錯執行兩個程式。三次分到不同型號的 AMD EPYC。每種迴圈與尺寸各配對 10 次，表中列各組配對中位數的最小值與最大值。分母是 F++ 時間。記憶體欄則以 F++ 峰值 RSS 除以 Rattle 峰值 RSS。

| 工作紀錄 | 核心速度比 | 完整程序速度比 | 峰值記憶體比 |
|---|---:|---:|---:|
| [9V74](https://github.com/bally65/FPlusPlus/actions/runs/50464668914) | 2.76～6.65× | 1.005～4.338× | 1.18～1.81× |
| [7763](https://github.com/bally65/FPlusPlus/actions/runs/50470919288) | 3.65～7.14× | 1.007～4.655× | 1.17～1.97× |
| [9V45](https://github.com/bally65/FPlusPlus/actions/runs/50474350112) | 3.58～11.72× | 1.004～5.681× | 1.18～1.86× |

![三輪同機比較](../assets/m1-matrix.svg)

600 個程序都完成。其中 480 個為兩種整數迴圈的直接對照，額外 120 個 FP64 打包程序不列入比值。各輪另編譯只多印出結果的版本，合計逐格比對 16,715,148 個值，與獨立 i64 Fortran 參考答案一致。三輪重複了固定輸入。完整程序含至少一秒暖機，128 階幾乎打平，最高 11.72 倍只出現在單台 1024 階 i-j-k 迴圈的核心測量。兩份社群編譯器有相同位元組，未取得 Anthropic 的發行者認證。

[原始資料與完整表格](../benchmarks/results/m1/README.md) · [事前測量規則](../conformance/m1/matmul/PROTOCOL.md) · [溢位、負值與形狀檢查](../conformance/m1/matmul/differential.py)

## 原始 1.4 對照實驗

[事前固定的測試規則](../benchmarks/matrix_i32/PROTOCOL.md) · [同機實測](https://github.com/bally65/FPlusPlus/actions/runs/50452678308/job/155674177904) · [200 筆原始紀錄](../benchmarks/results/matrix_i32/epyc.jsonl) · [完整時間及峰值記憶體](../benchmarks/results/matrix_i32/summary.csv)

同一台 Ubuntu 24.04、AMD EPYC 9V45 虛擬機，固定一顆邏輯 CPU。兩邊採相同輸入、i32 運算和迴圈順序。四種尺寸各有十組獨立程序，隨機安排先後次序。每個程序至少暖機一秒，表內列各程序中位數的中位數。表末欄在同一組內先相除，再取十組中位數。

| 邊長 | 迴圈 | Rattle 毫秒 | F++ 毫秒 | F++ 耗時 ÷ Rattle 耗時 |
|---:|---|---:|---:|---:|
| 128 | i-j-k | 1.554 | 15.934 | 10.26 倍 |
| 256 | i-j-k | 12.207 | 122.506 | 10.20 倍 |
| 512 | i-j-k | 125.854 | 1,011.235 | 8.06 倍 |
| 1024 | i-j-k | 2,833.357 | 8,107.029 | 2.91 倍 |
| 128 | i-k-j | 0.953 | 20.937 | 21.95 倍 |
| 256 | i-k-j | 7.263 | 168.173 | 22.97 倍 |
| 512 | i-k-j | 57.032 | 1,322.423 | 23.35 倍 |
| 1024 | i-k-j | 454.539 | 10,601.381 | 23.43 倍 |

**Rattle 在這八組受檢迴圈都比較快。** 兩份社群建置的 Rattle 編譯器位元組相同，但缺 Anthropic 官方簽署。使用 [原題的 Rust dialect 程式](https://github.com/CS21B043/rattle-bench/blob/9e8d0dd7d82031bd4d204019895c7ab64fb5a189/matmul/rattle/rust-dialect/src/main.rt)、Bazel 9.3.1、預設啟用證明的規則與 O3。F++ 用 GNU Fortran 13.3.0、O3 與禁止 unsafe 的 CPU 模式。F++ 的通用整數串列用 64 位元欄位，Rattle 用 32 位元向量。200 個程序的輸出總和皆符合獨立計算的檢查和，沒有逐格核對 Rattle 的整張輸出。

**另一條矩陣路徑**將輸入打包成 FP64，使用 `@` 後轉回 i32，計入轉換。以題目限制的整數範圍可精確表示所有乘積和部分和。1024 方陣中位時間 217.661 毫秒，整程序 1.811 秒，峰值 RSS 58.84 MiB。這條路徑和上表的受檢整數迴圈不同，沒有合併排名。完整的配對區間、背景負載與限制見[實驗結果](../benchmarks/matrix_i32/README.md)。

## 另一組實驗，FP32 捨入

Rattle 的[捨入範例](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/examples/rounding)描述 17 個函式的證明，另有 3 個角度受限的三角函式。[原始碼](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/examples/rounding/src/lib.rt)列出其中 9 個函式的 31 組難例。捨入實驗只讀取這些數字，沒有執行 Rattle 的捨入程式或重查其 AnTT 證明。

先用 [MPFR](https://www.mpfr.org/) 的 24 位元有效精度直接捨入，再以 256 位元有效精度獨立計算後轉回 FP32。兩種算法在這批資料上相符，31 個公開預期值也全部相符。F++ 讀入的只有函式編號和輸入值。M5 上用 GNU Fortran 16.2 與 Flang 23.1.7 各跑兩輪，兩條路徑的輸出摘要一致。

下表是**與最近 FP32 答案不同的筆數**，愈少愈好。一般路徑的 5 個直接函式是自然對數、常用對數、雙曲正弦、反餘弦與反正切。其餘 4 個函式 exp2、log1p、asinh、acosh 用現有 FP64 運算組合。31 題中的 12 題可以直接呼叫，答對 6 題。另 19 題使用組合公式，這批全部差一個相鄰浮點值。

| 樣本 | 函式與輸入組合 | 一般路徑 | 先用 FP64 再捨入 | 依邊界判斷重算 | 實際改用 128 位元 |
|---|---:|---:|---:|---:|---:|
| Rattle 的 31 組難例 | 31 | 25 | 31 | 0 | 31 |
| 各難例兩邊各 512 個相鄰值 | 31,744 | 122 | 0 | 0 | 16 |
| 一般亂數 | 36,864 | 68 | 0 | 0 | 0 |
| 另取亂數種子、依位元分布抽樣 | 589,824 | 26,492 | 0 | 0 | 0 |
| **每個後端合計** | **658,463** | **26,707** | **31** | **0** | **47** |

為什麼一律升到 FP64 還會出錯？當精確答案極靠近兩個 FP32 值的正中間，FP64 可能已把微小差異捨掉，最後再捨入就會選錯方向。這批難例刻意集中在這個位置。保留組則包含很大的數，大多數差異來自反正切。以輸入 10⁸ 為例，macOS 的 `atanf` 與兩個編譯路徑都給 1.570796251296997，最近的結果為 1.5707963705062866。各筆觀察到的差異都只差一格。**這個抽樣分布不代表一般應用的錯誤率。**

[選用範例](../benchmarks/rounding/robust.fplus)先用 FP64 算，若落在捨入中點附近的 64 個 FP64 間距內，才呼叫 [Fortran 的 binary128 函式](../benchmarks/rounding/wide.f90)。沒有把 31 個答案寫進去。這個距離是經驗設定。[200,698 個邊界控制案例](../benchmarks/rounding/check_guard.f90)只檢查判斷邏輯，無法證明所有輸入都會捨入正確。

## 成本與限制

兩輪各啟動 12 個程序，每個程序先暖機，再輪替四種方法的次序。用前 68,639 組資料計時，包含陣列讀取、函式分派與檢查和。逐筆正確性驗收、MPFR、編譯、輸入和輸出另計。下表為 24 次程序各自的平均每筆時間，再取中位數，單位為奈秒。

| 路徑 | 一般 | FP64 | 每筆均用 binary128 | 依邊界判斷重算 |
|---|---:|---:|---:|---:|
| GNU | 5.749 | 5.947 | 439.097 | 7.459 |
| LLVM | 8.072 | 8.442 | 442.944 | 13.535 |

[第一輪](../benchmarks/results/rounding/first.csv)與[第二輪](../benchmarks/results/rounding/replay.csv)顯示，判斷重算比一般路徑分別增加約 30% 和 68% 的時間。兩邊都使用同一個 GNU Fortran 高精度函式庫。此功能保留為高精度實驗，沒有改變預設數學函式，也沒有用本表推算相對 Rattle 的速度。

## 最值得先補的差距

1. 從純量自舉範圍開始，先定義一組可獨立檢查的整數、陣列邊界與錯誤傳播語意，再檢查產生的 Fortran 或 LLVM IR 是否符合契約。
2. 為數學函式分開列出精度、速度、有限測試與證明的適用範圍。這次 31 題全對只支持這批數值。
3. 先查索引算術、逐次界線檢查與泛型整數儲存的成本。只有證明指定範圍不會溢位或越界後，才可把檢查移出迴圈。保留錯誤輸入、舊版與更新後的對照。

完整重現方式見[實驗說明](../benchmarks/rounding/README.md)。只核對已發布結果，可執行 `python3 -B benchmarks/rounding/verify.py`。
