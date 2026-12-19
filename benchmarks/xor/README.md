# 把 XOR 結構帶進矩陣乘法

[回到驗收表](../../docs/FPlusPlus_General_Language_Review.md) · [M5 全部時間](../results/xor/panel16/raw.csv) · [摘要](../results/xor/panel16/summary.csv) · [英文方法](#method)

## 判斷輸入能否加速

若左矩陣 `A` 的邊長 `n` 是 2 的冪，且 `A[i,j] = a[i XOR j]`，只要給出第一列 `a` 就能重建整張矩陣。對右矩陣 `B` 沒有這種限制。每個欄向量相當於在二元向量空間上和 `a` 做卷積。使用自然順序、未正規化的 Walsh–Hadamard 變換 `H`，每欄的輸出是 `H((Ha) * (Hb))/n`。因此每欄只需 O(n log n) 次運算。

[OpenAI Math 第 379.06 篇的局部算法](https://github.com/openai/math/blob/d8a83e95f2784780115951f4e26343f0de305676/preprints/The-matrix-multiplication-exponent-is-nine-fourths-November-24-2026/build/assembly.tex#L221-L251)用 Walsh 變換計算 XOR 自相關，選擇混合矩陣。這裡把同一個恆等式應用到結構化乘法。這項測試沒有實現通用稠密矩陣的 9/4 漸近指數。[一般矩陣的測試](../matrix/README.md)另列。

```python
a = f64([1,2,3,4])
b = f64([[1,2],[3,4],[5,6],[7,8]])
dense = f64([[1,2,3,4],[2,1,4,3],[3,4,1,2],[4,3,2,1]])
assert xor_exact_ok64(dense,b)
assert xor_matmul64(a,b) == dense@b
assert xor_or_ordered64(dense,b) == dense@b
assert walsh64(walsh64(a)) == 4*a
```

- 已有第一列且允許捨入差異時，可使用 `xor_matmul64(a,b)`。它接受向量或矩陣形式的右側，會產出完整結果。
- 已有完整矩陣且需要和預設 `@` 相同的結果時，可使用 `xor_or_ordered64(A,B)`。它只接受兩張 FP64 矩陣，檢查失敗時走有序累加。`xor_exact_ok64(A,B)` 只回傳檢查結果。這兩個函式都會讀取資料，每次呼叫都要計入掃描成本。
- 一般矩陣仍用 `@`。預設路徑沒有自動套用變換。C ABI 可匯出 `walsh64`、`xor_matmul64`、`xor_or_ordered64` 的固定形狀核心。

## 精確性條件

[檢查程式](../../compiler/fxx/src/runtime/xor_guard.inc)先驗證每個位置符合生成規則，並檢查兩側的最小二進位格距與最高位。設輸入均為 2^l 的整數倍且絕對值小於 2^h，格點寬度為 h−l。令 d = log₂(n)。兩次正向變換加上一次未正規化的逆變換，最多增加 3d 位。兩端寬度合計再加 3d 必須不超過 53 位。另檢查每步的指數範圍，拒絕負零、次正規數與非有限值。採 IEEE binary64、最近偶數捨入，保留運算順序和有號零，禁止 fast-math。保守檢查可能拒絕本來可精確表示的輸入。

[獨立測試](../../compiler/fxx/tests/v14/xor_guard.py)以 Python 的逐項 FP64 和分數運算分別核對。GNU、偵錯版、LLVM 各驗 144 組輸入，10,584 個值與有序累加逐位相同，其中 7,070 個通過精確性檢查的值亦等於精確分數。[紀錄](../../compiler/fxx/results/v14/xor_guard.log)

## Apple M5，FP64，十次獨立執行

數字是逐次「Accelerate 時間除以本方法時間」的中位數。右欄列出十次最小值到最大值。以完整 A 開始時，實際時間包含檢查、配置工作區、讀寫 B 與輸出。小矩陣與窄右側可能不划算。

| n × 右側欄數 | 直接使用生成列 GNU | 檢查完整 A 結構後 GNU | 再核對 A、B 精度後 GNU | 含精度檢查範圍 |
|---|---:|---:|---:|---:|
| 32 × 32 | 0.41× | 0.28× | 0.18× | 0.18～0.20× |
| 64 × 64 | 0.37× | 0.29× | 0.18× | 0.16～0.19× |
| 128 × 128 | 0.49× | 0.39× | 0.27× | 0.25～0.28× |
| 256 × 256 | 0.96× | 0.77× | 0.54× | 0.51～0.56× |
| 512 × 512 | 1.56× | 1.31× | 0.97× | 0.73～0.99× |
| 1024 × 1024 | 2.20× | 1.98× | 1.54× | 1.21～1.88× |
| 2048 × 2048 | 3.01× | 2.75× | 2.25× | 1.91～2.48× |
| 4096 × 4096 | 5.61× | 5.10× | 4.40× | 3.86～4.57× |
| 4096 × 31 | 11.59× | 0.86× | 0.83× | 0.75～0.91× |
| 4096 × 1 | 153.02× | 0.40× | 0.40× | 0.39～0.43× |

[最初的 32 欄分塊](../results/xor/summary.csv) · [加入精度條件](../results/xor/guarded/summary.csv) · [三層合併與 16 欄分塊](../results/xor/panel16/summary.csv)。同機調校採 8、16、32、64、128 欄的先導試驗。調校後完整重測，2048 階仍有一輪低於 2 倍。4096 階對一般小數只檢查結構時，最大絕對差約 7.25 × 10⁻¹³。沒有對任意資料宣稱逐位相同。

## Method

The [driver](compare.f90) compares a compiled F++ kernel to Apple Accelerate DGEMM or DGEMV using the same FP64 matrices. Accelerate uses its system thread policy by default. Each process uses one seed. The first family consists of integers from −127 to 127 divided by 128. The second uses a non-dyadic generating formula rounded to binary64. Each method is warmed up and then called in a repeated block. Only the first family is used for speed ratios. All output values are compared before and after timing. The raw data retain both families. The conservative dispatch is measured on eligible inputs only. Noneligible inputs are compared to ordered products in the independent guard tests.

```sh
./benchmarks/xor/run.sh /tmp/fpp-new-xor
python3 compiler/fxx/tests/v14/xor_guard.py
```

Requires GNU Fortran, Flang, LLVM including llvm-objcopy, Accelerate and Python 3 for report generation. The transform is implemented in [Fortran](../../compiler/fxx/src/runtime/walsh_kernel.inc). No vendor linear algebra is used by the F++ kernel.
