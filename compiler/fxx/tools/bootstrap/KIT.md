# F++ self

**獨立的純量 F++ 編譯器**　僅需 zsh、GNU Fortran 及一般系統命令。隨附可閱讀的 `stage0.f90`，它是由 [seed.fplus](seed.fplus) 產生的編譯器。這個工具包沒有機器碼、外部下載或背景服務。

**A standalone scalar F++ compiler.** It needs zsh, GNU Fortran and ordinary system commands. You can inspect the generated [stage 0](stage0.f90), the [F++ parser and emitter](seed.fplus), its [scanner](scanner.fplus), the [Fortran runtime](runtime.f90) and the [build script](self.sh) before running anything.

## Run a first program

```sh
./self.sh verify
work=$(mktemp -d)
printf '# 第一批\n1\n2\n3\n4\n5\n' > "$work/data.txt"
./self.sh check summary.fplus
./self.sh run summary.fplus -- "$work/data.txt"
./self.sh build summary.fplus -o "$work/summary"
"$work/summary" "$work/data.txt"
./self.sh emit summary.fplus -o "$work/summary.f90"
(cd "$work" && gfortran -std=f2018 -O2 -fcheck=all -ftrapv -ffp-contract=off \
    -ffree-line-length-none -frecursive summary.f90 -o from_fortran)
"$work/from_fortran" "$work/data.txt"
```

The sample reads signed integers, one per line. Blank lines and lines starting with `#` are skipped. The example has count 5, minimum 1, maximum 5, sum 15, mean 3 and population standard deviation √2. It is intended for small files. The integer sum must fit in i64. Indexing a string may scan a UTF-8 prefix.

## What verify checks

1. Build the runtime and the supplied Fortran stage 0.
2. Have stage 0 translate the complete F++ compiler source to Fortran. Require a byte match with stage 0.
3. Use GNU Fortran to build the regenerated compiler, have it translate the source again and require another byte match.
4. For `check`, `build`, `emit` and `run`, use the regenerated compiler to translate the supplied program. `emit` includes its runtime in one file.

Only the native Fortran compiler generates machine code. F++ implements lexical scanning, type and name checks, operator precedence, block and loop control, expression translation and Fortran source generation. Each translation runs with a deliberately empty tool search path. Each invocation builds in a private temporary directory. An existing output is refused. This checks source consistency. The origin, safety and correctness of the compiler still require separate review. Run trusted sources and inspect the runtime and starter code.

## Scope

- Lowercase ASCII identifiers, explicit function parameter and return types, mutually recursive functions, `i64`, `f64`, UTF-8 `str`, `if`, `elif`, `else`, `while`, `for i: i64 in range(...)`, `break`, `continue`, `return` and `assert`. Use four spaces per indentation level. Put all definitions before the main statements. Every function needs an outermost return.
- The standalone subset uses 64-bit integers for integer literals and range values, and binary64 for decimal literals. Prefer explicit `i64` and `f64` for portable code. The full compiler defaults to other types in some contexts. An empty loop leaves an existing iterator unchanged. New names in a conditional or loop stay within its block. Use explicit casts to match operators. Only conditions support short-circuit `and` and `or`.
- Direct sibling imports use `from example import fn_one, fn_two` before all other declarations. A library contains only typed functions and comments. A function can call helpers from its own file. Only the requested names are callable by the main file. Aliases, transitive imports and duplicate function names across files are excluded. The compiler itself imports eight routines from `scanner.fplus`.
- Strings support negative indices, simple slices, doubled quotes, `len`, `byte_len`, `find`, `chr` and `ord`. Use `read_text`, `write_text`, `text_arg`, `int_arg`, `argc` and `print` for files and arguments. Text input is limited to 64 MiB. Arithmetic includes checked signed integers, `min`, `max`, `abs`, `sqrt`, `exp`, `log`, `sin`, `cos` and `tanh`. The seed does not implement the general tensor language, nested imports, generics, networking, native interfaces or device execution.
- `migrate.fplus` rewrites direct negative decimal literals in `f64` calls. Give the input, a new output and 0 for explicit binary64 or 1 for the 1.3 rounding behavior. The standalone program rewrites text only. The full project command can also validate the result with the original import directory.
- The `bytes` type supports `byte_chr(0)` through `byte_chr(255)`, `read_bytes`, `write_bytes`, `base64_encode`, `find`, simple slices and zero-based indexing. A byte subscript returns an integer. `str(data)` rejects malformed UTF-8. File inputs, concatenation and encoded output are limited to 64 MiB. Writes require a new file.
- Compiler checks may report an assertion inside `seed.fplus`. The complete compiler provides more precise source locations. Avoid using the standalone subset to compile untrusted input.

## 中文說明

純量版可用 `bytes` 讀寫原始位元組與輸出 Base64。位元組索引傳回整數。轉成 `str` 時會驗證 UTF-8。檔案輸入、串接與編碼後輸出上限為 64 MiB。寫入只接受新檔名。

從上方命令開始。`verify` 在全新的暫存目錄建置，連續兩次重建後逐位元組核對產生的程式。`check` 只檢查，`build` 產生可執行檔，`run` 直接執行，`emit` 產生連同執行期的 Fortran。程式引數放在 `--` 後。`FC` 可指定 GNU Fortran 執行檔。

支援純量、遞迴、條件、迴圈、UTF-8 文字和檔案。名稱限小寫英文字母、數字及底線。不能用數字開頭。所有函式要有型別及最外層的回傳。純量版的預設整數、迴圈值為 i64，小數為 f64，日常版的預設型別可能不同。這份工具包支援同一目錄的具名函式匯入。未支援完整的張量、巢狀匯入、泛型或裝置後端。

```sh
work=$(mktemp -d)
printf 'print(f64(-0.995))\n' > "$work/input.fplus"
./self.sh run migrate.fplus -- "$work/input.fplus" "$work/explicit.fplus" 0
cat "$work/explicit.fplus"
```

遷移範例的輸出為 `print((-f64(0.995)))`。選項 1 會明寫舊版的 FP32 捨入步驟，產物交由完整 F++ 編譯器使用。轉換時保留引號和註解，不會自行執行輸入。
