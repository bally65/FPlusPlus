# 從編輯到逐行量測

從原始碼包的根目錄執行。以下指令共用 [11 行的階乘範例](../examples/inspect.fplus)。輸入 5 時程式算出 120。輸入限制在 0～20，確保結果容得下有號 64 位元整數。

## 編輯器

```sh
./fpp lsp --build-only
./fpp lsp --stdio --root "$PWD"
```

第一行先建好語言伺服器，輸出其本機路徑。第二行是交給編輯器啟動的命令，會等候標準輸入的 JSON-RPC 訊息。請設定編輯器使用 `.fplus` 副檔名、`fplus` 文件識別和完整文件同步。啟動時讓工作目錄等於專案根目錄，或用 `--root` 指定。安裝到 PATH 後，可將下列設定填入提供通用 LSP 用戶端的編輯器。指令欄填執行檔名稱，參數欄填兩個獨立項目。

| 設定 | 值 |
|---|---|
| 指令 | `fpp` |
| 參數 | `["lsp", "--stdio"]` |
| 檔案比對 | `*.fplus` |
| 傳輸 | stdio，Content-Length 以 UTF-8 位元組計 |
| 座標 | 行與欄由 0 開始，欄用 UTF-16 編碼單位 |
| 同步模式 | Open、Close、Change，Change 類型為 Full |

[伺服器](../compiler/fxx/tools/lsp/main.fplus)用 F++ 處理文件、符號、重新命名和診斷。[Fortran 介面](../compiler/fxx/tools/lsp/transport.f90)負責收送。單封輸入上限 8 MiB。第一次啟動需準備系統模組依賴，見[主機執行環境](runtime.md)。

- 開啟 `examples/inspect.fplus` 後，在第 10 行的 `factorial` 上要求跳轉，會回到第 2 行的定義。支援補全、懸停、參照、文件和工作區符號及重新命名預覽。編輯器負責套用編輯，先檢查預覽再儲存。
- 診斷由編譯器 `check --diagnostics=json` 產生。編輯中的文字會在暫存目錄接受檢查，優先採用已開啟、同目錄的模組。可從指定專案根目錄讀取磁碟上的匯入模組。診斷目前每次顯示第一個錯誤。
- 查詢和重新命名只掃描已開啟的文件，依函式範圍、模組及匯入別名建立索引。尚無整個磁碟工作區的持久索引、完整型別導向成員重構或增量範圍同步。分多個檔案撰寫時請先開啟相依模組，重新命名後執行 `./fpp check` 和專案測試。
- [協定回歸](../compiler/fxx/tests/lsp/protocol.py)以獨立程序交換封包，含錯誤 JSON、過期版本、中文與非 BMP 字元、尚未存檔的匯入與碰撞拒絕。可查[十次連線記錄](../compiler/fxx/results/lsp/protocol.log)。

## 原始碼斷點與堆疊

```sh
./fpp debug examples/inspect.fplus --break 3 -- 5
```

斷點在執行該行前暫停。多檔案可用 `--break inspect.fplus:3`。以下按順序輸入，會在第二層看到 `n = 4`，回到第一層後看到 `smaller = 24`。

```text
bt
locals
clear
next
step
p n
finish
p smaller
continue
```

`break [檔名:]行號` 可追加斷點，`breakpoints` 列出，`clear` 清除。`step` 進入呼叫，`next` 留在當前或較外層，`finish` 跑到呼叫者。`quit` 提早結束。提示和檢查資料送至標準錯誤，程式原有的標準輸出保留。字串檢視有長度限制，容器和張量會顯示長度或形狀。

這是編譯器插入的來源級除錯器，適合單執行緒主機程式。輸入和程式共用標準輸入。另可用 `./fpp build examples/inspect.fplus -o /tmp/inspect --symbols /tmp/inspect.dwarf` 在 macOS 產生分離的 DWARF，對應產出的 Fortran。`--debug` 僅開啟原生執行期檢查，不會自動停在斷點。

## 每行時間與記憶體

```sh
out=$(mktemp -d)
./fpp profile examples/inspect.fplus --memory -o "$out/rows.tsv" -- 5
cat "$out/rows.tsv"
```

每列含檔名、行號、命中次數和排除已插樁子呼叫的時間 `self_ns`。第 3 行命中 5 次，第 4 行命中 1 次，第 5 和第 6 行各命中 4 次。`--memory` 另記錄整個程序截至取樣點的最高常駐記憶體位元組。它包含先前累積的高峰，無法直接當作該行配置量。插樁和讀取記憶體都會耗時。正式速度比較使用無插樁版本。

[自動測試](../compiler/fxx/tests/lsp/debug.py)對照原輸出和遞迴命中次數，另檢查不覆寫既有報告或符號檔。新檔案可使用不同路徑重跑。

```sh
python3 compiler/fxx/tests/lsp/protocol.py 10
python3 compiler/fxx/tests/lsp/debug.py
```

## 大型模組的工作方式

在匯入模組很多、有數千個區域變數的專案，先用 `--focus FILE:LINE` 選單一可執行行。這會減少插入的檢查程式量。此時單步執行只能看到該行。一般逐行除錯則改用 `--break`。收到標準輸入 EOF 後不再要求輸入。

```sh
./fpp debug examples/inspect.fplus --focus inspect.fplus:6 --incremental --jobs 4 -- 5
```

`--jobs 4` 限制同時進行的原生編譯工作。共用介面先完成，後續模組才會並行，連結順序維持固定。一般增量建置會重讀全部來源，先核對每個原生物件。加 `--cache` 會額外保存整個主機程式。完全相同時會跳過前端，下次執行仍使用新傳入的引數和資料。修改來源、編譯器、套件內容或資源預算就需要重新驗證。

```sh
dir=$(mktemp -d)
./fpp build examples/inspect.fplus --incremental --jobs 4 --cache --stats -o "$dir/first"
./fpp build examples/inspect.fplus --incremental --jobs 4 --cache --stats -o "$dir/second"
cmp "$dir/first" "$dir/second"
```

完整專案快取只適用於沒有外部連結檔的一般 CPU 建置。使用自訂模組根目錄、符號連結、偵錯或插樁時會改走正常翻譯。快取內含可執行程式，請只使用自己管理的 `FPLUS_BUILD_DIR`。詳見[工具選項](toolchain.md)及[大型工程測量](../benchmarks/scale/README.md)。

## 相同檔案的路徑判定

若 `FPLUS_BUILD_DIR` 穿過符號連結，編輯器與編譯器曾使用不同路徑稱呼同一份暫存文件。結果是把自己誤判為相依檔，錯誤位置移到第一行第一欄。現在先解析暫存資料夾的實體路徑，再將它交給編譯器。新版[十次連線測試](../compiler/fxx/results/lsp/aliases.log)共 250 次請求，也核對了真正來自另一個開啟檔案的錯誤，測試最後檢查原始檔沒有被改寫。
