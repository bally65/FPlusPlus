# 完全離線的 F++ 套件範例

[專案](app/main.fplus) → [geometry 1.1.0](geometry/geometry.fplus) → [distances 1.0.1](units/distances.fplus)

計算兩條直角邊長為 3,000 和 4,000 毫米的矩形對角線，結果為 5 公尺。兩個小函式包都採 MIT 授權。這裡的 registry 是本機檔案目錄，沒有網路服務或安裝時執行的腳本。

從原始碼包的根目錄執行。範例先複製到獨立暫存目錄，不改動來源。

```sh
work=$(mktemp -d)
cp -R examples/local_packages/app "$work/demo"
./fpp pack examples/local_packages/units --registry "$work/shelf"
./fpp pack examples/local_packages/geometry --registry "$work/shelf"
./fpp vendor "$work/demo" --registry "$work/shelf"
mv "$work/shelf" "$work/disconnected"
./fpp verify "$work/demo"
./fpp run "$work/demo/main.fplus" --locked --offline
```

專案已附 [fpp.lock](app/fpp.lock)。對還沒有鎖定檔的專案，在套件庫可讀時使用 `fpp lock DIR --registry PATH`，產生鎖定檔並複製選定的封包。依賴若有更新，需要明確加 `--update` 才能改變現有鎖定檔。`vendor` 僅還原鎖定檔中指定的版本和雜湊。將專案原始碼、`fpp.pkg`、`fpp.lock` 及 `.fpp/store` 一起帶到另一台機器，便能在已裝好工具鏈的環境離線建置。

## 描述檔

```text
package geometry 1.1.0
license MIT
module geometry
require distances ^1.0.0
```

- 套件和模組名稱使用小寫英文字母開頭，接小寫英文字母、數字和底線，最多 96 個字元。`module abc` 只帶入同目錄的 `abc.fplus`。打包另需非空 `LICENSE`。版本只接受三段非負整數，不支援預發行標籤。
- `1.0.0`、`=1.0.0` 要求相同版本。`^1.2.3` 限於相同主要版本，`^0.2.0` 限於 0.2，`^0.0.1` 僅接受 0.0.1。`~1.2.3` 限於 1.2。以上範圍都包含下界。也接受 `>=1.0.0,<2.0.0` 或 `*`。
- [解析器](../../compiler/fxx/src/packages/resolve.f90)每次按字母順序選下一個相依套件，由較新版本往下嘗試，遇到衝突回溯。每個名稱只能選一個版本。預設最多 2,048 個套件、200,000 次嘗試，可用 `FPP_MAX_PACKAGES` 和 `FPP_MAX_CHOICES` 調整。相依循環、找不到版本、模組重名都會被拒絕。
- `pack` 將資料寫成確定格式，內容依序為版本記號、原始描述檔、授權與宣告的 F++ 模組。每一段前面有 10 位十進位長度。封包不含時間戳或本機路徑。相同名稱和版本無法用不同內容覆寫。
- [SHA-256](../../compiler/fxx/src/packages/digest.f90)用 Fortran 實作。`verify` 重新核對相依圖和每份封包的內容，`--locked` 或 `--offline` 建置前會先驗證並展開到私人暫存目錄，不依賴原始 registry。使用前需自行信任專案的鎖定檔與套件作者。單獨的雜湊無法確認作者身分。載入含 `unsafe` 宣告的程式碼仍須遵守一般原生函式的信任界線。

## 可重現性

[驗證記錄](../../compiler/fxx/results/packages/registry.log)含打亂順序、互斥版本、破損封包和重複套件的測試。代表程式在同一台 M5 使用 GNU Fortran 的非偵錯 CPU 模式，分別在兩個不同來源目錄共建置十次，十份二進位檔位元組相同。這項結果只涵蓋該測試程式和工具鏈，不代表更換 SDK、外部函式庫或架構後仍能產生相同檔案。
