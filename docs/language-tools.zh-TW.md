# F++ 開發版的函式、模組和工具

[基本語法](../compiler/fxx/LANGUAGE.zh-TW.md) · [測試](../compiler/fxx/tests/v14) · [系統介面](../examples/interop/README.md) · [原始門檻與差距](FPlusPlus_General_Language_Review.md)

[逐行除錯與分析](editor.zh-TW.md) · [套件](../examples/local_packages/README.md) · [自舉](../compiler/fxx/tools/bootstrap/README.md)

## 用同一份程式處理不同型別

```python
interface HasPrice:
    price: f64

struct Item:
    price: f64
    name: str

def subtotal[T: HasPrice](item: T, count: i64) -> f64:
    return item.price * f64(count)

def square[T: Number](x: T) -> T:
    return x*x

assert subtotal(Item(20,"apple"),3)==60
assert square(u16(7))==49
assert square(f64(1.5))==2.25
```

介面以欄位名稱與型別核對，不要求繼承。實際結構可有額外欄位。可用 `Any`、`Number`、`Real`、`Integer`、`Text`，或自行宣告介面。支援多個型別參數、`list[T]`、`tensor[T,2]` 和遞迴。每個型別參數需出現在輸入，相同參數需推導出相同型別。未指定型別的整數常數在泛型推導中視為 i64。

同一個宣告遇到同型別、精度及秩，會重用已產生的原生函式。[測試](../compiler/fxx/tests/v14/generic_check.py)檢查 512 次呼叫僅產生一份實作。`check` 會用代表型別檢查沒有呼叫的具名泛型，使用時再次依具體型別檢查。代表型別無法證明所有未來的實例都有效。舊式未標型別函式仍依呼叫展開。`check` 也會在獨立的分析程序中為未呼叫的函式試用代表型別。

## 函式值與閉包

```python
def add(a: i64, b: i64) -> i64:
    return a+b

def apply_twice(f: closure[i64,i64,i64], x: i64) -> i64:
    return f(f(x))

inc = bind(add, i64(1))
assert apply_twice(inc, i64(20))==22
```

`fn[A,B,R]` 表示兩個參數和一個回傳值。`fn[R]` 沒有參數。`closure[E,A,R]` 把第一個參數 E 的值存起來，呼叫時只要給 A。環境可以是結構、文字、張量或容器，捕捉後修改原來變數不影響已存的值。閉包擷取值需要複製空間。函式值需有具體的型別簽章。可將函式當參數、存為欄位、從函式回傳。[完整範例](../compiler/fxx/tests/v14/callable.fplus)

## 失敗時如何回傳

```python
def reciprocal(x: f64) -> Result[f64]:
    if x==0:
        return err("zero divisor")
    return ok(1/x)

def twice(x: f64) -> Result[f64]:
    value = try(reciprocal(x))
    return ok(value*2)

answer = twice(0)
assert not answer.ok
print(answer.error)
```

`try` 遇到失敗就將訊息傳回上一層，外層成功值的型別可不同。讀取失敗結果的 `.value` 會停止並列出呼叫堆疊。`defer cleanup(resource)` 在有型別函式的最外層登記直接呼叫，立即保存參數值，依後進先出順序在正常回傳、提前回傳及 `try` 傳遞錯誤時執行。清理函式的回傳值會被捨棄。需檢查清理結果時請直接呼叫。斷言、溢位等會終止程序的錯誤和作業系統強制中止都不會展開清理。[清理順序測試](../compiler/fxx/tests/v14/results.fplus) · [錯誤堆疊](../compiler/fxx/results/v14/features.log)

## 整數和界線

四種無號整數 `u8`、`u16`、`u32`、`u64` 可用在純量、靜態陣列、串列、字典值、結構與泛型。`u64(18446744073709551615)` 保留所有位元。加減乘和窄化會檢查溢位。位移量必須介於 0 和位寬減一。左移丟棄超出寬度的位元，右移補零。`sum` 對無號陣列使用受檢查的 u64。混用有號和無號整數時先轉型。GNU 和 Flang 以 128 位元有號整數作為無號數的內部儲存，會增加記憶體與計算成本，尤其是 64 位元除法。這些型別不直接匯出為 C 的同寬無號數。

| 編譯環境變數 | 預設值 | 可設上限 |
|---|---:|---:|
| `FPP_MAX_PARAMS` | 128 | 2048 |
| `FPP_MAX_FIELDS` | 256 | 8192 |
| `FPP_MAX_IDENTIFIER` | 255 | 512 |
| `FPP_MAX_POWER` | 16 | 4096 |
| `FPP_MAX_SPECIALIZATIONS` | 128 | 4096 |
| `FPP_MAX_NESTING` | 128 | 256 |

上限是前端保護條件，主機工具鏈、記憶體和作業系統仍會影響實際可用規模。冪次採固定次數依序乘，會增加圖節點數。[邊界測試](../compiler/fxx/results/v14/budgets.log)

## 分離編譯

```sh
./fpp run compiler/fxx/tests/v14/generic.fplus --incremental --stats
./fpp build examples/science/main.fplus --lto --stats -o wave
./wave
```

模組可用 `import foo as bar`，也可用 `from foo import f as g`。GNU 主機的 `--incremental` 把共用介面、各檔案內有型別的程序及入口分開編譯。`--lto` 加上連結期最佳化。共用介面改變時會重建相依物件。前端依舊重新讀取與檢查程式。快取涵蓋工具鏈識別、模式、程式內容、公開介面與連結輸入，重用前檢查雜湊。請將 `FPLUS_BUILD_DIR` 放在自己控制的目錄。升級工具鏈、系統函式庫或更換編譯環境時可切換全新的目錄。

[同一個三檔專案十輪測量](../compiler/fxx/results/v14/modules.csv)，單位為毫秒。冷建置已先編好編譯器本身。單檔修改重編一個單元、其餘三個直接重用。改公開介面時重建四個單元。首輪另檢查損壞快取及並行讀取。

| 模式 | 模組快取全空 | 未修改 | 修改一個函式 | 執行檔位元組 |
|---|---:|---:|---:|---:|
| 增量 | 393.60 | 109.05 | 160.72 | 36,520 |
| 增量與 LTO | 552.33 | 109.88 | 313.74 | 36,568 |

## 互動模式

執行 `./fpp repl`。`:vars` 顯示變數，`:type a+1` 只檢查型別，`:time` 切換計時，`:undo` 回到上一份成功狀態。外部檔案寫入不會隨回復撤銷。`:reset` 清除狀態，`:quit` 離開。

早期預覽版已能直接執行常見純量、文字、字典和串列。其他程式仍編譯執行，不會重播先前的檔案操作。設定 `FPP_REPL_ENGINE=native` 可強制使用編譯路徑。[十個工作階段](../compiler/fxx/results/v14/interactive.csv)共 190 個檢查點，簡單算式中位數約 14 毫秒，原生結構讀取約 450 毫秒，建立新張量並讀取約 772 毫秒。[兩種模式輸出比對](../compiler/fxx/results/v14/repl_compare.log)

## 第七份預覽版的檢查與互動速度

- `fpp check` 檢查有型別函式與舊式模板，包括沒有呼叫的函式和明確回傳後的敘述。沒有輸入型別時，試用純量、常見張量秩、整數、文字、容器與可用結構，找到一組能通過的代表型別才接受。遇到更特殊的輸入組合，可在一個有型別的例子裡明確呼叫模板。分析不會執行使用者程式。`--used-only` 可跳過未使用的舊式模板。這不是所有型別組合的證明。[檢查紀錄](../compiler/fxx/results/v14/unused.log)
- `print` 現可用於一般函式。執行外層輸出前先按順序求出引數。巢狀輸出在外層整行之前完成。`export` 仍只適用於核心最外層。[測試紀錄](../compiler/fxx/results/ai/printing.log)
- 在 `fpp repl` 輸入 `:engine` 查詢執行方式。`:engine auto` 會先檢查能否直接執行，不能時再原生編譯。`:engine direct` 拒絕尚未支援的操作。`:engine native` 強制使用原生路徑。`:history` 顯示每個已提交操作的首行。`:undo` 還原上一份快照，但不能撤銷已完成的檔案寫入。這三種方式能在同一工作階段切換。
- 新版直接執行支援張量、結構與集合。另有 [61 行陣列和結構](../compiler/fxx/results/v14/arrays.log)及 [48 行數值和文字](../compiler/fxx/results/v14/basic.log)輸出逐位元組比對。未直接支援的函式呼叫或控制流仍交由 GNU Fortran 執行。`--symbols NEW.dwarf` 可在 macOS 非增量建置時建立獨立 DWARF 檔。

以下單位為毫秒，每組取 10 次工作階段的中位數。兩輪新版都在計時前準備好編譯器。準備編譯器、第一次匯入與已保存狀態的查詢成本不同。

| 工作 | [改動前](../compiler/fxx/results/v14/interactive.csv) | [新版第一輪](../compiler/fxx/results/v14/interactive7.csv) | [新版第二輪](../compiler/fxx/results/v14/interactive7-quiet.csv) |
|---|---:|---:|---:|
| 簡單算式 | 14.08 | 6.10 | 9.99 |
| 建立及讀取四維張量 | 772.39 | 11.15 | 9.24 |
| 讀取已存在的結構 | 449.69 | 8.25 | 12.73 |
| 匯入 JSON、解析和讀值 | 1,870.04 | 976.97 | 911.98 |
