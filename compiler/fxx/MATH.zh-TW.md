# F++ 1.3 數值函式

```python
from stats import center, mse
from nn import silu

a = [[1, 2, 3], [4, 5, 6]]
print(transpose(a))
print(center([1, 2, 3]))
print(mse([1, 2], [1, 4]))
print(silu([-1, 0, 1]))
print(softmax([[1000, 1000], [0, 0]]))
```

上例將 2 × 3 矩陣轉成 3 × 2。中心化後是 −1、0、1，均方誤差為 2。最後兩列的 softmax 分別是 0.5、0.5。

## 內建運算

| 寫法 | 輸入與結果 |
|---|---|
| `rank(x)`、`len(x)`、`dim(x, axis)` | 維度數、第一軸長度、指定軸長度。軸從 0 開始，必須是編譯時整數。標量只有 rank，值為 0。 |
| `size(x)`、`flatten(x)` | 全部元素的數量。flatten 把陣列沿最後一軸連續的儲存順序排成向量。 |
| `transpose(x)` | 交換矩陣的兩軸。三維張量保留第一軸，交換最後兩軸。 |
| `sin`、`cos`、`tan`、`asin`、`acos`、`atan` | 逐元素三角與反三角函式，角度單位為弧度。 |
| `atan2(y, x)`、`hypot(x, y)` | 逐元素計算含象限反正切或直角三角形斜邊長度。 |
| `sinh`、`cosh`、`tanh`、`erf` | 逐元素雙曲函式與誤差函式。 |
| `log(x)`、`log10(x)` | 自然對數及常用對數，請使用正數輸入。 |
| `min(x)`、`max(x)` | 陣列整體的最小值或最大值。兩個引數的 `min(x, y)`、`max(x, y)` 則對應位置逐一比較。 |
| `argmin(x)`、`argmax(x)` | 將陣列攤平後，第一個極值的零起算位置。回傳 FP64 數值，無法當作編譯期的維度常數。 |
| `norm(x)` | 所有元素平方和的平方根。矩陣採 Frobenius 範數。 |
| `variance(x)`、`stddev(x)` | 全陣列的母體變異數及母體標準差，分母是元素數 N。 |
| `sigmoid(x)` | 對標量或陣列逐一計算，僅對 −abs(x) 取指數，降低溢位風險。 |
| `softmax(x)`、`log_softmax(x)` | 對最後一軸分組，先扣除各組最大值。log_softmax 直接計算對數結果，避免對下溢到零的機率取對數。 |

二元逐元素函式接受同形陣列或標量廣播。新統計函式先以二的整數次方縮放，再以 FP64 計算中間值，完成後回到輸入精度。這能減少中間步驟上溢，但不能保證結果一定在輸出精度的有限範圍內。測試使用有限且符合函式定義域的資料。

## 隨附的 F++ 模組

- [stats](stdlib/stats.fplus) 包含 `center(x)`、`zscore(x)`、`mse(y, t)`、`mae(y, t)`、`rmse(y, t)`。zscore 的分母最低為 1e-20，常數向量輸出零。
- [nn](stdlib/nn.fplus) 包含 `silu(x)`、`gelu(x)`、`leaky_relu(x, slope)` 和 `softplus(x)`。GELU 使用 erf 的定義。softplus 使用非正指數避免大正數溢位，極小的正結果可能捨入至零。

## 執行與檢驗

較複雜的歸約、轉置與穩定化步驟使用 CPU。可支援的 FP32 逐元素三角、對數、極值等運算仍可交給 Metal。erf 和 hypot 保留在 CPU。未涵蓋的直接 LLVM 運算請使用一般程式編譯或 object 的自動選擇。不同後端的超越函式可能有末位差異。

在專案根目錄執行以下命令。第二行需要 Apple Silicon、Flang 與 Metal 工具鏈。

```sh
./compiler/fxx/tests/v13/math/run.sh
./compiler/fxx/tests/v13/math/run.sh --m5
```

[測試腳本](tests/v13/math/run.sh) 核對 67 個數值與 21 個模組輸出，另拒絕 11 個錯誤表達式。M5 模式加測 Flang／LLVM 及 21 個 GPU 比對值。每個輸出允許的絕對差為參考值絕對值的 2e-6 倍加 1e-37。這些比較採數值容差，不代表超越函式達到逐位元相同。
