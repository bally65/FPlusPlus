# F++ 1.4 開發版的相容範圍

[語言指南](../compiler/fxx/LANGUAGE.zh-TW.md) · [型別與模組](language-tools.zh-TW.md) · [C ABI v1](../examples/interop/README.md) · [實測紀錄](../compiler/fxx/results/v14/migration.log)

## 語意與版本

本地快照從 1.3.0 的 `6bcbb60913eecd173c606bd5d6bbd1318ca40ef0` 開始。1.4 開發版預設累加順序和浮點精度仍照語言指南。變更相容性時會分開列出用法、影響、重現和遷移方式。新功能先放入預覽版。正式版若要取消已文件化的語法，會先在次版本提供警告和替代寫法，破壞性變更留待下一個主要版本。預覽功能、內部圖節點、互動狀態檔、編譯快取和 Fortran 的模組檔不屬於穩定交換格式。

v1 實數核心使用 `fplus` 符號、C 呼叫慣例、不重疊的連續輸入，最後一個參數是可寫的輸出。最後一軸連續。原 1.3 的指標順序保留。`--sme-strided` 是另外的明確介面。新外部函式的結構排列和借用規則見 C ABI 文件。重新建置共用庫時一起產生新版標頭。相同 ABI 版本內不更換已記載的欄位順序、型別或所有權。編譯器內部符號與 Fortran 描述器不在這項承諾內。

## 遷移 1.3 的帶負號小數

```sh
./fpp migrate old.fplus -o modern.fplus
./fpp migrate old.fplus -o compatible.fplus --preserve-1.3
```

`f64(-0.995)` 在 1.3 會先經過 FP32。1.4 直接讀為 FP64。預設遷移工具改成 `(-f64(0.995))`，相容模式改成 `f64(f32(-0.995))`。目標是讓作者明示這一處捨入決定。保留註解與引號內文字，第二次遷移會保留上次的結果。只接受新的輸出路徑。寫出前會在原始模組目錄的上下文檢查新程式。請把輸出留在原始專案旁，或連同相依模組一併移動。

[工具原始碼](../compiler/fxx/tools/migrate.fplus)只處理內建 `f64` 直接包住一個負小數或科學記號常數的情況。若專案自行覆寫 `f64`、嵌套括號或依賴其他捨入差異，應另外比較輸出。它不會自動改寫數學公式、資料檔、裝置專用程式或整個專案樹。

## 1.3 升級時的共用編譯目錄

預覽版 11 在兩版共用同一個自訂 `FPLUS_BUILD_DIR` 時，可能把新語法交給 1.3 的前端。預覽版 12 使用獨立的 `tools-v2`。同一路徑裏的舊工具不會被新版本執行或覆蓋。[修正方式](cache.zh-TW.md)和[實際測試結果](../compiler/fxx/results/quality/upgrade)保留了從 1.3 原始碼開始的前後比較。使用早期預覽版時，請為各版指定不同的目錄。取得可信的 1.3.0 原始碼後，可用[升級測試](../compiler/fxx/tests/quality/upgrade.sh)重現。此測試會把兩個版本安裝到新暫存目錄，核對專案輸出、中文站名、備份、解除安裝保護與獨立編譯器。

```sh
compiler/fxx/tests/quality/upgrade.sh /path/to/FPlusPlus-1.3.0 standard
compiler/fxx/tests/quality/upgrade.sh /path/to/FPlusPlus-1.3.0 shared
```

## 安裝、升級和還原

在完整原始碼包的根目錄執行，以下使用獨立的本機目錄。一般使用者不需系統層安裝。`--upgrade` 僅接受由安裝器管理、雜湊未變且啟動捷徑吻合的版本。

```sh
prefix="$HOME/.local/fplusplus"
./install.sh --prefix "$prefix"
"$prefix/bin/fpp" doctor
# 從新版原始碼包執行下一行
./install.sh --upgrade --prefix "$prefix"
```

升級會在同一個目錄內先建置並測試新版本，再保留舊目錄，輸出實際備份路徑。若需要還原，可直接使用該備份內的 `fpp`，或在未修改的新版本上執行 `./uninstall.sh --prefix "$prefix"`，再從舊版原始碼包重新安裝。驗證更新前，請保留備份。使用者加入的未知檔案或符號連結會阻止覆蓋和移除。編譯快取預設獨立放在 `XDG_CACHE_HOME` 或使用者的 `.cache` 下，可用 `FPLUS_BUILD_DIR` 指向自有目錄。已安裝版本的移除不會清除外部快取和升級備份。

## 診斷格式 v1

`./fpp check file.fplus --diagnostics=json` 成功時輸出空陣列。語言前端的錯誤在標準錯誤輸出提供一筆 JSON 資料，並回傳非零狀態。`line` 和 `byte_column` 從 1 起算，欄數以 UTF-8 位元組計。這是發現問題時的位置，可能位於出錯詞彙的後端。外部編譯器、連結器、作業系統及啟動參數錯誤仍可能是一般文字。工具應先檢查結束碼和格式。

| 代碼 | 意義 |
|---|---|
| FPP1000 | 一般語法、語意或未細分的前端錯誤 |
| FPP1101、FPP1102 | 未定義變數、未知函式 |
| FPP1201、FPP1202、FPP1203 | 不相容的純量、泛型型別衝突、張量秩或精度不符 |
| FPP1301、FPP1302 | 匯入循環、找不到模組 |
| FPP1401、FPP1402 | 無效的外部符號、C 結構欄位或外部張量回傳契約不相容 |
| FPP1404 | 明確要求拒絕不安全操作，包含載入的相依模組 |
| FPP1501 | 程式圖超出節點預算 |

既有編號不會重複用於無關錯誤。細分原因時可新增編號，外部編輯器應保留未識別訊息。日常測試執行 `python3 compiler/fxx/tests/v14/compat.py`。若有獨立 1.3 原始碼目錄，可加上 `--previous /path/to/1.3` 比較真正的原版輸出。

本版包含 [Preview 4.1 的 ARM64 介面修正](../examples/interop/README.md)。以 Flang 傳遞大型 C 結構時請更新至此版以上。

## 新版的相容性對照

[16 份 1.3 程式的記錄](../benchmarks/results/tradeoffs/legacy.csv)來自三個版本各十次的測試。標準輸出和 CSV 逐位元組相同。這批程式不需更動，因此另有 [200 份負常數改寫](../compiler/fxx/results/bootstrap/standalone.log)比對兩種編譯器產物與原來的轉換工具，涵蓋指數、Unicode、引號、註解及不符合轉換的文字。`--self` 選用獨立純量編譯器產生文字轉換程式。日常版檢查完畢後才會建立新檔。可單獨使用 `--preserve-1.3`，也可以和 `--self` 一起使用。

`for i: i64 in range(...)` 額外提供完整 i64 迭代範圍。原語法未明寫型別時仍為 FP64 執行期迭代。`sum` 和 `mean` 的多路計算必須指定 `lanes`，不自動重新排列加總。
