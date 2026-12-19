# Native report tools on Apple M5

[Raw observations](reports.json) · [Rebuild the numerical tables](../../../conformance/m1/native/reports.sh) · [Byte and format tests](../../../conformance/m1/native/verify.sh)

Using an Apple M5 on macOS 27.2.1, GNU Fortran 16.2 and the [previous tools](https://github.com/bally65/FPlusPlus/tree/4f15ccfb16baae659477518254bb6fa694d342c9), compare one execution per process. Build the F++ command once with `--cpu --deny-unsafe --std=m1`. Every run checks the complete stdout and the produced reports. The chart command itself compares the SVG byte for byte with the original. The page program writes a link list as well as the dashboard. Its publishing shell wrapper is outside the timer.

| Program | Python ms | Native ms | Median paired speed ratio | Native build ms |
|---|---:|---:|---:|---:|
| [M5 timing summary](../../summarize.fplus) | 22.568 | 6.894 | 3.288× | 940 |
| [Language comparison](../../language/summarize.fplus) | 30.273 | 23.770 | 1.267× | 1,682 |
| [Matrix comparison](../../matrix/summarize.fplus) | 37.916 | 30.982 | 1.241× | 1,929 |
| [XOR comparison](../../xor/summarize.fplus) | 22.851 | 8.002 | 2.846× | 1,188 |
| [Three-host chart](../../../tools/report/m1_chart.fplus) | 19.135 | 4.057 | 4.709× | 1,718 |
| [48-entry dashboard](../../../tools/report/build.fplus) | 19.732 | 4.106 | 4.778× | 1,082 |

Measurements include process startup and file access. The first pair is a recorded warm-up. The next 15 pairs use a randomized order with seed 349291. For each tool all 15 native executions were faster. Ratios use the median of the 15 individual Python/F++ time ratios. The separate one-time build used an already available host compiler. A single run that has to compile first is slower than invoking the Python script. A shell wrapper, cache validation and full compiler startup also have costs.

The inputs are the first M5 result set, `language/series12`, the full `matrix` set, `xor/guarded`, the three M1 matrix rounds and the historical review TSV. The local matrix run also read 160 original process logs. Their memory values matched the published table. The offline script separately checks ten language sets, three XOR sets and the numerical columns for two matrix runs. Private machine logs are not required for that replay.

## 中文摘要

六支工具各測 15 組，重跑每次都建立新程序，含讀寫檔案。比對終端文字與成品後，90 組都相同。倍數不包含首次編譯或通用啟動器的額外時間。若只跑一次，首次編譯需另花約 0.94 至 1.93 秒。報告生成效能無法外推到一般語言、張量核心或裝置推論。
