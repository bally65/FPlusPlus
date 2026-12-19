# 使用兩個離線套件建置 Libxc 公式應用

[套件描述](helpers.pkg) · [鎖定檔](registry.lock) · [重建腳本](build.sh) · [建置結果](../../benchmarks/results/scale/registry11/offline.log) · [逐次核對](../../benchmarks/results/scale/registry11/trials.csv)

將[先前轉譯的 Libxc 工程](../../benchmarks/scale/README.md)改成只有一個入口檔的應用。程式依賴 `libxc_helpers 7.2.1`，內含 111 個公式模組。這一包依賴 `xc_primitives 1.0.0`，用來呼叫系統數學函式。兩包都由本專案準備，來源和上游的使用關係分開說明。這項試驗能驗證第三方原始碼的移植與套件交付，不能推論 Libxc 團隊使用或維護 F++。

```text
app/main.fplus
   └── libxc_helpers 7.2.1    111 份 F++ 模組
          └── xc_primitives 1.0.0    1 份 F++ 模組，連結系統數學函式
```

## 已驗證的結果

1. 從另外提供的 `FPlusPlus-Libxc-7.2.1.zip` 核對 ZIP 的 SHA-256 和其中 353 份來源與資料檔。以同一份[打包程式](../../compiler/fxx/src/packages/archive.f90)分別製作兩次，兩個 12,862,886 bytes 的 `libxc_helpers` 封包完全相同。
2. 使用 `fpp lock` 選出兩個版本，再將鎖定檔和入口程式拷貝到新目錄。`fpp vendor` 還原後移開原始套件庫。`fpp verify` 核對相依圖。`--deny-unsafe` 仍能在第二層相依找到原生宣告並以 [FPP1404](../../benchmarks/results/scale/registry11/boundary.log) 拒絕。正常建置會用到這些經檢查的數學函式。
3. [四個平行工作](../../benchmarks/results/scale/registry11/compile.log)讀取 113 份來源、產生 114 個編譯單元。第二次啟動[命中整個專案快取](../../benchmarks/results/scale/registry11/reuse.log)，可執行檔完全相同。GNU 提示一個極小常數乘積下溢，與先前的大專案紀錄一致。
4. 用第 101 到 110 組資料重新執行，以原始 C++ 對照程式與新 F++ 套件程式逐一計算。2,115 個函式的 [284,440 個有限數值](../../benchmarks/results/scale/registry11/verification.json)全部逐位元相同。同時對照本次與上一版的 F++ 文字輸出，十組均完全相同。這份[重播紀錄](../../benchmarks/results/scale/registry11/comparison.log)只檢查正確性，建置速度仍請使用正式的十輪比較。
5. 此處保留原本的定義域範圍。早期壓力輸入的 3,266 筆非有限值仍收錄於[原始試驗](../../benchmarks/results/scale/official/stress/verification.json)。

## 操作

拿到 `FPlusPlus-Libxc-Registry-7.2.1.zip` 時，先解壓後依照裡面的說明執行 `./run.sh /path/to/FPlusPlus/fpp`。要從前一份獨立轉譯包建立新的離線套件庫，可以從 F++ 根目錄執行下列命令。輸出路徑必須尚未存在。

```sh
work=$(mktemp -d)
examples/libxc_package/build.sh /path/to/FPlusPlus-Libxc-7.2.1.zip "$work/project"
cmp examples/libxc_package/registry.lock "$work/project/fresh/fpp.lock"
examples/libxc_package/export.sh "$work/project" "$work/registry.zip"
```

`--prepare-only` 可略過全量編譯，只製作、解析及驗證套件。製作腳本會拒絕與指定版本不符的輸入 ZIP。若需要另一上游版本，應獨立重做移植審核與對照。

完整轉譯資料依其原授權 MPL-2.0 另行封裝，附帶來源、改寫說明和作者紀錄。MIT 主專案只包含整合工具、套件描述、鎖定檔及測量結果。此範例與上游正式 Libxc API 不等價。
