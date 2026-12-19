# F++ 和 Rattle 的差距

[English experiment](../benchmarks/rounding/README.md) · [M5 結果](../benchmarks/results/rounding/m5.json) · [重跑程式](../benchmarks/rounding/run.py) · [Rattle 參照版本](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56)

**Rattle 領先的地方是編譯器的可證明性和自舉範圍。F++ 已實測的優勢在數值運算部署與多種裝置。** 這兩個專案沒有共同的總分。下表區分公開支援範圍、實測結果與形式證明。

| 問題 | F++ 1.4 預覽 | Rattle 研究預覽 |
|---|---|---|
| 哪些 CPU 環境跑過 | [六個託管環境](cloud.zh-TW.md)，Windows、Linux、macOS 各有 x86-64 和 ARM64。各平台驗收範圍有別 | [官方列出 x86-64 Linux](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md)，需要 AVX2 |
| 能否用自己重建編譯器 | [純量子集](../compiler/fxx/tools/bootstrap/README.md)可重建。完整編譯器以 Fortran 為主 | [完整編譯器以 Rattle 實作](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/bootstrap/README.md)，由 AnTT 起步，最後兩代要求逐位元相同 |
| 正確性的依據 | 比對參考答案、性質測試、錯誤注入、覆蓋率與可重現建置。沒有整個後端的語意保存定理 | 以 AnTT 表達前後條件，對 MIR 建立證明義務。[後端定理](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/compiler/backend/refinement/README.md)可在指定前提下連到 x86 執行檔。前端語意、AnTT 與外部程式碼有[信任邊界](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md) |
| 加速器 | [Apple M5](../examples/heterogeneous/README.md) 有 CPU、GPU、ANE 三路活動取樣。[Tesla T4](cloud.zh-TW.md)驗過固定三層 FP32 網路 | 本次查到的[官方目標](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md)是 x86-64 Linux，未據此推論 GPU 能力或速度 |
| 效能能否直接比較 | [M5 測量](../benchmarks/verification12.md)有 C++、Rust、MLX、PyTorch 等對照 | [官方首頁](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56)的 Rust 偵錯建置 10 倍是目標。沒有兩邊同機、同程式、同精度的直接測速 |

## 在相同數值題目上試一次

Rattle 的[捨入範例](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/examples/rounding)描述 17 個函式的證明，另有 3 個角度受限的三角函式。[原始碼](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/examples/rounding/src/lib.rt)列出其中 9 個函式的 31 組難例。本次只讀取這些數字，沒有建置或執行 Rattle，也沒有重查 AnTT 證明。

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
3. 若要比較吞吐量，必須先在同一台支援 AVX2 的 x86-64 Linux 主機建置兩套工具，統一輸入、數值契約、執行緒數與最佳化等級。[Rattle 建置說明](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md#building-from-source)列出 12 核、32 GiB 環境約需四至六小時自舉。此次 M5 與 T4 的數字沒有拿來代替這個比較。

完整重現方式見[實驗說明](../benchmarks/rounding/README.md)。只核對已發布結果，可執行 `python3 -B benchmarks/rounding/verify.py`。
