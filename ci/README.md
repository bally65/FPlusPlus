# 本機持續整合

[六組主機與 NVIDIA T4](../docs/cloud.zh-TW.md) · [託管主機工作流程](../.github/workflows/platforms.yml) · [GitHub 發布後驗證](../.github/workflows/verify-preview.yml) · [離線重算](verify_cloud.py)

從原始碼根目錄執行。每次使用新輸出路徑。每一個步驟留下獨立日誌，第一個失敗的步驟會停止該次驗收並回傳非零狀態。驗收不需要提交、推送、對外發布或帳號憑證。

```sh
workspace=$(mktemp -d)
ci/verify.sh quick "$workspace/quick"
ci/verify.sh full "$workspace/portable"
CORE_PY=/path/to/python-with-coremltools ci/verify.sh m5 "$workspace/m5"
ci/verify.sh linux "$workspace/linux"
FC_INTEL=/path/to/x86_64-apple-darwin13.4.0-gfortran ci/verify.sh intel "$workspace/intel"
```

| 選項 | 內容 | 執行環境 |
|---|---|---|
| `quick` | 原生宣告限制、名稱索引、快取、100 對語法測試和一個執行批次 | GNU Fortran、zsh、Python 3 |
| `full` | 通用回歸、獨立差分、完整語法生成、執行期性質測試與 gcov | macOS 或具備相同依賴的 POSIX 主機 |
| `m5` | 完整檢查，加上 LLVM、裝置、服務、中英文文件、GNU 與 Flang 常數位元、數值對照、物料清單、簽章及原生記憶體與執行緒檢查 | Apple Silicon、Xcode、LLVM、GNU Fortran、OpenSSL、SQLite、libpq 及 Core ML 測試依賴 |
| `linux` | 在 Linux 從原始碼建置，測試數值運算、原生 ABI、安全限制、離線套件和自舉 | x86-64 或 ARM64 Linux、GNU Fortran、zsh、核心命令及 SHA-256 工具 |
| `intel` | 以 x86-64 GNU 工具鏈建置編譯器、12 份程式、套件、平行建置、i64 迴圈、三代自舉與獨立應用 | macOS x86-64 可執行環境與 SDK |

Windows 可以直接使用[原始碼建置和驗收](windows.cmd)，從原始碼根目錄執行 `ci\windows.cmd "F++ new"`，ARM64 Flang 另加 `--flang`。比較主機轉譯結果時，另由交叉產物中的 [windows-ci.cmd](../compiler/fxx/tests/platform/windows-ci.cmd) 執行，不使用 zsh。請先閱讀[交叉編譯與執行說明](../compiler/fxx/tools/windows/README.md)。M5 使用了 Rosetta、QEMU 與 Wine，各平台分開記錄。[支援矩陣](../docs/platforms.zh-TW.md)保留實機與相容層的差異。

[固定品質門檻](../compiler/fxx/tests/quality/policy.json)對應五個編譯單元和靜態納入的 Fortran 程式碼。只對 gcov 列出的可執行行分母計算覆蓋率。原生執行期、產出的程式和外部函式庫另行測試。分支統計包含編譯器產生的條件。分支覆蓋率不等於原始碼的決策覆蓋率。

完整測試使用固定起始種子，按種子產生程式和判定值。測試失敗時日誌會輸出種子與當次原始碼。可在單獨目錄重現一對，例如使用 `python3 compiler/fxx/tests/quality/properties.py "$workspace/repro" --first 42015 --seeds 1 --batches 0`。測試只會執行本地生成且預期有效的案例。

這一組腳本可以由已有的 CI 執行器直接呼叫。日誌描述列出的本機與模擬環境，未取得第三方託管服務的通過紀錄。

## M5 的本機驗收紀錄

[整合流程](../compiler/fxx/results/quality/ci.log) · [各組回歸](../compiler/fxx/results/v14/acceptance.log) · [差分](../compiler/fxx/results/quality/differential.log) · [文件範例](../compiler/fxx/results/quality/manuals.log) · [原生界面](../compiler/fxx/results/quality/boundary.log)

- 從完整的新來源副本執行 `m5` 的 12 個步驟。初次在符號連結暫存目錄下有一項 LSP 行列位置錯誤。修正後增加[別名及相依檔反例](../compiler/fxx/results/lsp/aliases.log)，再從乾淨副本重跑。
- [5,000 組正例和 5,000 組反例](../compiler/fxx/results/quality/grammar-10k/grammar.json)有 9,683 份不同的原始碼。額外以十批各 32 個新種子驗證執行期結果，偵錯、GNU、增量、LTO 和 LLVM 五模式共 [1,600 次](../compiler/fxx/results/quality/grammar-10k/properties.csv)。沒有將相同內容當成獨立功能。
- [編譯器覆蓋率](../compiler/fxx/results/quality/coverage/coverage.json)使用 [gcov 逐檔結果](../compiler/fxx/results/quality/coverage/files.csv)。加入互動式資料、原生回退和未呼叫的函式後，另列[客戶端程式雜湊](../compiler/fxx/results/quality/coverage/clients.csv)。門檻由測試前的 `policy.json` 決定。
- [記憶體與並行檢查](../compiler/fxx/results/quality/sanitizers.log)在 C 邊界執行 ASan 加 UBSan，另跑 TSan。每組 100 輪，共 3,300 個工作完成合併，沒有保留代號或資料區位元組。另在產生的 Fortran 轉成 LLVM IR 後插入 ASan 或 TSan，核對確實存在檢查指令，三個程式各跑十次。這組檢查與[原先一小時壓測](../compiler/fxx/results/system/hour/summary.log)使用不同工作量。
- [常數跨工具鏈](../compiler/fxx/results/quality/literals.log)比對 9 份完整轉譯和 2,048 個浮點位元樣本。[數值求解](../compiler/fxx/results/quality/numerical.log)對照三種建置。[簽章測試](../compiler/fxx/results/quality/release.log)另在補充跨平台工具的相依表後，加入官方 SPDX 2.3 結構檔再跑。

語法生成只涵蓋列出的產生器，壓測、覆蓋率與偵測工具都不能證明程式在所有輸入、平台與排程下完全安全。

## 版本 12 的增量建置及可重現性

整合流程增加兩組測試。`host_tools` 核對十個冷啟動、十個同時修復、兩份來源共用快取、警告和錯誤、語法收據與模組還原。[升級結果](../compiler/fxx/results/quality/upgrade)另保存從 1.3 開始的安裝與回退。`reproducible` 用兩個互不相同的目錄建置應用，另有[包含外部函式庫的多輪測試](../docs/reproducible.zh-TW.md)。通用模式有 31 組，M5 加上七組，共 38 組。Linux 及 Intel 的主機測試另外執行[同一份快取檢查](../compiler/fxx/tests/platform/host_cache.sh)。

## 覆蓋率門檻與離線重算

在前次通過[舊門檻](../compiler/fxx/results/quality/policy-preview10.json)後，提高下一版的品質標準。新版至少需要 90% 可執行行、85% 函式和 50% 有走過的分支，同時至少涵蓋 50 份編譯器來源及 100 份測試程式。編譯器版本和最佳化旗標會影響分母，應一併核對[實際統計](../compiler/fxx/results/quality/coverage/coverage.json)。`m5` 另外測試獨立編譯器、i64 邊界、切片、訊號峰值和 NVIDIA 主機驗證。跨平台紀錄見[平台表](../docs/platforms.zh-TW.md)。

在解壓後的來源根目錄，以正規模式的 Python 3.12 以上執行下列命令。工具使用標準庫，不會上網或啟動長測。

```sh
python3 -B tools/report/verify.py
```

[核對程式](../tools/report/verify.py)比對 48 項狀態、來源連結、回歸組別、語法生成和覆蓋率分母。它會重算原生及科學量測、540 筆 Qwen3 紀錄、80 次 MNIST 訓練、550 次裝置分工、30 組能耗、五批服務、60 份大型建置、開發時間、Pareto 表格和硬體時間軸。另核對自舉、Windows 原始碼建置、[常駐和短程序壓測](../docs/runtime.md)、[NVIDIA 可攜工具](../examples/cuda/vision/README.md)和主機端中間碼測試。這能檢查封包內的證據是否互相一致。若需要確認發行檔的完整性和簽章，請另外依[核對說明](../tools/release/README.md)驗證。
