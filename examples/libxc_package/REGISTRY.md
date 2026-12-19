# F++ · Libxc 7.2.1 離線套件範例

這是 F++ 專案對 Libxc 7.2.1 的非官方轉譯。完整的 F++ 應用只直接依賴一份包含 111 個模組的 `libxc_helpers` 套件。套件再依賴 `xc_primitives`，後者會呼叫系統數學函式庫。這些公式用於驗證大型建置與精度，只涵蓋選出的 2,115 個數學輔助函式。沒有移植完整 Libxc API、材料資料庫或第一原理計算流程。

## 操作

需要 F++ 1.4 預覽工具鏈、zsh 和 GNU Fortran。從這份工具包根目錄執行。將第二行的工具路徑改為已驗證來源中的絕對路徑。腳本會使用新的暫存目錄、四個編譯工作及兩個鎖定的本地套件。

```sh
shasum -a 256 -c MANIFEST.sha256
./run.sh /path/to/FPlusPlus/fpp
```

程式先從 `registry` 取得鎖定版本，再以 `--offline --locked` 建置。完成後執行示範資料，與 `demo/expected.txt` 做逐位元組比較。兩份輸出若只差在文字排版，仍會被這個快速檢查視為失敗。另可用完整 F++ 來源中的 `benchmarks/scale/validate.py` 做 FP64 數值比對。

## 來源與授權

- [上游原始碼](https://gitlab.com/libxc/libxc/-/archive/7.2.1/libxc-7.2.1.tar.bz2)及 `COPYING` 記錄來源與 MPL-2.0 授權。保留 `AUTHORS`、`NOTICE`、`functions.tsv` 和 `provenance.tsv`。
- `source` 提供可閱讀的 F++ 公式及共用數學操作。`app/main.fplus` 為執行入口。`registry` 只有 F++ 套件來源，不含預編譯程式或模型權重。`app/fpp.lock` 記錄兩份封包的 SHA-256。
- 這兩份套件由 F++ 專案為移植試驗建立。上游沒有參與本次移植、簽署或驗收。使用前請確認來源及授權。

## English

This is an unofficial, separately distributed port of 2,115 Libxc mathematical helpers, licensed under MPL-2.0. The portable archive includes the readable source, author and provenance files, two deterministic packages, a locked application, test input and reference output. The primitives package calls native math functions. Verify the manifest and run `./run.sh /path/to/FPlusPlus/fpp` from the unpacked directory. The application requires the complete F++ toolchain. It does not implement the full Libxc API.
