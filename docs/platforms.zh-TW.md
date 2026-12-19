# F++ 平台與部署驗證

[網頁版](../examples/waves/index.html) · [跨平台測試程式](../compiler/fxx/tests/platform) · [原始結果](../compiler/fxx/results/platform) · [安裝和升級](compatibility.md)

**雲端補驗**　[六組主機皆通過](cloud.zh-TW.md)。Windows Server 2025 x86-64、Windows 11 ARM64、Ubuntu 24.04 與 macOS 15.8.3 的兩種 CPU 架構均原生建置與執行。[完整紀錄](results/platforms.json)列出每組工具鏈。另有 Colab T4 的三層 CUDA 推論測試。

## 原始 M5 與本機客體紀錄

下表保留第 12 版發布時的測試方式。該批效能比較僅採原生 M5。

| 平台 | 覆蓋範圍 | 驗證形式 |
|---|---|---|
| macOS arm64 | 編譯器、CLI、數值、互動、函式庫、Metal 與指定 Core ML 範例 | [原生整合測試](../compiler/fxx/results/v14/acceptance.log) |
| macOS x86-64 | GNU 主機編譯器、12 個程式各十次、離線平行建置、快取和三代自舉 | [Rosetta 轉譯執行](../compiler/fxx/results/platform/seed-intel.log)，各代均核對 Mach-O 架構 |
| Linux arm64 | GNU 主機編譯器、語言、增量、C 介面與科學案例 | [QEMU 全系統，Alpine 3.25.1](../compiler/fxx/results/platform/linux-aarch64.log) |
| Linux x86-64 | GNU 主機編譯器、語言、增量、C 介面與科學案例 | [QEMU 全系統，Alpine 3.25.1](../compiler/fxx/results/platform/linux-x86_64.log) |
| Windows x86-64 | PE 前端轉譯、診斷、GNU Fortran 原生工具建置及輸出核對 | [Wine 11.21](../compiler/fxx/results/platform/windows-x86_64.log) 與 [原生命令測試](../compiler/fxx/results/platform/seed-windows-x86_64.log)，未測原生 Windows |
| Windows arm64 | PE 前端、Flang、LLD、原生執行檔與輸出核對 | [Wine 11.21](../compiler/fxx/results/platform/windows-aarch64.log) 與 [原生命令測試](../compiler/fxx/results/platform/seed-windows-aarch64.log)，未測原生 Windows |
| WebAssembly | 一般模式、SIMD 模式、可離線使用的互動應用 | [Node.js 數值比對](../compiler/fxx/results/platform/trials.csv)、[能量檢查](../compiler/fxx/results/platform/physics.log)及桌面與 375 像素瀏覽器操作 |
| iOS arm64 | 交叉編譯手機與模擬器核心 | [iOS 27.1 模擬器](../compiler/fxx/results/platform/simulator.txt)實際執行。未測實體 iPhone |
| Cortex-M4 | 裸機 FP32 向量核心、起始程式與連結配置 | [QEMU mps2-an386](../compiler/fxx/results/platform/embedded.log) 核對 670 個值與 20 個邊界，未測實體微控制器 |

## 預覽版 12 的主機工具

[macOS x86-64](../compiler/fxx/results/platform/cache-intel.log)、[Linux ARM64](../compiler/fxx/results/platform/cache-linux-aarch64.log) 和 [Linux x86-64](../compiler/fxx/results/platform/cache-linux-x86_64.log) 沿用上列轉譯或模擬方式。三者都會在獨立測試目錄放入一份舊檔案，核對新版未執行或取代它，再檢查第一次與第二次語法檢查、跨模式物件重用和最後的執行結果。實作見[共用腳本](../compiler/fxx/tests/platform/host_cache.sh)和[快取說明](cache.zh-TW.md)。Windows 的 CPU 啟動器使用獨立的命令腳本，未使用 POSIX 的快取目錄。

## 版本 11 起的自舉測試

六個主機組合都執行了 64 位元整數迴圈與[多檔純量編譯器自舉](../compiler/fxx/tools/bootstrap/README.md)。在 Windows 客體內，命令腳本使用 Windows 版 GNU Fortran 或 Flang 先編譯 `stage0.f90`，再讓它讀取 `seed.fplus` 和 `scanner.fplus`。把生成的 Fortran 重新建置後，再一次編譯自身，最後由重建的編譯器產生統計程式，資料 1 到 5 的總和須為 15。Windows 主機轉譯結果只統一 CRLF 行尾，其他位元組均須一致。

| 目標 | 最新結果 |
|---|---|
| macOS arm64 | [M5 的 10 組三代重建](../compiler/fxx/results/bootstrap/modules.log)及[獨立工具包驗收](../compiler/fxx/results/bootstrap/standalone.log) |
| macOS x86-64 | [Rosetta 下使用 Intel 工具鏈](../compiler/fxx/results/platform/seed-intel.log) |
| Linux arm64 / x86-64 | [ARM64](../compiler/fxx/results/platform/seed-linux-aarch64.log) · [x86-64](../compiler/fxx/results/platform/seed-linux-x86_64.log)，兩者均為 QEMU 客體 |
| Windows arm64 / x86-64 | [ARM64](../compiler/fxx/results/platform/seed-windows-aarch64.log) · [x86-64](../compiler/fxx/results/platform/seed-windows-x86_64.log)，兩者均在 Wine 執行 |

本機舊資料中只有 M5 具備原生硬體驗收。雲端另驗了 Windows CPU 工具。上述模擬測試無法證明 Windows 實機的作業系統整合、驅動或效能，也沒有推論 Intel 和其他 ARM 處理器的速度。

## 重現方法

### Apple 與 WebAssembly

```sh
compiler/fxx/tests/platform/apple.sh /tmp/fpp-apple-new --simulator
python3 examples/waves/build.py
node examples/waves/physics.mjs
```

腳本需要 macOS、Apple Clang、Rosetta、LLVM、Node.js 以及 wasm-ld 或 Rust 附帶的 rust-lld。`--simulator` 另需 Xcode 和 iOS 模擬器環境。腳本只建立和清理自己使用的臨時裝置。省略該選項即可略過 iOS。實驗程式每種模式執行十次，獨立檢查 255 個內點和 1024 步。每次使用相同種子時，五個執行環境得到相同雜湊。雜湊使用非密碼學 FNV 校驗，C 或 JavaScript 呼叫端另逐元素比對。

### macOS Intel 主機

在啟用 Rosetta 的 M5 上，用隔離環境的 [conda-forge Fortran 工具鏈](https://anaconda.org/conda-forge/fortran-compiler)編譯。安裝包採用 osx-64 和 GNU 16.2.0。測試會驗證編譯器和輸出均只帶 x86-64 機器碼，並在 Apple Silicon 上強制以 x86-64 執行。連結器發出的重複 rpath 警告保留在紀錄中，環境絕對路徑以代號替代。未測 Intel 實體主機的速度。

```sh
workspace=$(mktemp -d)
FC_INTEL=/path/to/x86_64-apple-darwin13.4.0-gfortran ci/verify.sh intel "$workspace/intel"
```

### Linux

在安裝 GNU Fortran、gcc、binutils、zsh、OpenSSL、核心命令及 C 標準函式庫開發標頭的 Linux 上執行以下腳本。編譯器和測試產物放在暫存目錄。

```sh
compiler/fxx/tests/platform/linux.sh
```

M5 實測用 QEMU 11.2 的 TCG、兩個虛擬核心、2 GiB 記憶體。以 [Alpine 官方發行檔](https://alpinelinux.org/downloads/)的 AArch64 或 x86_64 核心和最小根檔案系統開機，經客體內套件管理器驗證並使用已下載的本地套件。主機檔案系統未掛入客體，網路停用。Linux 測試涵蓋 16 個偵錯案例各十次、弦振動、雙向 C 介面、增量建置和兩個最佳化案例。檢查 ELF 的堆疊不可執行，載入區段不得同時具有寫入及執行權限。

初版 ARM64 的 GCC 套件不含 `ieee_arithmetic.mod`。現將 FP32 和 FP64 的分類分別依 8 位與 11 位指數及尾數判斷。另一個問題來自 GNU 把內部函式當回呼時產生的堆疊跳板。CPU 的七次乘法已改成直接呼叫，C 回呼移至模組層。兩個架構都重測過。另用每種架構的交叉編譯物件連結獨立 C 對照，每個環境核對 2,611,200 個值。十個種子的輸出雜湊與 macOS 原生結果吻合。這些測試沒有涵蓋所有 Linux 發行版。

第五份預覽版另在兩個隔離 Linux 環境，以 GNU、OpenSSL 3.5.10 和 SQLite 3.54.1 成功跑過記憶體、工作池、檔案、程序、一般 HTTP 及 TLS。明文和 TLS 各十個獨立用戶端。兩個客體都未連結外部網路。使用 [ARM64 紀錄](../compiler/fxx/results/system/linux-aarch64.log)與 [x86-64 紀錄](../compiler/fxx/results/system/linux-x86_64.log)檢查輸出。

新版[移植回歸](../compiler/fxx/tests/platform/portable.sh)另檢查文字與 JSON、列舉、負軸、帶狀求解、張量回傳、受管記憶體、拒絕外部介面、鎖定套件、平行建置、指定加總順序和三代自舉。[ARM64](../compiler/fxx/results/platform/seed-linux-aarch64.log) 和 [x86-64](../compiler/fxx/results/platform/seed-linux-x86_64.log) 有獨立紀錄。安裝好上述依賴後，可以執行 `ci/verify.sh linux "$workspace/linux"`。

### Windows 從原始碼建置

以下兩種做法都使用 `cmd.exe`，不需預先安裝 F++。請使用完整的 UCRT64 GNU Fortran 或 CLANGARM64 Flang 工具鏈，包含對應的連結器、標頭、程式庫和執行期。從解壓目錄選擇一條執行，使用新的短英數目錄。路徑可含空格。

```bat
ci\windows.cmd "F++ local x64"
ci\windows.cmd "F++ local arm64" --flang
```

1. [第一輪](../compiler/fxx/tools/windows/build-host.cmd)在客體內將五個 Fortran 編譯單元和啟動器建成兩支 Windows 程式，再與 M5 產生的九份參考來源比較。以 [GNU x86-64](../compiler/fxx/results/platform/source-windows-x86_64.log) 和 [Flang ARM64](../compiler/fxx/results/platform/source-windows-aarch64.log) 執行。
2. [純來源流程](../ci/windows.cmd)不帶任何預先建好的 F++ 工具或測試執行檔。每個架構都在自己的客體中建置前端、十個 F++ 程式與 Fortran 比對器，另驗兩代自舉及統計程式。測試同時要求未知名稱、禁止的原生宣告與既存輸出均被拒絕。檢查 [x86-64](../compiler/fxx/results/platform/ci-windows-x86_64.log) 及 [ARM64](../compiler/fxx/results/platform/ci-windows-aarch64.log) 原始紀錄。
3. Wine 主控台以預設字碼頁顯示中文時曾出現亂碼。修訂後由[第二個 F++ 程式](../compiler/fxx/tests/platform/inspect_observations.fplus)讀回實際檔案，核對「北站」「南站」、次數、平均值、反向切片和三個大於 2⁵³ 的整數。外層另檢查 UTF-8 位元組，沒有更動主機的字碼頁。[M5 雙後端](../compiler/fxx/results/quality/manuals.log)另驗過 LF 和 CRLF，以及每種建置各八個刻意更改的反例。

以上均為 Wine 測試，沒有使用原生 Windows 安裝。需要完整 Windows 工具鏈資訊與單純建置方式時，請參閱[操作說明](../compiler/fxx/tools/windows/README.md)。系統模組仍以 POSIX 為主。

### Windows 與嵌入式

```sh
compiler/fxx/tests/platform/windows.sh /tmp/fpp-pe-new
compiler/fxx/tests/platform/embedded.sh
```

固定核心的 Windows 腳本產生兩個架構的 valid 及 control 測試程式。每份核對 2,611,200 個值。valid 應回傳 0。control 在最後一組比對時刻意翻轉一個位元，應回傳 23。[x86-64 結果](../compiler/fxx/results/platform/windows-wine.log)與 [ARM64 結果](../compiler/fxx/results/platform/windows-arm64-kernel.log)都符合預期。

主機編譯器另見[交叉工具鏈與使用方法](../compiler/fxx/tools/windows/README.md)。兩個平台各從獨立的 Alpine 虛擬客體執行 Windows PE 程式，使用 Wine 11.21、QEMU TCG 兩個虛擬核心、8 GiB、無網路。先以 Windows 版編譯器處理九份 F++ 來源，僅統一 CRLF 行尾後，逐位元組比對 M5 的原生轉譯結果。再呼叫 [GNU Fortran 16.2.0](../compiler/fxx/results/platform/win-provider.json) 或 [Flang 23.1.8](../compiler/fxx/results/platform/msys2-compiler-arm64.sha256) 產生可執行檔並核對第十個費氏數 55。兩個架構都保留不合法名稱、禁止外部介面與已存在的輸出檔三種反例。

[首輪 ARM64 記錄](../compiler/fxx/results/platform/windows-arm64-prior.log)顯示第 200 行的浮點常數格式不同。改用明確的小數點、捨入、符號和指數寬度後，GNU 與 LLVM 的 [2,048 個位元樣本](../compiler/fxx/results/quality/literals.log)各自正確，九份 Windows 檔案均一致。測試腳本也改用附帶的 [Fortran 比對器](../compiler/fxx/tests/platform/compare.f90)，避免倚賴不同環境下的 fc 命令。兩種客體都有 Wine 起始目錄警告，ARM64 還有 32 位元系統元件警告，詳見紀錄。沒有驗收原生 Windows 服務、安裝器與多使用者環境。

裸機範例使用 LLVM、LLD 與 `qemu-system-arm`。可用 `QEMU_ARM` 指定執行檔。它在測試映像中啟用浮點硬體，使用半託管介面回報通過或失敗。這套啟動程式只供指定模擬板使用。

### 可用的交叉編譯目標

```sh
./fpp object examples/waves/step.fplus --target linux-arm64 -o step.o
./fpp wasm examples/waves/step.fplus --target wasm32-simd -o step.wasm
```

`--target` 可選 `macos-arm64`、`macos-x86_64`、`linux-arm64`、`linux-x86_64`、`windows-arm64`、`windows-x86_64`、`ios-arm64`、`ios-simulator-arm64`、`cortex-m4`、`wasm32` 與 `wasm32-simd`。只適用於可直接產生 LLVM IR 的固定形狀數值子集。可使用連續輸入區間、逐元素運算、特定尾端廣播及順序歸約。需要目標工具鏈和對應呼叫端才可連結成應用。
