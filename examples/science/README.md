# F++ 科學運算實例

[標準庫的線性代數](../../compiler/fxx/stdlib/linalg.fplus) · [傅立葉變換](../../compiler/fxx/stdlib/fourier.fplus) · [M5 實測資料](../../benchmarks/results/science/quiet/summary.csv) · [試驗紀錄](../../compiler/fxx/results/v14/science.log)

從 F++ 原始碼包根目錄執行。預設只需 zsh 和 GNU Fortran。輸出路徑必須是新檔。

```sh
./fpp test examples/science
./fpp run examples/science/main.fplus --cpu -- 31 2048 0.015625 wave.csv
./fpp run examples/science/main.fplus --llvm
```

## 一根兩端固定的弦

單位長、波速為 1 的弦從第一個正弦振型開始，初速度為零。用三對角稀疏矩陣代表空間二階差分，Velocity Verlet 積分後用 FFT 找主峰。命令列前三個參數是內點數 n、樣本數、時間間隔 dt。程式要求 n ≥ 3、樣本數 ≥ 8，且 0 < dt < 1/(n+1)。第四個參數可選，無表頭 CSV 依序寫入時間、中間內點位移、空間離散模型的解析位移、能量相對變化。

預設 31 個內點、dt = 1/64，離散基頻約 0.4997992266 Hz。2048 個樣本的頻率間距為 0.03125 Hz，主峰落在 0.5 Hz。最大相對能量變化約 0.000602。這是測試數值積分的線性模型。時間誤差以相同空間網格的解析解計算，[測試](test_wave.fplus)在相同 16 秒的窗口中將 dt 連續減半，確認誤差接近二階收斂。

## 徑向氫原子的兩個能階

```sh
./fpp run examples/science/hydrogen_dense.fplus --std=m1 -- 400
./fpp run examples/science/hydrogen_pair.fplus --std=m1 --cache -- 400
```

兩個範例都用原子單位，求解 0 到 40 bohr 的徑向方程，兩端採用零邊界。第一個範例求 1s，第二個另求 2s，並在反迭代時投影掉 1s 分量。請把內點數設在 100 至 1,024 之間。`solve_dense` 每次都消去整個矩陣，適合在此量測編譯與求解成本。單求 1s 能量也可用[三對角二分法](../../conformance/m1/feedback/hydrogen.fplus)。

雙能階版本會檢查兩個態的節點數、殘差、歸一化與正交性。第一、二行為 1s 的網格、能量與測量，第三、四行為 2s 的能量、殘差、迭代次數、歸一化與測量。最後一行依序為兩態內積、對取樣解析波形的兩個絕對重疊和能隙。解析波形僅用於檢核，數值能量來自離散算子。詳見[重建案例與計時規則](../../conformance/m1/feedback/README.md)。

## 可在其他 F++ 專案直接匯入

```python
from fourier import fft, ifft, fourier, fourier_plan
from linalg import solve_cg, poisson1d, solve_dense

n = int_arg(1,127)
model = poisson1d(n)
result = solve_cg(model, f64(ones(n)), f64(1e-10), 3*n)
assert result.ok
print("steps", result.steps, "residual", result.residual)
z = f64(ones(n,2))
plan = fourier_plan(n,0)
spectrum = fourier(plan,z)
assert max(abs(ifft(spectrum)-z)) < f64(1e-10)
```

- 複數表示為 n × 2 的 FP64 張量，第一欄是實部。正變換使用負號，逆變換除以 n。二次冪走 radix-2，其餘長度用 Bluestein，工作區取不小於 2n−1 的最小二次冪。`fourier_plan(n,0)` 可以重用旋轉因子和頻譜，反變換用 1。`fft_radix2` 是接受資料和預先計算之根表的低階操作。
- `solve_dense` 使用部分選主元消去，遇到非方陣、非有限輸入及相對於矩陣尺度太小的主元會回傳失敗。沒有估計完整條件數。`solve_cg` 要求對稱正定矩陣，會檢查 CSR 格式、曲率、迭代上限，並以原始系統重算殘差。這些檢查無法取代正定性證明。
- CSR 行首和欄號皆從 0 起算，最後一個行首是非零元素個數。`csr_mv64(ptr,col,values,x)` 逐一檢查位置，允許重複欄號及空列。張量仍須非空。`multiply_rows` 是獨立的 F++ 逐列對照。

## M5 測量

```sh
python3 examples/science/compare.py /tmp/fpp-science-new --fpp ./fpp --runs 10 --repeat 6
```

比較腳本使用 NumPy 及 SciPy，F++ 的應用和計算不需要 Python。每輪各啟動一個 GNU 和 LLVM 程序，SciPy 在同一個 Python 程序作十次配對量測。固定種子的輸入先存成可往返 binary64 的十進位資料。計時含回傳及必要配置，不含讀檔、寫檔、程序啟動和首輪暖機。使用者可重用的 FFT 準備時間[另表記錄](../../benchmarks/results/science/quiet/plans.csv)。SciPy 單執行緒執行 FFT、CSR、CG、LAPACK 求解及以 Python 逐步調度數值核心的弦振動。最後一項的時間含 Python 每步迭代開銷。

| 工作 | GNU µs | LLVM µs | SciPy µs | 與 SciPy 最大絕對差 |
|---|---:|---:|---:|---:|
| 1024 點複數 FFT | 4.55 | 5.15 | 4.12 | 7.11 × 10⁻¹⁴ |
| 1009 點複數 FFT | 25.66 | 34.97 | 16.74 | 9.95 × 10⁻¹⁴ |
| 4095 階稀疏乘向量 | 10.06 | 10.46 | 5.55 | 0 |
| 127 階共軛梯度 | 120.61 | 193.28 | 772.85 | 3.20 × 10⁻¹³ |
| 80 階一般線性系統 | 106.61 | 212.71 | 44.47 | 2.78 × 10⁻¹⁷ |
| 31 內點、2048 步振動 | 992.97 | 2321.44 | 8067.96 | 5.55 × 10⁻¹⁶ |

中位數取自[第二輪](../../benchmarks/results/science/quiet/raw.csv)。[第一輪](../../benchmarks/results/science/raw.csv)保留當時同時檢查工具環境造成干擾的樣本。每一輪中，兩條 F++ 後端的 CSV 重讀為 FP64 後得到完全相同的陣列雜湊。這六個工作沒有涵蓋所有精度、規模或原生函式庫，還不足以宣稱 B03 全面達標。
