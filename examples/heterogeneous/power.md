# 每秒 100 萬張的整機能量估計

[交替測量程式](power.fplus) · [20 個原始時間窗](../../benchmarks/results/ai/heterogeneous/wide/power/controller.log) · [計數器明細](../../benchmarks/results/ai/heterogeneous/wide/power/windows.csv) · [十組配對](../../benchmarks/results/ai/heterogeneous/wide/power/energy-pairs.csv) · [完整統計](../../benchmarks/results/ai/heterogeneous/wide/power/energy.json)

M5 以同一個 784 → 512 → 256 → 10 模型和同一批影像測量。最高吞吐量較好的三路配置，在固定吞吐量下反而較耗電。十組配對中位數高 7.91%，95% 重抽樣區間為 1.037～1.435 倍，最差 1.801 倍。4 組超過 1.10，10 組均高於 1。若只看點估計，符合 110% 這一條。若要求每輪或整個區間都符合，這套設定沒有過關。

| 指標 | GPU 單跑 | GPU 6,144、Core ML 2,048、CPU 1,808 |
|---|---:|---:|
| 每秒影像數中位數 | 999,983 | 999,978 |
| 整機平均功率的中位數 | 4.933 W | 5.285 W |
| 整機每張影像能量中位數 | 4.934 µJ | 5.285 µJ |
| 程序 CPU 每張能量中位數 | 0.0099 µJ | 0.5778 µJ |
| 逾時批次 | 87／59,995 | 106／60,000 |

每 10 毫秒安排 10,000 張，維持相同處理速率。先對每條路徑暖身。每個完整時間窗讀取 59 或 60 次控制器樣本的累計差。每組兩種方法，奇數組先跑 Metal，偶數組先跑混合。每個批次核對類別總和，各時間窗結束核對每個類別。所有時間窗的電源都處於外接且未充電狀態，沒有計數器報錯，溫度狀態均為 nominal。未扣除閒置或背景程式。第一與第二組的差距最大，完整保留，不把成因推斷成裝置本身。

[平台程式](telemetry.c)以 IOKit 公開讀取介面存取 `AppleSmartBattery` 的 `PowerTelemetryData`。按 `AccumulatedSystemLoad` 的差除以 `SystemLoadAccumulatorCount` 的差來估計毫瓦，再乘實際秒數並換算成焦耳，最後除以該時間窗的影像數。`SystemPowerIn` 的兩個累計量作交叉對照，這台機器在這些時間窗的差值一致。欄位及單位參考 [Macli 的欄位說明](https://macli.ljh.sh/battery/)及 [MacWatt 實作](https://github.com/ytomasch/macwatt)。欄位名稱及物理解釋不是 Apple 保證不變的公開量測規格。結果包含螢幕、記憶體和其他程式，沒有量測牆上插座或單一裝置電源軌。程序 CPU 計量另見[方法](../vision/energy/README.md)。GPU 單跑也包含 CPU 提交指令與取回類別。

依[建置說明](README.md)建立寬模型，在外接電源且無充電時從本目錄執行。程式先等待下一個計數器更新，十組合計約 20～21 分鐘。沒有適用的控制器資料、充電狀態改變或溫度過高時會中止。輸出檔請用新名稱。

```sh
GFORTRAN_UNBUFFERED_ALL=1 "$VISION_BUILD_DIR/power" "$VISION_BUILD_DIR/ml2048" build/wide-data 10 10000000 6144 > build/controller.log
python3 energy_report.py build/controller.log build/power-summary
```

## 減少主機運算後的第二輪

同一個寬模型，每批把 7,952 張給 Metal，2,048 張給 Core ML，CPU 負責提交、合併和分數差不超過 0.05 的重算。這一批需要重算 7 張。先做單獨的[速度測試](../../benchmarks/results/ai/heterogeneous/offload/summary.csv)，七種方法各啟動十個程序，每次重複 1,200 批。相對每輪最快單裝置的純推論吞吐為 1.171 倍，95% 重抽樣區間 1.168～1.176，最低 1.166。同場固定三路為 1.533 倍。所有方法的最終分類一致。沒有把這輪測到的時間當作其他模型的預設分工。

再用相同每秒 100 萬張的設定，另跑 20 個一分鐘時間窗。整機每張能量配對比值的中位數為 **0.993 倍**，95% 重抽樣區間 0.961～1.165，最差 1.387。3／10 組高於 1.10。所有樣本都納入。兩輪的系統背景功耗不同，跨輪比較請看各輪與自己對照組的比值。

| 指標 | 同場 GPU 單跑 | GPU 7,952、Core ML 2,048 |
|---|---:|---:|
| 每秒影像數中位數 | 999,981 | 999,984 |
| 整機平均功率中位數 | 4.843 W | 4.836 W |
| 整機每張影像能量中位數 | 4.843 µJ | 4.836 µJ |
| 程序 CPU 每張能量中位數 | 0.0095 µJ | 0.1396 µJ |
| 逾時批次 | 28／60,000 | 88／60,000 |

第 5 組第二個時間窗與另一次約 8 秒的編譯作業重疊，會干擾整機讀值。主結果不排除該組。作為敏感度分析，去掉**整組**後，剩下 9 組比值中位數為 0.986，仍有 2 組超過 1.10。控制器每個時間窗約 59～60 個樣本，兩條供電累計值一致。最大配對速率差 0.00140%。這些時間窗來自同一個程序，重抽樣未校正時間相關性，無法證明每次啟動或每個新模型都能穩定通過。

[第二輪原始時間窗](../../benchmarks/results/ai/heterogeneous/offload/power/controller.log) · [明細](../../benchmarks/results/ai/heterogeneous/offload/power/windows.csv) · [十組配對](../../benchmarks/results/ai/heterogeneous/offload/power/energy-pairs.csv) · [完整統計](../../benchmarks/results/ai/heterogeneous/offload/power/energy.json)

```sh
python3 compare.py build/offload --built "$VISION_BUILD_DIR" --wide --offload --seed 22714 --trials 10 --repeats 1200 --data build/wide-data --checkpoint build/wide.fad
GFORTRAN_UNBUFFERED_ALL=1 "$VISION_BUILD_DIR/power" "$VISION_BUILD_DIR/ml2048" build/wide-data 10 10000000 7952 > build/controller2.log
python3 energy_report.py build/controller2.log build/offload/power
```

## 十個獨立程序的追加測量

重新建置編譯器和推論程式後，先用與第二批相同的分工[重測速度](../../benchmarks/results/ai/heterogeneous/independent/summary.csv)。70 個獨立程序，七種分工，每次跑 1,200 批。每輪最快單裝置均為 Metal。交給 Metal 7,952 張及 Core ML 2,048 張的模式達 1.173 倍，95% 重抽樣區間 1.171～1.178，最低 1.171。固定三路在這批達 1.540 倍，最低 1.530。70 個程序的最終 10,000 張分類雜湊全同。冷啟動、每批耗時與全程序時間另見[原始紀錄](../../benchmarks/results/ai/heterogeneous/independent/measurements.jsonl)。

能量使用前述 7,952 和 2,048 張的分工，不為 CPU 預留固定的整批列數。CPU 仍提交命令、合併並處理低信心重算。每組使用一個全新的程序、相同暖身和兩個約 60 秒的時間窗。交替先跑單一 GPU 和混合分工。與前兩批相比，這次刻意避免同時啟動其他重編譯、瀏覽器或模型計時。電腦仍有一般開發和背景作業，未扣除。每一組的輸出、完整供電狀態及計數器均需通過檢查。

| 指標 | GPU 單跑 | GPU 和 Core ML |
|---|---:|---:|
| 每秒張數中位數 | 999,981 | 999,984 |
| 平均功率中位數 | 4.832 W | 4.735 W |
| 整機每張估計 | 4.832 µJ | 4.735 µJ |
| 程序 CPU 每張 | 0.0097 µJ | 0.1381 µJ |
| 超過 10 毫秒排定時間 | 52／60,005 | 112／59,990 |
| 逾時比例 | 0.0867% | 0.1867% |

配對整機每張能量的比值中位數為 **0.981 倍**，95% 重抽樣區間 0.966～1.020，個別比值 0.928～1.052，0／10 組高於 1.10。最大配對吞吐差為 0.00128%。本批通過 B10 的本機能量與吞吐子條件。單批逾時次數較多，仍需要精確逐批期限的應用應另行驗證。前兩批的超標和背景負載風險依然存在。沒有測插座電力、獨立電源軌或其他 Mac。

[十次程序啟動紀錄](../../benchmarks/results/ai/heterogeneous/independent/power/processes.csv) · [二十個原始時間窗](../../benchmarks/results/ai/heterogeneous/independent/power/controller.log) · [逐次比值](../../benchmarks/results/ai/heterogeneous/independent/power/energy-pairs.csv) · [統計](../../benchmarks/results/ai/heterogeneous/independent/power/energy.json)

```sh
python3 compare.py build/independent --built "$VISION_BUILD_DIR" --wide --offload --seed 39739 --trials 10 --repeats 1200 --data build/wide-data --checkpoint build/wide.fad
python3 repeat_power.py "$VISION_BUILD_DIR" build/wide-data build/independent/power --gpu-rows 7952 --period 10000000 --count 10
```
