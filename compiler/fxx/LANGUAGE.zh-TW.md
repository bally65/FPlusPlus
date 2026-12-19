# F++ 1.4 開發預覽版語言指南

[English](LANGUAGE.md) · [首頁](../../README.zh-TW.md) · [逐項驗收](../../docs/FPlusPlus_General_Language_Review.md) · [測試案例](tests/v14)

這一版用 Fortran 實作語法分析、型別與形狀檢查、原生程式產生器和標準執行期。程式存成 UTF-8 的 `.fplus` 檔，縮排四個空白，名稱區分大小寫。`#` 開始註解。

```python
def gcd(a: i64, b: i64) -> i64:
    if b == 0:
        return a
    return gcd(b, a % b)

counts = dict[str, i64]()
for letter in "台灣🙂台灣":
    if has(counts, letter):
        counts[letter] = counts[letter] + 1
    else:
        counts[letter] = 1
assert counts["台"] == 2
print("最大公因數", gcd(54, 24))
```

[泛型、介面、閉包、錯誤回傳、無號整數和互動指令](../../docs/language-tools.zh-TW.md) · [原生函式庫](../../examples/interop/README.md) · [部署](../../docs/platforms.zh-TW.md)

## M1 實驗性功能

`--std=m1` 選用[實驗性 CPU 規格](../../spec/m1/LANGUAGE.md)。`--std=1.4` 維持預覽版的預設行為。只需要跨後端文字比對時可以加 `--stable-output`。`--borrow-check` 會啟用 `--system` 並檢查受支援的原生儲存型別，適用範圍見[借用契約](../../conformance/m1/borrow/README.md)。

`solve_dense` 回傳的 `Solve` 要先看 `.ok`，成功後取 `.x`。另外可查 `.residual`、`.steps`、`.message`。拼錯欄位時會列出可用成員。`int_arg` 回傳 i64，迴圈索引要和定寬整數比較時可用 `for i: i64 in range(n)`。

M1 的實數張量可使用零維、零長度軸、負索引與空切片。`reshape` 可用一個 `-1` 推算唯一可行的維度。新[陣列模組](stdlib/layout.fplus)可重複套用行優先順序的索引表，`apply64` 在讀取資料前會檢查來源位置。詳見[調軸與堆疊範例](../../conformance/m1/arrays/layout_contract.fplus)。

`security` 透過 `--services` 使用 OpenSSL。`secure_random(n)` 會回傳 `Result`。`equal_bytes(a,b)` 會先比較長度，再交給函式庫比較等長資料。它使用一般記憶體，沒有安全抹除、金鑰保存或整個呼叫固定時間的保證。

## 編譯與執行

在原始碼包根目錄執行。一般 CPU 程式不需要 Python。LLVM、Metal 和 Core ML 各有額外的工具需求。

```sh
./fpp --version
./fpp check compiler/fxx/stdlib/json.fplus
./fpp run examples/json_inspect.fplus --cpu -- examples/profile.json
./fpp run compiler/fxx/tests/v14/recursive.fplus --debug
./fpp build examples/json_inspect.fplus --cpu --stats --cache -o inspect
./inspect examples/profile.json
./fpp run compiler/fxx/tests/v14/tensors.fplus --llvm
```

`--debug` 使用 GNU Fortran 的 `-O0 -g -fcheck=all -ftrapv`。`--stats` 將檔案、行數、圖節點和靜態暫存陣列的總位元組數寫到標準錯誤，不含動態容器和實際尖峰。`--cache` 對 CPU 原生程式提供本機快取，使用編譯器、平台參數、產生的主機程式及建置腳本計算鍵值。每次仍會重新分析來源、讀取模組並執行程式，命中時省下後端編譯與連結。Metal 套件略過此快取。快取含可執行檔，請用自己控制的 `FPLUS_BUILD_DIR`。雜湊只能檢查一致性。工具鏈、系統函式庫或編譯環境異動時可改用新目錄。

## 型別與函式

| 語法 | 規則 |
|---|---|
| `f32(x)`、`f64(x)` | 一般小數是 FP32。`f64(-0.995)` 直接從帶正負號的小數建立 FP64。若先算出 FP32 表達式再轉型，不能恢復先前捨掉的精度。 |
| `i8`、`i16`、`i32`、`i64` | 定寬有號整數。明寫 `i64(9007199254740993)` 可精確讀取大整數。超出範圍、非有限或小數轉型會失敗。一般整數常數用於靜態尺寸，範圍為正負 2147483647。 |
| `+ - * / // %` | 定寬整數加減乘先加寬並檢查，除法 `/` 回傳 FP64，`//` 向負無窮取整，餘數與除數同號。兩個定寬整數取較寬的型別。整數與浮點相混需明確轉型。 |
| `bit_and`、`bit_or`、`bit_xor`、`bit_not`、`popcount` | 以宣告的位寬運算。`shl` 捨棄移出位元，`shr` 補零，`ashr` 延伸符號。位移量須在 0 至位寬減一之間。 |
| `isfinite`、`isnan`、`isinf`、`signbit` | 回傳數值 0 或 1。`floor`、`ceil`、`trunc`、`round` 保留浮點型別，`round` 在正中間時取遠離零的一側。 |
| `def f(x):` | 一般函式依呼叫的型別和形狀展開。直接自我遞迴且有非遞迴回傳分支時，採用純量 FP64 參數和結果。 |
| `def f(x: i64) -> i64:` | 全部參數與回傳都要標型別。一般程式會檢查有型別的函式本體，即使沒有呼叫。產生單獨的原生函式，支援直接與相互遞迴。可用純量、字串、容器、結構與列舉。請以參數傳入外部資料。 |
| `struct Span:`、`enum Kind:` | 欄位逐行縮排宣告。結構用位置參數建立，以 `obj.field` 讀取。列舉透過 `Kind.word` 選取並比較同一型別的值。見 [records.fplus](tests/v14/records.fplus)。 |
| `from module import f, Span` | 先搜尋入口檔旁，再搜尋標準庫。模組只容許宣告與匯入。循環匯入、重複名稱、錯誤參數數量會被拒絕。 |

## 控制流程

`if / elif / else` 與 `while` 使用純量條件。`not`、`and`、`or` 由高到低且短路。`for i in range(start, stop, step)` 接受一至三個參數，支援執行期界線、負步長和空範圍。上界不包含在內。執行期界線只接受可精確表示且絕對值不超過 2⁵³−1 的整數，迭代變數為 FP64。小型常數迴圈仍可展開。可能是空範圍時，若事後要用迭代變數，先在外層初始化。

若迭代值可能超出 FP64 精確整數的範圍，可在程式模式明寫 `for i: i64 in range(...)`。可接受一至三個整數引數。起、迄、步長各求值一次，定寬引數會先檢查能否轉成 i64。值為零的步長會報錯。一般情況以較寬的游標直接比較終點，只有真正進入迴圈的值才寫入 i64。若能證明所有中間值與最後一次遞增都不溢位，編譯器可保留 i64 游標。不會將整數先轉成浮點數。

```python
a=i64(9007199254740993)
b=i64(9007199254741002)
for i: i64 in range(a,b,3):
    print(i)
```

這段程式依序印出 9007199254740993、9007199254740996、9007199254740999。空範圍會保留既有變數。若迴圈後仍要使用迭代變數，請在迴圈前初始化為 `i64`。使用 `int_arg` 讀取外部整數，避免先以浮點數解析。未加註型別的 `range` 維持原有語意。參考[正負步長與極端值測試](tests/v14/range64.py)。

`break`、`continue` 作用在最近的同一函式內迴圈。函式可在迴圈內 `return`。迴圈攜帶的變數需要先初始化，形狀需保持一致。要保留精確計數，從 `i64(0)` 起算。跨分支使用的新變數必須在所有能抵達後續程式的路徑上定義。

## 文字、容器和檔案

- `str` 為 UTF-8 字串。`len(s)` 計 Unicode 碼點，`byte_len(s)` 計位元組。`s[i]`、`s[a:b:k]` 使用零起算，支援負位置與反向切片。組合字元和 emoji 序列可能含多個碼點。`bytes(s)` 取原始位元組，`str(b)` 檢查 UTF-8 後解碼。`ord`、`chr`、`hex`、`find` 另見 [測試](tests/v14/text.fplus)。
- 字面值用單引號或雙引號，連寫兩個同類引號代表字串內的一個引號。反斜線一般保留。換行可寫 `chr(10)`。`+` 串接，`*` 重複。
- `list[i64]()`、`dict[str, f64]()`、`set[str]()` 採值語意。串列元素與字典值支援四種有號整數、兩種浮點、`str` 和 `bytes`。字典與集合的鍵為 `str`。`for x in xs` 使用迭代開始時的快照，字典與集合依插入順序走訪鍵。容器複製需要時間與記憶體。
- 可用 `xs.append(x)`、`xs[i] = value`、`d[key] = value`、`s.add(key)`、`remove`、`discard`、`clear`、`reserve`、`len`、`capacity`、`has` 和 `key_at`。讀取缺少的鍵或越界時失敗。見 [容器測試](tests/v14/containers.fplus)。
- `arg(1)` 讀 FP64，`int_arg(1)` 讀有號整數，`text_arg(1)` 讀字串，第二個參數可提供預設。`argc()` 取參數個數。`read_text`、`read_bytes`、`write_text`、`write_bytes` 和 `file_exists` 存取本機檔案。寫入只建立新檔，原有檔案會保留。只執行信任的程式。
- `from json import json_parse, json_quote`。`json_parse` 回傳 `JsonDoc`，先檢查 `ok`。出錯時 `offset` 為從零起算的 UTF-8 位元組位置，`error` 是訊息。正常時 `kinds` 和 `values` 用 JSON Pointer 作鍵，數值保留原文，容器的值表示子項數量。重複鍵、未配對的代理碼與超過 256 層的輸入會被拒絕。

## 張量與核心

`ones`、`zeros`、`arange`、巢狀常值、`reshape` 使用編譯期形狀，最後一軸連續。`a[:, 1::2]`、`a[::-1]`、`a[i]` 支援省略後續軸、非單位步長和部分索引。張量切片的端點與步長是常數，結果必須非空。單點下標須為非負整數。比較及逐元素運算會從最右邊對齊維度，長度 1 可廣播。

```python
x = reshape(arange(24), 2, 1, 3, 4)
w = reshape(arange(40), 1, 2, 4, 5)
y = x @ w
assert rank(y) == 4 and size(y) == 60
assert y[1,1,2,4] == 2734
print(y[0,0,:,1::2])
```

`@` 在最後兩軸做矩陣乘法，批次軸可廣播。向量乘向量得到內積。`transpose` 只交換最後兩軸。`sum` 對定寬整數使用有溢位檢查的 i64。其他數值函式見 [數值指南](MATH.zh-TW.md)。

`kernel` 和 `object` 使用固定實數陣列的 C ABI。輸入宣告順序後接一個輸出指標，連續且不得重疊。`ir` 只適合可直接向量化的子集。遇到一般廣播或複雜運算請用 `object`。Metal 仍只執行合格的 FP32 逐元素核心。批次矩陣乘法與新語言功能目前在主機執行。`adaptive` 僅支援其原有的二維產品。

## 資源上限

| 編譯環境變數 | 預設 |
|---|---:|
| `FPP_MAX_NODES`、`FPP_MAX_STEPS` | 各 2,000,000 |
| `FPP_MAX_LINES`、`FPP_MAX_LINE_BYTES` | 1,000,000 行，每行 1,048,576 位元組 |
| `FPP_MAX_RANK`、`FPP_MAX_ELEMENTS` | 256 軸，每個張量 268,435,456 個元素 |
| `FPP_MAX_NESTING`、`FPP_MAX_RECURSION` | 解析巢狀 128 層，原生呼叫 256 層 |
| `FPP_MAX_MODULES`、`FPP_UNROLL` | 256 個來源檔，一般程式最多展開 32 次 |
| `FPP_MAX_TEXT_BYTES`、`FPP_MAX_ITEMS` | 67,108,864 位元組，16,777,216 個容器項目 |

以上是個別防護值，並不保證系統有足夠記憶體。每函式預設 128 個參數、每結構預設 256 個欄位，識別字預設 255 個 ASCII 字元，均可調整。完整差距與未測部分見[驗收報告](../../docs/FPlusPlus_General_Language_Review.md)。

## 第二份預覽版新增的功能

### 由輸入決定張量大小

```python
def project(x: tensor[f32, 2], w: tensor[f32, 2]) -> tensor[f32, 2]:
    return relu(x @ w + 0.25)

rows = int_arg(1, 3)
x = arange(rows, 4)
x[0,1] = 7
w = ones(4, 2)
y = project(x, w)
print("rows", len(y))
print(y[::-1, :])
```

當 `arange`、`ones`、`zeros` 或 `reshape` 的任一尺寸來自執行期，結果是執行期張量。`dynamic(x)` 可以把靜態實數陣列轉為同形的執行期張量。傳入 `tensor[f32,2]` 時，元素精度與秩要符合宣告，軸長可以不同。未指定變動尺寸的陣列仍走靜態特化核心。主機程式可混用不同長度的 FP32、FP64 張量，適用規則如下。

靜態實數陣列可讀取元素與切片。若要改寫單一元素，先用 `x = dynamic(f64(zeros(2)))` 初始化，再執行 `x[0] = 7`。執行期仍會檢查索引界限。直接改寫靜態陣列時，錯誤會指向左方括號。

- 執行期張量支援單一元素更新、動態步長、按軸廣播、批次乘法、轉置與歸約。[測試案例](tests/v14/dynamic.fplus)使用同一份程式處理不同大小。動態形狀的中間結果可能需要額外配置和複製。
- 數值張量的每一軸需有正整數長度，切片結果需非空。低於零的單點下標會報錯。切片的負端點依軸長換算。直接指定負步長可以反轉軸。
- `csv(path)` 和 `csv64(path)` 會先讀一次輸入以判斷形狀，再讀數值。`path` 是路徑字串或命令列參數位置，亦可加上指定的列、欄數。僅接受無標題的矩形純數字 CSV。`save_csv(path, x)` 可存向量和矩陣，不會覆寫。詳見 [CSV 測試](tests/v14/runtime_csv.fplus)。
- `monotime()` 回傳 FP64 秒數，只應取兩次呼叫之差。應該在測量前確認輸出一致，並把資料整理和檔案 I/O 列為額外成本。

### 乘法路徑

`@` 預設保留乘加順序。`strassen(a,b)`、`winograd(a,b)` 對相同精度的二維實數矩陣做一層七次乘法分解。`scaled_strassen` 和 `scaled_winograd` 先平衡相乘的內軸。這些路徑會改變加總順序，對尺度失衡的矩陣尤其要核對誤差。奇數尺寸另外處理尾端。

```sh
./fpp run examples/tensor_certificate.fplus --cpu
./fpp run compiler/fxx/tests/v14/sme_host.fplus --sme --stats
./fpp run compiler/fxx/tests/v14/seven_sme.fplus --sme
```

`--sme` 明確要求 Apple Silicon 的 SME 矩陣指令和 LLVM 工具。它會用融合乘加，可能和一般 `@` 的位元不同。直接輸入需是靜態 FP32，左側可合併前導批次，右側為共用矩陣。M、N 須是 32 的倍數，K 須是 16 的倍數。七次乘法的子矩陣也必須滿足該限制。一般程式其餘運算仍由主機計算，整份程式沒有合格乘法會報錯。不能與 `--gpu`、`--llvm`、`--cache` 或 `--debug` 混用。請看[完整測速規格](../../benchmarks/matrix/README.md)。這是機型特化的物件碼，請勿直接移至不支援 SME 的機器。

### 互動狀態

`./fpp repl` 會將成功變更的狀態暫存在私有工作階段目錄。每次仍會檢查既有來源並編譯新輸入。舊敘述的外部讀寫不重跑。失敗的運算保留之前的變數狀態。`:undo` 回復上一個狀態，`:reset` 清除狀態，`:list` 顯示已保留敘述，`:q` 離開。這些指令不能撤銷先前已寫到工作階段以外的檔案。結束後不保存工作階段。

## JSON 寫回及科學運算

`from json import json_encode` 讀入 `JsonDoc`，回傳 `JsonEncoded`，檢查 `ok` 後使用 `text`。保留數值的十進位文字、陣列次序與物件插入順序。自行建立文件時需先放根節點，依深度優先順序填入跳脫過的 JSON Pointer 及子項數。非法文件會回傳 `error`。`json_array` 接受字串列表，`json_object` 接受字串到字串的字典，都會跳脫字串。[命令列例子](../../examples/json_roundtrip.fplus)可以選擇輸出到新檔案。

`from fourier import fft, ifft, fourier_plan, fourier` 與 `from linalg import solve_dense, solve_cg` 可直接使用預設標準庫。詳細資料結構、數值條件及實驗見[科學計算](../../examples/science/README.md)。`walsh64`、`xor_matmul64`、`xor_exact_ok64` 及 `xor_or_ordered64` 的適用範圍見[結構化乘法](../../benchmarks/xor/README.md)。主機 CPU 模式碰到正弦及餘弦時，會避免將這一對合併成捨入不同的計算，動態張量前四個秩的單點存取直接產生逐軸檢查。唯讀參數可共用記憶體，能修改的參數保留副本。

## 選用系統模組

`--system` 連入作業系統的執行緒、配置器、檔案與 IPC 介面。`--services` 包含這些功能和常用的 TLS、資料庫函式庫。詳見[系統文件](../../docs/runtime.md)。`unsafe_bytes(p,n)` 會立即複製 n 位元組。呼叫者必須保證原指標在複製時有效，不能對不可信位址使用。

## 低精度與自動微分

支援 `pack_f16`、`pack_bf16`、`pack_f32` 與對應的 `unpack_` 函式。`quantize_i4` 和 `quantize_i8` 按最後一軸分組。`qlinear_i4` 和 `qlinear_i8` 可直接使用封包。`--autodiff` 連入 FP32 反向計算圖，`--portable-ad` 改用 Fortran MATMUL。詳見[格式與程式範例](../../docs/ai.zh-TW.md)。

## 張量輸出與科學模組

外部函式的張量回傳型別後可加 `like 參數名`，指定同秩、同精度的張量作為形狀來源。輸入維持唯讀。外部介面在參數尾端多接收一個獨立、已清零的輸出區塊與一個 `size_t` 元素數。原生函式回傳 `int`，0 表示成功。非零會以狀態碼停止。原生指標只在這次呼叫期間有效。參考[參數範例與錯誤處理](../../examples/interop/README.md)。

對相鄰且只有一個使用者的回傳，編譯器可直接寫入呼叫端的結果張量。迴圈在讀取全部輸入後可交換該次函式的新結果。外層未變動的值、第二個使用者、延遲清理所需的快照仍保留獨立儲存。矩陣乘一欄向量時可以同時計算八列，每列保留原加總次序。

```python
import linalg as la
import banded as band

n=int_arg(1,31)
a=la.poisson1d(n)
compact=band.prepare(a)
assert compact.ok
factor=band.factor_spd(compact.value)
assert factor.ok
b=f64(ones(n))
x=band.solve(factor.value,b)
assert norm(la.multiply_csr(a,x)-b)<f64(1e-10)
print(x[n//2])
```

- 以上程式使用 `--science` 連結純 Fortran 帶狀矩陣與振動核心。`prepare` 要求每列欄號嚴格遞增且都在主對角線及相鄰兩條線內。遇到不適用的矩陣，使用 `la.multiply_csr`。`factor_spd` 只接受對稱且主元皆正的矩陣。分解後可以重複解不同右手邊。`conjugate` 會重算真實殘差，`dense` 使用分塊與部分選主元。需要可恢復的錯誤回傳時，使用 `la.solve_dense` 或 `la.solve_cg`。
- `--accelerate` 連結 macOS 的 BLAS、LAPACK 和 vDSP。明確呼叫 `accelerate.matmul`、`dense`、`solve_spd` 或 `transform` 才使用相應功能。`transform` 接受 `fourier.FourierPlan`。FFT 暫存區依長度重用，使用互斥鎖保護，可用 `release_fft()` 清理。超出有界快取的長度會走通用路徑。既有 `@` 未被自動替換。
- 每條路徑的準備成本、第一次呼叫、時間、誤差與限制見[FP64 實測](../../benchmarks/scientific/README.md)。

## 文字欄位、走訪與 JSON

```python
text="台北  台南 台北"
freq=counts(text.split())
assert freq.get("台北",0)==2
assert freq.get("新竹",0)==0
for i,city in enumerate(freq):
    print(i,city,freq[city])
parts="a::b::::".split("::")
assert len(parts)==4
assert "::".join(parts)=="a::b::::"
```

- `words(text)` 與 `text.split()` 合併連續的 Unicode 空白，略過頭尾空欄。提供非空分隔字串的 `split` 按字面分隔，保留頭尾或連續的空欄。`strip`、`splitlines`、`startswith` 和 `endswith` 也能使用方法形式。`read_lines(path)` 讀取 UTF-8 檔並切成行。字串索引以 Unicode 純量值為單位，不會自行做正規化。
- `join(parts, sep)` 與 `sep.join(parts)` 接受字串串列。`counts` 傳回 `dict[str,i64]`。`dictionary.get(key,default)` 不會插入缺少的鍵。預設值像其他函式引數一樣先求值，必須符合值的型別。
- `enumerate` 的索引為從 0 起算的 `i64`。可走訪串列、字典鍵、集合、文字、位元組和一維實數向量。迴圈入口會固定這一次要走訪的內容。測試包含走訪時新增元素，亦包含迴圈內改寫向量。
- `from json import json_load, json_children` 可直接讀入文件，並以 `json_children(doc,"/items")` 列出下一層 JSON Pointer。結果是 `Result[list[str]]`。空陣列與空物件成功回傳空串列，找不到路徑或指定純量會回傳錯誤。詳見[實例](tests/v14/document.fplus)。

## 按軸歸約與加總順序

```python
n=int_arg(1,3)
x=reshape(f64(arange(n*4)),n,4)
y=x-mean(x,axis=-1,keepdims=1)
print(sum(y,axis=1))
print(sum(x*f64(0.5)+f64(1),lanes=8))
```

`sum`、`mean`、`min`、`max`、`argmin`、`argmax`、`variance`、`stddev` 和 `norm` 皆可指定 `axis=`。軸從 0 起算，負數從最後一軸倒數，可在執行期決定。`keepdims=1` 保留長度為 1 的軸，預設移除該軸。一維張量移除唯一的軸後得到純量。`keepdims` 必須是編譯期常數 0 或 1。極值相同時選第一個索引。指標結果以 FP64 儲存。變異數採母體分母。

對完整實數陣列的 `sum` 和 `mean`，`lanes=` 可選 1、2、4、8、16、32，不能與 `axis` 共用。這個數字是獨立累加器的個數。每次按列序取一整組，分別加到各自的累加器。依索引從小到大加總累加器，再依序加入不足一組的尾端。最後才計算平均值。元素不足一組時全部走尾端程式。預設維持循序，不會自行換成多路加總。

編譯器會對相同敘述、相同精度、只有一個消費者的動態張量加減乘純量鏈做融合，最多六層。遇到張量對張量的廣播、轉型、重新使用或可觀察操作時會保留必要的中間結果。`--stats` 可查詢融合運算和顯式多路歸約的數量。

需要逐位元重現時，請把加總順序列入數值契約。以 `[1e16,1,-1e16,1]` 為例，循序加總得到 1，兩路得到 2。參見[逐位驗證](tests/v14/lanes.py)、[NumPy 軸向對照](tests/v14/axis.py)與[建置及執行成本](../../benchmarks/tradeoffs/README.md)。

**大陣列的 FP32 誤差**　累積值到 2²³ 時，0.5 可能在每次加法時都被捨去。先用 `sum(f64(x))` 把元素轉成 FP64 再累加。`f64(sum(x))` 已經太晚。`sum(x,lanes=32)` 可降低某些輸入的誤差，但不能保證消除抵銷或捨入誤差。參見 [1,677 萬項反例](../../conformance/m1/feedback/sum32.fplus)。

## 限制原生介面

`./fpp check SOURCE --deny-unsafe` 會檢查載入的模組及尚未呼叫的函式。`unsafe extern`、`unsafe export` 或 `unsafe_bytes` 會產生 FPP1404。命令列禁止同時指定 `--link`。這個限制會拒絕含原生宣告的系統模組。一般檔案操作仍可使用，執行來源不明的程式仍需要作業系統隔離。

## 殘差與訊號頻率

`banded.residual(a,x,rhs)` 以原始三對角矩陣計算 `a*x-rhs` 的 FP64 歐氏範數，保留幅度縮放、加總次序、形狀及有限值檢查。長度不超過 512 時使用固定工作區。請指定 `--science`。

`accelerate.peak_bin(table,column)` 讀取 FP64 表格的單一訊號欄位，列序代表取樣時間。結果是 `Result[i64]`，傳回所有非負頻率中計算功率最大的第一個位置，含直流及偶數長度的奈奎斯特頻率。支援的二次方長度沿用 vDSP 複數轉換，其他長度以完整頻譜計算。把索引除以取樣點數及時間間隔即可得到頻率。需 Apple 主機及 `--accelerate`。[精度測試](tests/v14/peak.fplus) · [量測報告](../../benchmarks/scientific/README.md)
