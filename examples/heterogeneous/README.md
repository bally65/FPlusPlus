# M5 上的 CPU、GPU 與 ANE 批次推論

[小模型時間軸](../../benchmarks/results/ai/heterogeneous/trace/index.html) · [寬模型時間軸](../../benchmarks/results/ai/heterogeneous/wide/trace/index.html) · [所有原始數據](../../benchmarks/results/ai/heterogeneous) · [固定速率能源測試](power.md)

工作負載是用 F++ 訓練的手寫數字模型。每批分類 10,000 張相同的測試影像。程式讀入同一個 FAD1 檢查點，把每張影像指派給一條路徑，再依原順序合併。以下結果只檢查最終類別是否相同。浮點分數允許不同。

## 兩個模型的結果不同

| 網路 | 每程序重複批次 | 分工 | 純推論相對最快單裝置 | 含本次選擇成本 |
|---|---:|---|---:|---:|
| 784 → 128 → 64 → 10 | 240 | 自動，Core ML 一次 512 張 | 1.149 倍 | 0.232 倍 |
| 同上 | 1,200 | 同設定 | 0.943 倍 | 0.539 倍 |
| 784 → 512 → 256 → 10 | 1,200 | 自動，Core ML 一次 2,048 張 | 1.540 倍 | 0.938 倍 |
| 同上 | 1,200 | 使用既有快取並重驗 | 1.513 倍 | 1.483 倍 |
| 同上 | 1,200 | 固定三路，CPU 1,808、GPU 6,144、Core ML 2,048 | 1.528 倍 | 1.528 倍 |
| 同上 | 1,200 | CPU 2,320、GPU 7,680 | 1.260 倍 | 1.260 倍 |

先在 [35 組驗證分工](../../benchmarks/results/ai/heterogeneous/pilot.csv)試跑。正式用相同機器，每種方法各跑 10 個獨立程序，逐輪洗牌，與當輪最快且分類一致的單裝置相比。取配對比值的中位數。單裝置包含 CPU、Metal 和三種 Core ML 分塊。三次試驗中最快的單裝置都是 Metal。三份表保留所有方法、最慢比值和 95% 重抽樣區間。分工選擇在驗證集完成，分類比對使用後續獨立測試集。小模型的早期診斷也曾查看測試集，因此這是工程比較，不是新資料集的盲測。

- [小模型短測](../../benchmarks/results/ai/heterogeneous/short/summary.csv)共 130 個程序。[小模型長測](../../benchmarks/results/ai/heterogeneous/sustained/summary.csv)共 110 個程序。擴大重複次數後未維持優勢。判斷日常短作業時，應考慮校準、快取驗證、資料和模型載入。
- [寬模型長測](../../benchmarks/results/ai/heterogeneous/wide/summary.csv)共 170 個程序。測試集正確率為 98.16%，與同權重的 CPU 參考分類差異為零。每個程序在所有批次核對類別編號總和，結束時逐張核對最後一批，並保留雜湊。不可把重複計算次數當成不同影像數。
- 寬模型的 `wide-auto2048` 十輪皆選到相同分工，為表中 1,808／6,144／2,048 張。純推論比值的 95% 區間為 1.511～1.564，最慢一輪 1.405。每批中位數約 1.99 毫秒。首次校準中位數約 1.52 秒，重用既有計畫時約 50 毫秒。若連程序啟動、載入與離開都算在內，配對速度中位數首次 0.941 倍，已有快取後 1.473 倍。快取首次建立時間另存於 `prime_wall_ns`，不計入第二次程序。手動固定分工的整體程序速度中位數 1.516 倍。
- `passes` 只表示所列分類、重複和速度的子門檻達成。能源需獨立檢驗。比較基準是本實作測到的最快單裝置路徑，無法代表所有可能的最佳化。較寬模型計時的部分時段在同機開發及檢查編譯器，背景負載並未鎖定。

- [減少 CPU 計算的第二輪](power.md#減少主機運算後的第二輪)另跑 70 個獨立程序。寬模型以 GPU 7,952 張和 Core ML 2,048 張分工，純推論為最快單裝置的 1.171 倍，整機能量估計中位數為同場 GPU 的 0.993 倍。

## 實際做了哪些工作

1. [原生後端](native.f90)在啟動時讀取 8 位元影像，轉成 FP32 並預先放入共用輸入緩衝區。CPU 分塊呼叫 Accelerate SGEMM。[GPU 核心](kernels.f90)用 Fortran 撰寫，結合 Metal 4 矩陣輔助函式、偏置、ReLU 與輸出整理。每個程序另外把 32 張圖的 3×3 卷積、偏置和 ReLU 共 100,352 個數值與 CPU 核對，容差 10⁻⁶。這個卷積是單獨的操作測試，不加進模型工作量。
2. [轉換工具](export.py)將三個線性層寫成 Core ML 的 1×1 卷積。Core ML 設為 CPU 和 Neural Engine，內部 FP16，介面 FP32。執行期會把指派的影像複製到固定容量的輸入，最後一塊不足時補零，結果只取有效列。Metal 的矩陣指令不能證明 ANE 有執行。
3. [F++ 程式](bridge.fplus)透過有界通道派工給 Core ML 工作執行緒，再提交 Metal 指令，主機同時計算自己的列。等待所有選定的生產者完成後，合併結果。加速器若前兩名分數相差不超過 0.05，CPU 再算該張。這是經驗門檻，沒有數學保證。`metal` 及名稱帶 `raw` 的對照停用重算，仍須比對分類。寬模型選定的三路分工每批重算 6 張。這些成本包含在推論時間。
4. [自動選擇](policy.fplus)測最多 17 種分工。每個候選先暖身再量三組，每組九次推論。用 5,000 張驗證影像重複兩次填滿校準批次。排除分類不一致或超過資源額度的候選後，取耗時中位數最低者。已驗到此網路的分支與合併，尚未提供任意神經網路的圖分割器。

## 硬體追蹤

[分析程式](overlap.py)以目標程序、Metal 計算命令緩衝區編號和模型專屬 ANE Prediction 事件配對。使用 [Metal 的命令時間](https://developer.apple.com/documentation/metal/mtlcommandbuffer)將主機計時對齊 Instruments。按命令編號合併相交的片段並保留中間的空隙，排除模型載入和五次暖身。原始 Instruments 檔可能含同機其他程序資料，這裡只附模型事件與相對計時。開啟追蹤本身會改變效能，因此速度表使用平常計時，未用儀器內的耗時代替。

| 10 輪 × 360 批 | GPU 與 ANE 有重疊 | 落在 CPU 呼叫內 | 扣除誤差後估計 | 缺少 ANE 事件 |
|---|---:|---:|---:|---:|
| 小模型並行 | 1,823 | 502 | 204 | 372 |
| 小模型循序 | 0 | 0 | 0 | 22 |
| 寬模型並行 | 3,583 | 3,569 | 3,565 | 0 |
| 寬模型循序 | 0 | 0 | 0 | 0 |

[小模型](../../benchmarks/results/ai/heterogeneous/trace/summary.csv)固定 CPU 2,832、GPU 6,144、Core ML 1,024 張。[寬模型](../../benchmarks/results/ai/heterogeneous/wide/trace/summary.csv)固定 1,808／6,144／2,048 張。CPU 一欄是主機計算函式的時間區間。從三個區間的交集扣除執行緒未運行的時間估計，再扣除兩倍對時誤差及額外時鐘餘量，對時差超過 2 微秒的批次估為 0。這是三路重疊估計，CPU 沒有逐週期追蹤。缺少 ANE 事件的批次不算重疊，事件很短也無法外推裝置使用率。最初直接由儀器啟動的一次測試沒有完成，後續改用附加至本測試 PID 的方式，未用失敗的資料計算比值。

## 建置和重跑

先依 [MNIST 教學](../vision/README.md)準備影像與第 0 組模型。從本目錄開始。`PY` 指向裝有 NumPy、PyTorch 的 Python，`CORE_PY` 指向已安裝 coremltools 9.0 和 NumPy 的 Python。兩者可為不同虛擬環境。

```sh
./build.sh
for n in 512 1024 2048
do
  "$CORE_PY" export.py ../vision/build/example.fad build/ml$n --rows "$n"
  xcrun coremlcompiler compile build/ml$n/vision.mlpackage build/ml$n
done
python3 check.py ../vision/build/data ../vision/build/example.fad
python3 compare.py build/short --data ../vision/build/data --checkpoint ../vision/build/example.fad
python3 compare.py build/long --sustained --seed 894201 --repeats 1200 --data ../vision/build/data --checkpoint ../vision/build/example.fad
```

寬模型另存一份，不改動已完成的網路。

```sh
"$PY" ../vision/prepare.py ../vision/build/raw build/wide-data --wide --trials 1
../vision/build/train-cpu build/wide-data 0 8 250 build/wide.fad 512 256
"$PY" ../vision/checkpoint.py build/wide-data build/wide.fad
export VISION_BUILD_DIR="$PWD/build/wide"
./build.sh
for n in 512 1024 2048
do
  "$CORE_PY" export.py build/wide.fad "$VISION_BUILD_DIR/ml$n" --rows "$n"
  xcrun coremlcompiler compile "$VISION_BUILD_DIR/ml$n/vision.mlpackage" "$VISION_BUILD_DIR/ml$n"
done
python3 compare.py build/wide-trials --built "$VISION_BUILD_DIR" --sustained --wide --trials 10 --repeats 1200 --seed 61104 --data build/wide-data --checkpoint build/wide.fad
```

## 排程與重現

`classify` 接受模型資料夾、影像資料夾、GPU 張數、Core ML 張數、重複次數、資料分割、低信心差距的千分值、是否收集時間戳、是否循序、追蹤附加前等待的毫秒數、暫存預算位元組、搬移預算位元組、每批程序 CPU 能量預算奈焦耳、最低模擬溫度等級。後十項都有預設值。GPU 張數為 −1 時自動校準，資料分割 0 是驗證、1 是測試。手動分配時 GPU 張數必須是 16 的倍數且總數不能超出 10,000。下列命令使用上面建立的寬模型。

```sh
mkdir -p build/local-cache
export FPP_CACHE_DIR="$PWD/build/local-cache"
"$VISION_BUILD_DIR/classify" "$VISION_BUILD_DIR/ml2048" build/wide-data -1 0 1200 1 50
"$VISION_BUILD_DIR/classify" "$VISION_BUILD_DIR/ml2048" build/wide-data -1 0 1200 1 50
```

- [排程標準庫](../../compiler/fxx/stdlib/schedule.fplus)檢查工作區段、裝置完成狀態、應用程式暫存與搬移預算。暫存預算是同時處理的激活值、輸出與 Core ML 介面大小，不是整個程序的配置上限。輸入和權重常駐，Metal 裝置緩衝區會預先配置。搬移量是顯式複製的估計，沒有追蹤驅動程式內部的額外搬移。
- CPU 能量條件使用各候選校準中位數，0 表示不設限。該條件無法硬性限制其他裝置或每次呼叫的總功耗。啟動時讀取 [ProcessInfo 的 thermalState](https://developer.apple.com/documentation/foundation/processinfo/thermalstate-swift.enum/serious)，每 32 批重查。嚴重時不並行，危急時只允許 CPU。運行途中升級會改由 CPU 執行並降低提交頻率。只以注入較高等級測試切換條件，沒有故意讓機器過熱。
- [快取](plans.f90)以作業系統、硬體、執行檔、核心、模型、輸入、分塊和限制的雜湊識別，沒有儲存權重。只接受程式列出的候選編號，讀回後重新檢查資源與分類。若檔案內容損壞，重新校準後以暫存檔原子更名。僅在設定 `FPP_CACHE_DIR` 且指向可寫的既有私人資料夾時寫入。手動分工和正式獨立測量不依賴這個目錄。

## 重新收集追蹤

原始儀器資料可能含同機其他軟體資訊，請只在本機保留。本命令在新目錄內儲存每次附加到目標程序的資料，然後僅輸出上述相對區間和統計。

```sh
unset FPP_CACHE_DIR
mkdir -p build/private-traces
for i in {1..10}
do
  for sequential in $((i%2)) $(((i+1)%2))
  do
    ./trace.sh build/private-traces/r$i-$sequential "$VISION_BUILD_DIR/ml2048" build/wide-data 6144 2048 "$sequential" 360
  done
done
python3 trace_report.py build/private-traces build/summary
python3 timeline.py build/summary build/summary/index.html
```

不需要原始 Instruments 檔也能重算已發布資料。執行 `python3 trace_report.py ../../benchmarks/results/ai/heterogeneous/wide/trace`，會核對每批與每輪的總和。從 `intervals.csv` 與 `runs.csv` 可再產生完整離線時間軸。小模型相同，追蹤時改用 `build/ml1024`、`../vision/build/data`、6,144 及 1,024，並取消 `VISION_BUILD_DIR`。

## CPU 取樣和三路同時執行

[寬模型時間軸](../../benchmarks/results/ai/heterogeneous/wide/trace/index.html) · [小模型時間軸](../../benchmarks/results/ai/heterogeneous/trace/index.html) · [寬模型逐輪取樣](../../benchmarks/results/ai/heterogeneous/wide/trace/cpu_summary.csv) · [小模型逐輪取樣](../../benchmarks/results/ai/heterogeneous/trace/cpu_summary.csv)

在同一批 40 份 Instruments 紀錄中，另匯出 Time Profiler 的 `time-profile`。只取本次 `classify` 程序的主執行緒，必須處於 Running 狀態，而且堆疊同時含有 `fpp_v_cpu` 及 `cpu_predict`。缺少堆疊的取樣不計。每輪先按指令分組，用完整的 Metal 區間重建時間原點。首尾時間必須全部對上已發布資料，再將時間點對回所屬批次。每個時間點只計一次。

| 組別，各 3,600 批 | CPU 分類取樣數 | 取樣瞬間 GPU 與 ANE 都活躍 | 各端保留 5 µs 後 | 其中堆疊含 SGEMM | 有保留點的輪次 |
|---|---:|---:|---:|---:|---:|
| 寬模型並行 | 5,820 | 702 | 672 | 637 | 10/10 |
| 寬模型循序 | 5,618 | 0 | 0 | 0 | 0/10 |
| 小模型並行 | 2,569 | 0 | 0 | 0 | 0/10 |
| 小模型循序 | 2,358 | 0 | 0 | 0 | 0/10 |

寬模型並行的 702 個點分別來自 702 批。對 CPU 主機工作、Metal 和 ANE 各區間頭尾保留 5 微秒，且主機與 Metal 對時差須不超過 2 微秒，留下 672 批。時間軸可按「下一個三路取樣」跳到這些點。第一輪第三批在開始後約 1.342 毫秒取樣到第 6 號 CPU 核心呼叫矩陣乘法，同時有 Metal 計算與 ANE 硬體事件。

這是瞬間觀察。取樣時間的權重無法直接當成三路持續時間，未取到樣本的批次也不能判為未重疊。小模型的 ANE 記錄很短且缺少 372 批，先前以時段交集估計的 204 批仍需個別解讀。兩種模型都保留時間區間估計、取樣點與沒有事件的情形。

僅用發布的 CSV 就能重算點與區間的相交條件。原始時間、程序識別碼、完整堆疊和儀器檔留在測試機。重現以絕對時鐘比對的部分需自行錄製相同的 20 份實驗，命名 `r1-0` 至 `r10-1`，0 是並行，1 是循序。使用下列命令，`OUT` 中應已有同一批紀錄的 `intervals.csv`、`runs.csv` 和 `summary.csv`。

```sh
python3 cpu_samples.py ../../benchmarks/results/ai/heterogeneous/wide/trace
python3 cpu_samples.py ../../benchmarks/results/ai/heterogeneous/trace
# 若有自行錄製的完整資料，可額外執行
mkdir "$CPU_EXPORT"
for run in $(seq 1 10); do
  for mode in 0 1; do
    file=r$run-$mode
    xcrun xctrace export --input "$RAW/$file.trace" \
      --xpath '/trace-toc/run[@number="1"]/data/table[@schema="time-profile"]' \
      > "$CPU_EXPORT/$file-time-profile.xml"
  done
done
python3 cpu_samples.py "$OUT" --extract "$RAW" "$CPU_EXPORT" "$CPU_EXPORT/results"
cp "$CPU_EXPORT/results"/cpu_*.csv "$OUT/"
python3 timeline.py "$OUT" "$OUT/index.html"
```
