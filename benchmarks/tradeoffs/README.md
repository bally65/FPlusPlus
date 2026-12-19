> 預覽版 12 的測試程式會複製已核對的工具目錄。歷史 420 筆測量按當時的[完整驅動程式](../results/tradeoffs/official/run.py.source)核對原始雜湊。這些建置時間未重算成新快取的成績。

# F++ 在 M5 的 12 組取捨

[互動圖](../results/tradeoffs/explorer.html) · [測量設計](plan.md) · [420 筆原始結果](../results/tradeoffs/official/raw.csv) · [成對比值](../results/tradeoffs/analysis/pairs.csv) · [中位數、區間與極值](../results/tradeoffs/analysis/medians.csv) · [全部 Pareto 判定](../results/tradeoffs/analysis/frontiers.csv)

**需要維持原本加總順序時，可以直接寫 `sum(x * f64(0.5) + b)`。** 在這個動態 FP64 陣列測試裡，相較於先把乘積和加法結果分別存成兩個變數，GNU 和 LLVM 的純迴圈吞吐量分別為 **2.10 倍及 2.30 倍**。這是同一版 F++ 的兩種寫法。加速來自省掉中間張量，與一般矩陣相乘的效能無直接關係。

若可以明確指定加總順序，`sum(x * f64(0.5) + b, lanes=8)` 將連續的八個元素分配到八個獨立累加器，最後依序合併，再接上尾端。GNU 的每元素時間降到 0.228 奈秒，LLVM 為 0.237 奈秒。這是總耗時除以元素數，和單次呼叫的延遲不同。以配對吞吐量計，兩者分別達[手寫八路 Fortran](affine.f90)的 87.9% 和 90.6%。原生對照包含呼叫介面，與 B02 的九個 C++／Rust 核心分開。

## 同一批資料的完整結果

Apple M5、32 GiB、macOS 27.2.1、GNU Fortran 16.2.0 與 Flang 23.1.7。十輪，每輪 42 種設定，順序打亂。計時期間沒有同時執行本專案其他編譯或模擬。主機背景服務仍有波動。兩次試跑使用第 0 輪參數，分別保留[追加功能前](../results/tradeoffs/pilot1/raw.csv)及[追加後](../results/tradeoffs/pilot2/raw.csv)的資料，未放入正式樣本。

| 動態 FP64 算式，每元素 ns 中位數 | GNU | LLVM |
|---|---:|---:|
| 分開儲存兩個中間張量 | 2.148 | 2.383 |
| 直接表達式，依序加總 | 1.022 | 1.016 |
| 兩路 | 0.491 | 0.607 |
| 四路 | 0.279 | 0.511 |
| 八路 | 0.228 | 0.237 |
| 十六路 | 0.228 | 0.368 |
| 三十二路 | 0.263 | 0.238 |
| 直接索引 | 1.021 | 1.063 |
| 泛型函式 | 0.991 | 1.014 |
| 回呼函式 | 1.001 | 1.040 |
| 動態串列 | 1.009 | 1.454 |
| 連結八路原生程式，兩者共用 GNU 物件 | 0.202 | 0.228 |

每輪有 32,769 至 32,778 個元素，先暖身一次，再運算 96 次，偏移值每次不同。資料為可精確表示的整數和二分之一倍數。420 筆的兩個輸出欄位都與整數公式一致。**一般浮點資料需要另外驗。** [五種建置的 3,500 個逐位元結果](../../compiler/fxx/results/quality/lanes.log)全部符合各自的指定次序。另比較八路與循序加總，FP32 的 50 例有 26 例不同，FP64 的 50 例有 20 例不同。沒有全域更動求和次序。

泛型相對索引的成對時間比為 GNU 0.983、LLVM 1.033。把初始化也算進去，串列為 1.041、1.518。主機程序的第一次啟動、動態連結和建置另有成本。每個變體的冷建置、驗證後快取命中、啟動、執行及峰值 RSS 都保留在原始表。比值先在每輪計算，再取中位數，與直接除兩個中位數有小差異。

## 64 個呼叫點如何影響建置

固定同一份數值工作，只更改需要的結構型別數。每個應用程式都以空白快取開始，前端已建好。每種設定的第二次建置都須命中，且產物與當次首次建置逐位元組相同。

| 模式與型別數 | 首次建置 ms | 快取 ms | 產物 bytes | 計時迴圈 ms |
|---|---:|---:|---:|---:|
| GNU 最佳化，1 | 242.27 | 39.09 | 35,344 | 3.188 |
| GNU 最佳化，64 | 339.36 | 40.60 | 35,440 | 2.981 |
| GNU 偵錯，1 | 214.47 | 38.55 | 57,136 | 32.060 |
| GNU 偵錯，64 | 282.64 | 40.62 | 112,608 | 33.486 |

最佳化模式中，64 種型別比一種的冷建置時間多約 41%，檔案只增加 96 位元組。偵錯模式的檔案則接近兩倍。每組均檢查產生的程序數，另驗超過 `FPP_MAX_SPECIALIZATIONS` 時編譯會失敗。這個案例的特化函式很短，最佳化後有機會內聯或合併，不能把結果推廣到大型模板。

## 如何讀 12 組前緣

[核算程式](summary.py)把這批數據及過去實驗依工作負載、尺寸、執行環境分成 51 個比較組。每個組內的選項各算一點，合計 376 點。對各自列出的目標，149 點沒有被另一選項全面壓過。同一個選項可在不同問題重複出現。若兩個選項完全平手，兩者都保留。每筆的 `minimize` 欄是要減少的成本，`dominated_by` 列出所有在每個成本上皆不大於它且至少一項更低的其他選項。沒有把不同單位加成一個總分。微小差異可來自量測波動。

| 代碼 | 同時量測的指標 | 如何解讀 |
|---|---|---|
| T01 靜態與動態 | 核心時間、峰值 RSS、檔案大小、是否要求已知形狀 | [四個尺寸](../results/language/shapes/summary.csv)保留靜態與動態選項。256 階 GNU 動態版本在這組反而較快。 |
| T02 抽象與控制 | 含初始化的時間、RSS、原始碼位元組 | 文字長度只描述程式規模。原生方案連 Fortran 參考原始碼也算入。 |
| T03 安全與速度 | 純迴圈、RSS、成品大小、是否需要 unsafe | 外部程式使用手寫迴圈和未檢查的 ABI，差距也包含演算法與程式碼生成的影響。 |
| T04 建置與執行 | 冷、熱建置以及執行時間 | 另有[首次啟動與再執行](../results/language/builds/summary.csv)。偵錯建置較快，迴圈可能慢一個數量級。 |
| T05 特化與體積 | 冷建置、執行與位元組 | 1 到 64 個版本。增加特化數量可能同時提高建置和偵錯程式體積。 |
| T06 自動管理與延遲 | 實配、保留量、RSS、P99、P99.9 及最長觀測 | [受管資料區](../../compiler/fxx/results/system/allocation/summary.csv)兩種 GNU 策略均在前緣。池式減少實配，但保留 65,024 bytes。 |
| T07 並行與正確性 | 每個請求的吞吐倒數、P99、錯誤數及 RSS | 保留[兩批伺服器試驗](../service/README.md)。取消與競態另做功能檢查。 |
| T08 可攜與特化 | 靜態程式的時間、RSS、大小、是否需要 SME | 同機比較 GNU、LLVM 及 SME 的執行成本。跨平台另核對[功能和依賴](../../docs/platforms.zh-TW.md)，模擬器無法提供實機移植效能。 |
| T09 重現性與峰值 | 每階中位時間、兩份輸入的 FP32 差異數、最大正規化誤差 | [矩陣測試](../matrix/README.md)在 2,048 階以內以有序路徑為基準。3,072 階起只與 Accelerate 比，不能當成循序相等。 |
| T10 裝置與能量 | 非限速時間、限速整機估計、遲到比例、顯式搬移估計 | [寬模型](../../examples/heterogeneous/power.md)以相同分工分場量測。兩路每批估計搬移 6,822,528 bytes，GPU 為 400,000 bytes。混合分工更快，遲到比例也較高。 |
| T11 相容與演進 | 需修改的舊檔數、不同的輸出、產物大小 | [16 個 1.3 程式](../results/tradeoffs/legacy.csv)，每組十次，舊版、新版及遷移後均逐位元組相同，這組不需修改。負常數改動另由[專門測試](../../compiler/fxx/tests/v14/compat.py)涵蓋。 |
| T12 使用與觀測 | 總時間、迴圈、報告大小及是否有圖資訊、行時間和記憶體 | 相較一般命令，`--stats` 的總時間比為 0.996，`profile` 為 1.152，`profile --memory` 為 1.118。報告內容不同，測量有波動。 |

## 重算與重跑

```sh
# 在原始碼根目錄執行
tmp=$(mktemp -d)
data=benchmarks/results/tradeoffs
python3 benchmarks/tradeoffs/summary.py "$data/official" "$tmp/summary"
diff -ru "$data/analysis" "$tmp/summary"
python3 benchmarks/tradeoffs/explorer.py "$tmp/summary/frontiers.csv" "$tmp/explorer.html"
python3 compiler/fxx/tests/v14/lanes.py --m5
# 新實驗用 macOS time -l、GNU Fortran 和 Flang
python3 benchmarks/tradeoffs/run.py "$tmp/new"
python3 benchmarks/tradeoffs/summary.py "$tmp/new" "$tmp/new-summary"
# 原始版本請使用 6bcbb60913eecd173c606bd5d6bbd1318ca40ef0
python3 benchmarks/tradeoffs/legacy.py /path/to/FPlusPlus-1.3 "$tmp/legacy.csv"
```

[測量環境與原始碼雜湊](../results/tradeoffs/official/environment.txt)與正式輸入相連。修改測量程式或條件後應建立一份新資料。核算程式會拒絕缺測的輪次、重複順序、錯誤的輸出與不一致的來源。
