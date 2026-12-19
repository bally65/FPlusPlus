> **1.4 開發預覽版**　以下保留 1.3 操作紀錄。新版請看[語法與相容性](compiler/fxx/LANGUAGE.zh-TW.md)和[實測及驗收結果](docs/FPlusPlus_General_Language_Review.md)。

[1.4 編輯器與建置選項](docs/editor.zh-TW.md) · [套件安裝與鎖定](examples/local_packages/README.md)

## M1 實驗性指令

```sh
./fpp --features
./fpp run conformance/m1/feedback/hydrogen.fplus --std=m1 -- 400
./fpp check conformance/m1/borrow/valid.fplus --borrow-check
./fpp build examples/science/hydrogen_dense.fplus --cpu --std=m1 --cache -o hydrogen
./fpp opencl examples/cuda/vision/layer1.fplus --deny-unsafe -o layer1.cl
```

M1 代表語言開發里程碑。預設保留 1.4 預覽版，選項與限制見[語言規格](spec/m1/LANGUAGE.md)、[OpenCL 說明](examples/opencl/README.md)及[測試入口](conformance/m1/verify.py)。

Apple Silicon 搭配 GNU Fortran 時，首次建置編譯器會分三路執行。`FPP_FRONT_JOBS=1` 可選單路，`3` 明確選三路，`auto` 為預設。`--jobs` 控制的是應用程式模組編譯。`FPP_FRONT_CHECKS=1` 仍使用原有的受檢建置流程。切換設定會使用不同的快取項目。請使用自己管理的快取目錄。

## 共用快取及語法檢查

預覽版 12 修正跨版本共用目錄可能執行舊工具的問題。`compiler-path` 顯示已核對的編譯器路徑。`check --cache` 只會重用相同工具、相同產碼且上次無警告的 GNU 語法結果，每次仍要檢查 F++ 來源。詳見[快取與升級](docs/cache.zh-TW.md)。

```sh
./fpp compiler-path
./fpp check examples/observations.fplus --cache --deny-unsafe --stats
./fpp check examples/observations.fplus --cache --deny-unsafe --stats
```

## 1.4 的獨立編譯器和驗收

```sh
work=$(mktemp -d)
./fpp self verify
./fpp self kit "$work/kit"
./fpp self check compiler/fxx/tools/bootstrap/summary.fplus
./fpp self build compiler/fxx/tools/bootstrap/summary.fplus -o "$work/summary"
printf '1\n2\n3\n4\n5\n' > "$work/values.txt"
"$work/summary" "$work/values.txt"
python3 -B tools/report/verify.py
```

純量版的[獨立工具包](compiler/fxx/tools/bootstrap/KIT.md)只需一般系統指令、zsh 和 GNU Fortran。`./fpp migrate SOURCE -o NEW --self` 使用它建置遷移程式，再交由完整編譯器核對結果。可另加 `--preserve-1.3` 保留原本捨入。一般程式用 `./fpp check SOURCE --deny-unsafe` 拒絕明確的原生介面。離線核對程式只讀取本機來源與已測資料，沒有重跑訓練或連線到裝置。

# F++ 1.3 專案工具

這份教學從解壓後的根目錄開始，預計會在目前的專案目錄建立一個本機安裝與一個示範專案。若只想試用，直接執行 `./fpp doctor` 即可。一般 CPU 程式需要 zsh 和 gfortran。安裝時另需 shasum。

## 第一次執行

```sh
./fpp --version
./fpp doctor
./fpp init demo
cd demo
../fpp run
../fpp run -- 5
../fpp check
../fpp test
../fpp build
./build/main 6
```

第一次 run 會得到 9，傳入 5 後得到 25。編譯出的程式直接讀取第一個參數，最後一行得到 36。浮點數的小數位數可能因編譯器而異。

專案包含三個同層檔案。

| 檔案 | 用途 |
|---|---|
| main.fplus | 主程式，讀取第一個數字，預設值為 3 |
| mathlib.fplus | 範例模組，提供 square 函式 |
| test_main.fplus | 使用 assert 檢查正整數及負小數 |

init 會先檢查三個檔案是否存在，既有檔案或同名連結都會讓指令停止。在空目錄中可直接執行 `fpp init`。

## 選用本機安裝

回到解壓後的根目錄，選用一個有寫入權限的明確路徑。這裡示範把工具放進專案下的 .tools 目錄。

```sh
PREFIX="$PWD/.tools"
./install.sh --prefix "$PREFIX"
export PATH="$PREFIX/bin:$PATH"
fpp doctor
fpp test demo
```

安裝會複製編譯器來源、標準庫、範例與授權，並驗證 CPU 編譯及執行。啟動器位於 `$PREFIX/bin/fpp`，其餘元件位於 `$PREFIX/lib/fplusplus`。安裝腳本不會更改 shell 設定檔。手動 export 的 PATH 只影響目前的 shell 及其子程序。若上述任一路徑已有資料，請使用其他 prefix 或先移除舊版本。更新版本後建議重新執行專案測試。

```sh
./uninstall.sh --prefix "$PREFIX"
```

解除安裝前會核對啟動器連結與安裝檔案雜湊。若曾修改安裝目錄，請先備份變更並還原安裝內容。解除安裝會保留共用的 bin、lib 目錄、其他程式及專案的執行檔。

## 日常指令

| 指令 | 行為 |
|---|---|
| `fpp run`、`fpp check` | 在目前目錄尋找 main.fplus |
| `fpp run -- -2.5` | 將負數作為主程式引數。雙連字號後的項目全部轉交執行檔 |
| `fpp run demo/main.fplus --cpu -- 4` | 指定檔案、CPU 後端與執行期數字 |
| `fpp build` | 建置目前目錄的 main.fplus，輸出 build/main |
| `fpp build -o app` | 指定主程式輸出檔名 |
| `fpp build other.fplus` | 沿用單檔模式，預設輸出 other |
| `fpp test`、`fpp test demo` | 執行指定目錄最上層與其 tests 子樹中符合 test_*.fplus 或 *_test.fplus 的檔案 |
| `fpp test demo/test_main.fplus` | 單獨執行某個測試 |
| `fpp doctor` | 實際編譯並執行 CPU 範例，另檢查選用後端的工具 |
| `fpp --help` | 列出專案、LLVM、Metal、Core ML 及其他工具命令 |

測試會執行專案程式，只對信任的專案使用。每個測試檔以 CPU 執行，任何一個失敗都會讓整體回傳非零狀態，其餘測試仍會完成。找不到測試也會傳回非零狀態。多檔模式以指定專案目錄為工作目錄，單檔模式以該檔的父目錄為工作目錄。

doctor 的成功狀態由 CPU 實測決定。LLVM 另需 Flang 與 opt、llc，可設定 LLVM_BIN。Metal 另需 Xcode Metal Toolchain，可設定 METAL_BIN。混合與自適應模式採用 [F++ 投影封裝器](compiler/fxx/src/tri/pack.fplus)、Xcode 的 Core ML 編譯器和小型 Objective-C 配置檢查程式。獨立對照實驗仍會使用 Python 套件。硬體活動仍須透過相應的裝置測試確認。

## 驗收腳本

從原始碼包根目錄執行下列命令，測試前綴、空格路徑、繁體中文專案名、測試探索、錯誤狀態與解除安裝保護。驗收會在新建的暫存子目錄內完成。

```sh
./compiler/fxx/tests/v13/cli/test.sh
```
