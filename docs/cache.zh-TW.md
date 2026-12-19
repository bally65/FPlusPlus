# F++ 1.4 預覽版 12 的編譯快取

[原始碼](../compiler/fxx/src/tool_cache.sh) · [升級與回退](compatibility.md) · [語法檢查](../compiler/fxx/src/build_cache.sh) · [模組建置](../compiler/fxx/src/units.sh) · [Fortran 批次讀取](../compiler/fxx/src/packages/unit_cache.inc)

有使用 `FPLUS_BUILD_DIR` 的專案可以保留原目錄，從預覽版 12 開始，1.4 的工具會放在其中的 `tools-v2`。1.3 的 `fplus` 檔案仍留在原處，必要時可以回到舊版本。已經自訂同一個目錄給 1.3 和較早的 1.4 預覽版使用時，請優先更換至本版。若暫時保留舊版，讓它們各使用不同的目錄。

## 修正的問題

在測試目錄先安裝 1.3 並執行一般數值程式，再安裝預覽版 11，兩版明確指定相同的 `FPLUS_BUILD_DIR`。執行檔的時間晚於新來源的檔案時間。1.4 工具印出正確版本號，原數值程式也通過，但載入 JSON 程式庫時，先前的編譯器不認得 `struct JsonDoc`。一般安裝使用獨立的預設快取，未重現這個問題。

預覽版 12 以工具種類、相關原始檔及相對檔名、編譯器執行檔內容與解析後的路徑、作業系統及架構、編譯設定決定目錄。每次使用前核對執行檔的 SHA-256。遇到檔案缺失或雜湊不符時，取得該項目的鎖並重新核對，必要時才建置。建置後再次核對輸入，成功才發佈新產物。符號連結及非預期物件會讓命令回傳失敗。

```text
fpp check / run / build ──→ 解析工具與來源內容
                                  │
                    ┌─────────────┴─────────────┐
                    │                           │
             已有工具且雜湊相符          缺少工具或需要修復
                    │                           │
                    │                   加鎖、重查、建置
                    │                           │
                    └──────────→ 前端檢查 ←──────┘
                                    │
                      語法檢查、執行或分離編譯
```

可查詢目前可執行檔，避免依賴舊版的內部路徑。執行下列命令可能首次建置相關工具。快取鎖依賴 zsh 的 `zsh/system` 模組。

```sh
./fpp compiler-path
./fpp compiler-path repl
./fpp compiler-path fpp-package
./fpp lsp --build-only
```

`FPP_FRONT_CHECKS=1` 以 GNU 的 `-O0 -g -fcheck=all -ftrapv` 編譯前端，與一般前端分開保存。`FPP_TOOL_SALT` 是可選的額外識別字。若自訂 `FC` 或 `CC` 為轉接腳本，在腳本不變、背後的真正編譯器或外部 SDK 變更時，建議更新這個識別字或改用新的目錄。工具不會遞迴列出作業系統和工具鏈載入的全部函式庫。

同一台主機在不同路徑重建的另見[完整執行檔檢查](reproducible.zh-TW.md)，包含十個應用的 100 對建置。

## 選擇快取方式

| 指令 | 每次會做的工作 | 可以重用的部分 |
|---|---|---|
| `./fpp check FILE` | F++ 檢查及 GNU Fortran 語法檢查 | 已核對的編譯器工具 |
| `./fpp check FILE --cache` | 仍然檢查 F++ 來源、匯入、資源上限、未呼叫函式及所選的安全限制 | 同一組工具已檢查過的相同 Fortran 輸出，僅限上次成功且沒有任何輸出的情況 |
| `./fpp run FILE --cpu --cache` | 重讀來源和執行期參數 | 相同 CPU 建置設定及生成程式對應的執行檔 |
| `./fpp build FILE --incremental` | 重新轉譯、核對模組及相依的介面 | 未改動的物件檔和連結產物 |
| `./fpp build FILE --incremental --cache` | 先驗證完整的專案輸入，若有變更則走分離編譯 | 相同輸入對應的整個程式，或個別模組 |

`--stats` 將核對狀態寫到標準錯誤。語法檢查不保存上次的錯誤或警告。`--deny-unsafe` 仍然檢查依賴檔的原生宣告。快取只應放在自己控制且信任的目錄內。若第三方同時能替換執行檔和核對檔，這套機制無法辨識其身分。

## 批次核對

當總編譯單元至少十個時，預設把生成的 `partN.o` 集中交給 Fortran 處理。程式先運算各檔案的索引，再將通過核對的內容寫入該次建置的私人目錄。缺檔、空檔、錯誤的雜湊或不完整的核對紀錄會導致重建。主程式、API 和最終連結依然各自核對。這個改動沒有略過原始碼轉譯。

可選 `FPP_BATCH_UNITS=0` 逐檔核對、`1` 強制批次，或省略此變數使用 `auto`。切換方式仍會命中同一個已核對的物件。診斷用 `--stats` 會顯示 `indexed`、`restored`、`compiled` 和 `reused`。這些數字中，前兩個只涵蓋批次處理的模組，後兩個包含入口及 API。

## 可重跑的測試

```sh
python3 compiler/fxx/tests/quality/host_tools.py
```

[工具隔離](../compiler/fxx/tests/quality/host_tools.py)測量十個同時請求、相同大小和時間的內容變更、版本來回切換、損壞和連結拒絕。[語法和模組](../compiler/fxx/tests/quality/cache_modes.py)另測 import 變更、未使用的錯誤函式、原生限制、快取收據、四種物件損壞和三個程序同時取用。此命令依序執行兩種測試，輸入都建立在暫存區。
