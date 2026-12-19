# F++ 與 C 共用程式庫

[呼叫 C](use_c.fplus) · [提供函式](library.fplus) · [C 呼叫端](consumer.c) · [C++ 例外邊界](boundary.cpp) · [M5 測試結果](../../compiler/fxx/results/v14/interop.log)

從原始碼包的根目錄執行。測試會在暫存目錄自行編譯依賴並清理。要看產生的標頭，可用最後一行。

```sh
examples/interop/test.sh --m5
./fpp header examples/interop/library.fplus
```

## 讓 C 或 C++ 呼叫 F++

```sh
d=$(mktemp -d)
./fpp header examples/interop/library.fplus -o "$d/fpp_abi.h"
./fpp archive examples/interop/library.fplus -o "$d/libvalue.a"
./fpp shared examples/interop/library.fplus -o "$d/libvalue.dylib"
clang -std=c11 -I "$d" -c examples/interop/consumer.c -o "$d/reader.o"
gfortran "$d/reader.o" "$d/libvalue.a" -o "$d/reader"
"$d/reader"
```

`unsafe export adjust = "fpp_adjust"` 會匯出一個具完整型別的函式。產生的標頭以 `fpp_` 當結構名稱前綴，以 `field_` 當欄位前綴。靜態庫的最終連結使用 GNU Fortran，以便連入必要執行期。macOS 動態庫使用 `@rpath`，Linux 使用 `.so`。測試腳本示範連結方式。

## 讓 F++ 呼叫 C

```sh
d=$(mktemp -d)
clang -std=c11 -O2 -c examples/interop/provider.c -o "$d/provider.o"
./fpp run examples/interop/use_c.fplus --cpu --link "$d/provider.o"
```

`unsafe extern def step(x: Pair, f: fn[i32,i32]) -> Pair = "pair_step"` 宣告外部符號。可重複指定 `--link`，每次傳入單一路徑。原生程式可存取整個程序的記憶體。僅使用可信來源，必須由作者核對宣告和連結對象。

| F++ 型別 | C ABI v1 的傳遞規則 |
|---|---|
| i8、i16、i32、i64 | 對應 C 的 int8_t 至 int64_t，按值傳遞。無號整數在目前主機路徑以更寬的整數保存，未直接開放跨界。 |
| f32、f64 | float、double，按值傳遞。 |
| `cstruct` | 依宣告順序，以 C ABI 佈局，按值傳入及回傳。欄位限可互通的值，不含一般 F++ 物件。 |
| `ptr` | 不透明的 void *。可用 `null_ptr()` 和 `is_null`。取得者必須遵守函式庫的生命週期，配對釋放，禁止把已失效的位址交回 C。 |
| `str` | 傳入 NUL 結尾的 UTF-8。內含 NUL 就拒絕。C 回傳的非空指標必須在複製完成前有效，長度由 strnlen 檢查。F++ 函式不能直接把 str 當 C 回傳值。 |
| `bytes` | 僅供呼叫 C。實際傳入唯讀資料指標和 size_t 位元組數，可含 0。 |
| `tensor[f32,r]`、`tensor[f64,r]` | 輸入為唯讀資料和 size_t 元素數，最後一軸連續。回傳用 like 指定形狀來源，見下節。 |
| `fn[...]` | 傳給 C 的有型別同步回呼，無捕捉且只使用相容值。C 必須在呼叫返回前用完，不能保存指標待用。 |
| `void` | 僅限外部函式的回傳標記。在 F++ 表達式中產生 0，不能用以判斷外部操作是否成功。 |

跨界函式必須自行攔下 C++ 例外及其他語言的例外。`use_cpp.fplus` 示範將明確的狀態碼轉為 `Result`。跨界錯誤不會自動變成可恢復的 F++ 錯誤。編譯器的終止性檢查失敗仍可終止整個程序。這個版本只驗證同步、單執行緒、相同程序的呼叫。未把不可信函式庫放進隔離程序。

## 回歸範圍

GNU、偵錯、增量、連結期最佳化與 LLVM 各跑十次 C 及 C++ 案例。另用 C 和 C++ 呼叫端，分別把動態與靜態版本各跑十次。共 140 次有效執行，另檢查十次非法字串和七支應該拒絕的程式。

## ARM64 結構傳遞修正

Preview 4.1 修正 Preview 4 在 ARM64 Flang 23 傳入大型結構的問題。對超過 16 位元組且不屬於同質浮點聚合的參數，編譯器建立私有副本，以指標暫存器傳入。不改變 C 端的函式原型。回呼則讀取 C 呼叫端提供的副本。測試包含 32 位元組的整數結構、回呼、原值不變，以及三個 double 組成的同質聚合。原生函式庫與呼叫端請從同一版重新建置。

## 外部函式回傳張量

F++ 可以替外部函式分配結果。`like x` 表示輸出每一軸的長度都來自 `x`。候選參數和結果的軸數、精度必須符合宣告。

```python
unsafe extern def affine(x: tensor[f64,2], a: f64, b: f64) -> tensor[f64,2] like x = "scale_and_shift"
```

對應的 C 介面如下。

```c
int scale_and_shift(const double *x, size_t n, double a, double b,
                    double *output, size_t output_count);
```

每個張量輸入傳入唯讀連續資料和元素個數。最後加上由 F++ 擁有的可寫輸出和元素個數。資料依最後一軸連續排列，`size_t` 表示元素數。若需要原始各軸的長度，請在簽章中另外傳入整數。函式可使用輸出緩衝區的時間只到該次呼叫返回。輸入和輸出分離，未填入的輸出元素保持 0。原生函式回傳 C `int`，0 代表成功，非零會中止該程式並顯示狀態碼。需要可復原錯誤的介面時，可以由外層函式檢查條件並回傳 `Result`。

這項 ABI 不授權外部函式寫入其他位址或在返回後繼續使用指標。原生程式仍需自行檢查長度和數值契約。函式必須確實具有對應 ABI，錯誤宣告、越界寫入和逸出的回呼可能破壞程序。F++ 的輸出設定不會隔離原生程式碼。

[Fortran 實作](native_tensor.f90)和[呼叫範例](use_tensor.fplus)可以直接重跑。

```sh
out=$(mktemp -d)
gfortran -std=f2018 -O2 -J "$out" -c examples/interop/native_tensor.f90 -o "$out/ops.o"
./fpp run examples/interop/use_tensor.fplus --cpu --link "$out/ops.o" -- 9 4
python3 compiler/fxx/tests/v14/native_tensor.py --m5
```

[驗證記錄](../../compiler/fxx/results/scientific/abi.log)包含 FP32 和 FP64、巢狀結果、未填入的元素、狀態碼 72、拒絕錯誤的形狀來源或不相容型別。共涵蓋偵錯、GNU、增量、LTO 和 LLVM 五個模式。
