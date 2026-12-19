> **1.4 開發預覽版**　以下保留 1.3 操作紀錄。新版請看[語法與相容性](compiler/fxx/LANGUAGE.zh-TW.md)和[實測及驗收結果](docs/FPlusPlus_General_Language_Review.md)。

# 用 F++ 1.3 完成一個數值專案

## 從 CSV 到可執行檔

以下從套件根目錄開始。範例完全離線，資料是八筆人造觀測值。

```sh
cd examples/regression
../../fpp test
../../fpp run -- 4.5
../../fpp build
./build/main 9
./build/main 4.5 predictions.csv
```

程式對八筆資料擬合直線，斜率約 2、截距約 1，均方根誤差約 0.1。查詢 9 會得到約 19，也會提示已超出資料範圍。第二個參數可指定一個新檔名，儲存八筆訓練資料的擬合值。程式拒絕覆蓋現有 CSV。

[main.fplus](examples/regression/main.fplus) 讀取資料、呼叫 [fit.fplus](examples/regression/fit.fplus)，再用 [test_fit.fplus](examples/regression/test_fit.fplus) 驗證已知直線。想改資料，可先複製整個範例目錄。改變列數時要一併調整 csv64 及切片的固定尺寸，再重新編譯。只換同形資料可沿用原先的執行檔。

## 寫程式

```python
from stats import center
x = [1, 2, 3, 4, 5]
y = center(x)
assert sum(y) == 0
limit = arg(1, 1.0)
i = 0
count = 0
while i < len(y):
    if abs(y[i]) > limit:
        count = count + 1
    i = i + 1
print("Count", count)
```

存成 count.fplus，執行 `./fpp count.fplus` 會得到 2，執行 `./fpp count.fplus -- 0` 會得到 4。縮排使用四個空白，名稱區分大小寫。以下為 1.3 新增的重點。

|語法|行為|
|---|---|
|`from stats import center, mse`|先找入口程式旁的 stats.fplus，再找內建 stdlib。只匯入列出的函式，模組頂層僅允許 def 與其他匯入。拒絕循環與重複名稱。|
|`arg(1)`、`arg(1, 4.5)`、`argc()`|從 1 起算的執行參數，必填、帶預設值或參數數量。數字參數讀成 FP64。|
|`if`、`elif`、`else`|執行期單一數值條件，非零為真。分支後使用的新變數必須兩邊都有定義，合併時形狀必須相同。|
|`== != < <= > >=`|結果為 1 或 0，支援同形陣列及標量廣播。不要用連鎖比較。|
|`and`、`or`、`not`|標量條件，具短路行為。先算 not，再算 and，最後算 or。|
|`while i < n:`|執行期重複，先定義跨次使用的變數。迴圈內須自行更新終止條件。無 break、continue 或迴圈內 return。|
|`for i in range(6, 0, -2):`|編譯期展開 6、4、2。可給一到三個整數常數，最多 256 次。|
|`x[i]`、`table[i,j]`|索引從 0 起算，可用執行期數值，須為非負整數且在範圍內。|
|`x[1:4]`|一維固定範圍切片，包含左端、排除右端。兩端都要指定，暫不支援空切片、負索引及變動步長。|
|`print("label", value)`|可輸出文字常值與多個數字，陣列須放最後一項。單雙引號皆可，連寫兩個相同引號表示引號本身。|
|`assert x == y`|失敗時以非零狀態結束。陣列要求每個元素都滿足。近似數值可用 `assert abs(x-y) < 1e-5`。|

比較 [流程控制](compiler/fxx/samples/full/control.fplus) 和 [執行期矩陣掃描](compiler/fxx/samples/full/scan.fplus)。在 while 中，原本僅為整數常數的迴圈變數會轉成 FP64 暫存。大型固定資料可直接用向量表達式。分支與迴圈保守保留中間陣列，以免釋放仍要使用的資料，記憶體需求可能高於純運算圖。

## CSV 與命令列

```python
from stats import center
table = csv64(1, 3, 2)
print("Mean", mean(table))
save_csv(2, center(table))
```

```sh
./fpp compiler/fxx/samples/full/data.fplus -- compiler/fxx/samples/full/data.csv centered.csv
```

csv 讀 FP32，csv64 讀 FP64。第一項可用引號路徑或命令列參數序號，另兩項是固定列、欄數。檔名以執行時的工作目錄為準。資料為逗號分隔、無標題、無引號的有限十進位數字，支援科學記號，禁止缺欄、空欄和非數字。每行最多 65,535 位元組。儲存只支援一維或二維，向量每列一項，每列最多 2,520 欄。

## 互動模式

執行 `./fpp repl`，可逐行輸入以下內容。函式或區塊以空白行結束。

```text
x = [3, 4]
norm(x)
from nn import silu
silu(x)
:list
:undo
:reset
:q
```

每次提交都由本機編譯器產生 CPU 程式並執行，保留成功的單行指派、匯入與函式定義。這些敘述會重播，從檔案讀取的值可能隨檔案改變。頂層控制區塊和輸出只執行當次。互動模式適合小型計算，較長程式請使用檔案與 fpp build。

## 後端界線

上述執行期功能用於一般程式，CPU 模式可配合 --llvm。auto 可把支援的逐元素子運算送到 GPU。kernel、object、ir 和 adaptive 是固定運算圖的編譯入口，不接受有副作用的控制流程和檔案讀寫。函式於呼叫時展開，未使用函式本體不會完整檢查。沒有動態形狀、字串變數、遞迴、類別、例外或 Python 互通。執行程式會讀寫本機檔案，請只執行可信來源。
