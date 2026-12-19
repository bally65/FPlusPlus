# 固定吞吐量的 CPU 能量估計

使用第 0 組模型和 10,000 張 MNIST 測試影像。每 10 毫秒處理一整份測試集，每次程序先做 11 次不計時的預測，接著測 150 次。每次均核對 9,782 張正確，總計 1,467,300 次命中。每批 4 種方法 × 10 組配對，兩批合計 1.2 億筆重複分類，資料仍只有 10,000 張。計時包含取資料、模型、求最大分數的位置、正確數統計及等待到下一個固定時刻。不另扣背景值。

[原始資料一](../../../benchmarks/results/ai/energy/batch1/samples.csv) · [原始資料二](../../../benchmarks/results/ai/energy/batch2/samples.csv) · [獨立重算](measure.py) · [計數器程式](counters.c)

| 方法 | 第一批 µJ／張 | 第二批 µJ／張 | 第二批相對耗能 | 第二批逾時／1,500 |
|---|---:|---:|---:|---:|
| F++ GNU | 0.716 | 0.736 | 0.743 倍 | 3 |
| F++ LLVM | 1.032 | 1.031 | 1.034 倍 | 0 |
| PyTorch CPU、FP32 輸入 | 0.994 | 0.998 | 1.000 倍 | 6 |
| PyTorch CPU、8 位元輸入 | 1.431 | 1.449 | 1.457 倍 | 8 |

兩批的程序都是同一份權重，FP32 矩陣乘法採 Accelerate，PyTorch 使用單執行緒 CPU。每組各以能耗最低的受測 PyTorch CPU 版本為分母，列出配對中位數。第二批 GNU 的 95% 重抽樣區間為 0.734～0.759 倍，LLVM 為 0.984～1.064 倍。單輪最差為 0.798 倍與 1.111 倍。平均吞吐量相對差在 0.2% 內。第一批後段曾有其他編譯工作同時進行，第二批避免其他編譯，但保留原有的低負載一小時並行壓測。第一批 GNU 有 3 次逾時。另見 [第一批](../../../benchmarks/results/ai/energy/batch1/summary.csv) 及 [第二批](../../../benchmarks/results/ai/energy/batch2/summary.csv) 的完整結果。

## 能量的範圍

以本程序的 `proc_pid_rusage(getpid(), RUSAGE_INFO_V6, ...)` 讀取 `ri_energy_nj` 的前後差。數字是系統對該程序的 CPU 能量估計，單位為奈焦耳。定義可核對 [XNU 的資源統計](https://github.com/apple-oss-distributions/xnu/blob/main/bsd/sys/resource.h) 及 [任務計量實作](https://github.com/apple-oss-distributions/xnu/blob/main/osfmk/kern/task.c)。未測插座、顯示器、電池、GPU 或 ANE 的能量。這台 macOS 的 Instruments Power Profiler 不支援本機記錄，`powermetrics` 需要管理員權限。未提高權限。這項測試不能證明整機能效或異質排程的收益。

從本目錄開始，先依[視覺範例](../README.md)建立第 0 組模型。

```sh
./build.sh
python3 measure.py build/records --data ../build/data --model ../build/example.fad
python3 measure.py build/records --summary-only
```
