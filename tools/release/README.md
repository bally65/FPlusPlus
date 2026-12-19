# 離線核對來源、物料清單與簽章

**GitHub 發布後核對**　[主分支已記錄](../../docs/cloud.zh-TW.md)兩份 GitHub 簽署聲明。`ci/release/verify-github.sh` 以指定工作流程和來源版本核對十個成品與來源物料清單。以下一次性金鑰說明適用於第 12 版原始 ZIP。

[物料清單產生器](inventory.py) · [依賴表](dependencies.tsv) · [簽署與核對](attest.py) · [檢核測試](test_release.py) · [通報與處理流程](../../SECURITY.md)

預覽版的身分是本機暫時金鑰。它可以核對指定的來源 ZIP、補丁及附帶檔案是否對應同一份紀錄。不能證明 GitHub 帳號本人簽署、第三方已審核、程式沒有錯誤或來源已正式發布。請從與下載檔案不同的可信管道核對公開金鑰指紋。若只能取得隨包提供的金鑰，便只能檢查包內一致性。

## 驗證

需要 Python 3.11 以上及支援 Ed25519 的 OpenSSL。`FPP_OPENSSL` 可指向 OpenSSL 的完整路徑。來源 ZIP、補丁、證據 ZIP 和簽署時列入的附帶檔案放在同一目錄，保留檔名。使用外部已信任的驗證程式副本，避免在核對前執行待驗證的程式碼。

```sh
python3 tools/release/attest.py verify "$EVIDENCE" --fingerprint "$EXPECTED_FINGERPRINT"
python3 tools/release/validate.py "$ARCHIVE" "$EVIDENCE" --fingerprint "$EXPECTED_FINGERPRINT"
```

公開金鑰指紋為 DER 編碼 SubjectPublicKeyInfo 的 SHA-256。驗證工具先核對指紋和 Ed25519 簽章，再檢查物料清單、所有簽署的成品、ZIP 內每個檔案和 `MANIFEST.sha256`。第二個命令還核對 SPDX 的檔案列表、每份雜湊、套件驗證碼及相依識別碼。簽章程式使用 [OpenSSL pkeyutl](https://docs.openssl.org/4.0/man1/openssl-pkeyutl/) 的原始訊息簽章。

需要檢查 JSON Schema 時，另安裝 Python 的 `jsonschema`，使用 [SPDX 2.3 官方結構檔](https://github.com/spdx/spdx-spec/blob/v2.3/schemas/spdx-schema.json)。驗證程式會先比對指定的結構檔雜湊，避免意外混用規格。

```sh
python3 tools/release/validate.py "$ARCHIVE" "$EVIDENCE" --fingerprint "$EXPECTED_FINGERPRINT" --schema "$SPDX_SCHEMA"
python3 tools/release/test_release.py --schema "$SPDX_SCHEMA"
```

## 涵蓋範圍

- [SPDX 2.3 文件](https://spdx.github.io/spdx-spec/v2.3/document-creation-information/)記錄來源 ZIP 的每一個檔案，包含清單本身。[檔案識別](https://spdx.github.io/spdx-spec/v2.3/file-information/)提供 SHA-256 及格式要求的 SHA-1 輔助欄位。成品完整性以 SHA-256 核對。
- 套件清單分開描述建置、選用模組、執行期及測試使用的項目。Rust 服務對照使用 `Cargo.lock` 內的確切版本、來源校驗和與相依關係。光譜實驗的版本只用於其專屬 Python 環境。FFTW 版本只標示本次測量條件。
- 一份來源包可能在不同電腦連結到不同系統版本。未鎖定的工具不自動填入本機版本，外部套件的授權和供應商若未核定則標 `NOASSERTION`。本清單不會枚舉使用者日後安裝的間接 Python 相依、整個 SDK 或動態載入的全部作業系統元件。
- 附帶的獨立 Libxc 轉譯包有自己的授權和檔案清單。它可以列為受簽署的附帶 ZIP，沒有合併進 F++ 的 MIT 來源包。

## 產生新的本機預覽紀錄

```sh
python3 tools/release/attest.py create "$ARCHIVE" "$PATCH" "$EVIDENCE" --include "$COMPANION"
```

程式只接受新的證據 ZIP 路徑，在私人暫存目錄建立一次性測試金鑰。私鑰留在該目錄並在完成簽署後移除。證據 ZIP 只含 `source.spdx.json`、`snapshot.json`、`snapshot.sig` 和 `preview.pem`。重新簽署會有不同指紋。要對正式維護者身分負責，仍需要維護者另行管理長期金鑰和發行管道。

## 第 12 版的完整驗證

主原始碼、從 1.3 到此版的累積補丁、證據 ZIP 及以下五份獨立檔案應在相同目錄。檔案的原名會納入簽署紀錄。

| 附帶檔案 | 對應資料 |
|---|---|
| `FPlusPlus-Self-1.4.0.zip` | F++ 純量編譯器的啟動原始碼、兩個 F++ 模組、Fortran 執行期、範例及說明 |
| `FPlusPlus-Libxc-7.2.1.zip` | 原始離線移植、C++ 對照和來源資訊，MPL-2.0 |
| `FPlusPlus-Libxc-Registry-7.2.1.zip` | [兩個套件、鎖定檔和應用程式](../../examples/libxc_package/README.md)，MPL-2.0 |
| `FPlusPlus-M5-service-times.zip` | [五批服務測試](../../benchmarks/service/README.md)的每筆延遲，含調校前和調校後的資料 |
| `FPlusPlus-CUDA-1.4.0.zip` | [NVIDIA 獨立驗證工具](../../examples/cuda/vision/KIT.md)，核對 24 個已組譯過的 PTX 來源與主包的程式檔案 |

使用已信任的驗證工具副本。`EXPECTED_FINGERPRINT` 要與發行者另外提供的公開金鑰指紋核對。安裝 GNU Fortran 或 Apple 開發工具前，就可以先用 Python 3.11 及支援 Ed25519 的 OpenSSL 驗證發行檔。

```sh
python3 -B tools/release/bundle.py "$EVIDENCE" --fingerprint "$EXPECTED_FINGERPRINT"
```

[整組核對程式](bundle.py)會逐一讀取 ZIP 內的清單，不直接解壓到磁碟。先核對簽章與每個成品的 SHA-256，再比對主專案與獨立編譯器檔案、原始移植與套件庫的 112 個模組、入口、授權和參考資料。最後核對兩個 F++ 封包與鎖定檔、SPDX 套件雜湊和版本。SPDX 中標出兩層相依和移植來源。額外的成品是獨立 ZIP，沒有把重複內容當成不同的主專案原始碼。

需要再檢查 JSON 結構時，與上方相同使用 `--schema "$SPDX_SCHEMA"`。驗證後，在已解壓的主專案執行 `python3 -B tools/report/verify.py`，可[離線重算已發布資料](../../ci/README.md)。

核對服務包時會保留原本的 `SHA256SUMS` 格式。以壓縮檔內的每筆奈秒時間重算每個程序的 P50、P99、P99.9 和最大值。五批共 1,500 個程序和 12,288,000 筆回應。最終兩批才用來判定 B06，歷史三批用於說明調校過程。

## 由獨立維護者授權發行

[外部簽署介面](publisher.py)提供可選的第二層驗證。它不會建立、讀入或儲存維護者的私鑰。首次核對時，先取得可信的工具副本和預覽金鑰指紋。以下兩個命令的使用者分別是維護者與接收者。

```sh
python3 -B tools/release/publisher.py prepare release.json "$EVIDENCE" --preview-fingerprint "$EXPECTED_FINGERPRINT"
python3 -B tools/release/publisher.py verify "$EVIDENCE" --public publisher.pem --signature release.sig --publisher-fingerprint "$TRUSTED_PUBLISHER_FINGERPRINT"
```

第一個命令會先驗證整組預覽資料，再建立一份新的**未簽署**請求。維護者檢查請求及發行檔後，可用自己的外部工具對 `release.json` 的完整原始位元組做 Ed25519 簽署，保留最後一個換行。輸出為獨立的 64 位元組簽章 `release.sig`。第二個命令只接收 [PEM 公鑰](https://docs.openssl.org/3.5/man1/openssl-pkey/)、[原始簽章](https://docs.openssl.org/3.5/man1/openssl-pkeyutl/)及透過另一個可信管道取得的公鑰 DER SHA-256。它會重建相同的請求，核對授權後再核對整組檔案。更換維護者金鑰時，需要透過可信管道另行確認新指紋。本工具沒有線上撤銷、時效或最新版本查詢服務。

這份本機預覽沒有附正式的維護者授權。自動測試僅用兩把分開產生的暫時金鑰，包含六種額外反例，保留[測試紀錄](../../compiler/fxx/results/quality/release.log)。有效的授權只表示指定金鑰簽過這份紀錄。第三方審查和實際使用仍需另外舉證。
