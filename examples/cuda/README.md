# NVIDIA 裝置碼與 Fortran 啟動範例

`fpp nvvm` 產生針對 NVPTX 的 LLVM IR，`fpp ptx` 再透過 LLVM 產生可交給 CUDA 的 PTX。兩者都能在沒有 NVIDIA 裝置的 M5 上交叉編譯。詳見 [LLVM NVPTX 文件](https://llvm.org/docs/NVPTXUsage.html)、[NVIDIA PTX 指令集](https://docs.nvidia.com/cuda/parallel-thread-execution/)與 [CUDA Driver API](https://docs.nvidia.com/cuda/cuda-driver-api/group__CUDA__EXEC.html)。

## 建置

從本目錄執行，設定 `LLVM_BIN` 為包含 `opt` 與 `llc` 的 LLVM 工具目錄。`llc --version` 必須列出 `nvptx64`。預設為 `sm_80`，另支援 `sm_70`、`sm_75`、`sm_86`、`sm_89`、`sm_90`、`sm_100` 和 `sm_120`。最後一項使用 PTX 8.7，其餘使用 PTX 8.6。請配合支援該 PTX 和目標架構的 CUDA 工具鏈。

```sh
mkdir -p build
../../fpp nvvm map.fplus -o build/map.ll
../../fpp ptx map.fplus --target sm_80 -o build/map.ptx
```

在有相符 NVIDIA 驅動與顯卡的 64 位元 Linux 環境，可執行下列額外步驟。範例只載入剛建好的受信任模組。

```sh
ptxas -O3 -arch=sm_80 --fmad=false build/map.ptx -o build/map.cubin
gfortran -std=f2018 -O2 -ffp-contract=off -J build driver.f90 run.f90 -lcuda -o build/launch
build/launch build/map.cubin
```

[啟動器](driver.f90)把輸入複製到裝置，在一維網格執行 `fplus`，同步並取回最後一個緩衝區。每個執行緒負責一個輸出元素，以 64 位元索引檢查尾端。`buffers` 依輸入宣告順序傳入，最後是獨立的目的位址。不得重疊。這個原生介面要求呼叫端核對模組、長度、精度及元素數目，不解析第三方模組推導配置。

只支援固定形狀、單一精度種類的 FP32 或 FP64 元素運算，包含連續切片、相容後綴廣播、加減乘除和 ReLU，另可輸出兩個同精度二維輸入的矩陣乘積，支援按欄偏置和 ReLU。矩陣核心保留 K 次序，未用 Tensor Core。一般歸約和混合精度尚未開放，會有編譯診斷。程式碼生成禁止乘加收縮。

## 三層網路

[完整數值比對與裝置操作](vision/README.md)涵蓋三個可獨立組譯的分類器核心。新版支援 `export(x@w)`、`export(relu(x@w))`、`export(x@w+b)` 和 `export(relu(x@w+b))`。偏置需為與輸出欄數相同的一維向量或單列矩陣，三份輸入精度須一致。程式碼生成在矩陣加總完成後才加入偏置，沒有改變乘積累加順序。

[新版驗證](../../compiler/fxx/results/ai/ptx/vision/host.log)共 64 份小型 PTX、80 組主機索引比對及 6 組拒絕案例。加上三個網路核心共 88 份 PTX，全部都以 NVIDIA 組譯器重跑兩次。[後續在 Tesla T4](../../docs/cloud.zh-TW.md) 實測三個 sm_75 分類器核心。其餘目標僅驗組譯或主機運算。

## 前一版的五個案例

1. [M5 比對](../../compiler/fxx/results/ai/ptx/host.log)把 IR 的三個執行緒暫存器換成普通引數，保留索引、分支、存取與算術。5 個程式各用 10 種區塊大小，22,170 個輸出逐位元組比對原生 GNU Fortran。包含額外區塊、極大區塊編號、輸入與輸出界線保護。這只驗證 CPU 執行的中間碼。
2. [組譯記錄](../../compiler/fxx/results/ai/ptx/assemble.log)來自隔離的 x86-64 Linux 客體。用 [NVIDIA CUDA 12.9.86](https://pypi.org/project/nvidia-cuda-nvcc-cu12/12.9.86/) 的 `ptxas` 組譯 5 個案例乘 8 種架構，40 份都產生非空 CUBIN，兩次雜湊一致。安裝 CUDA 工具的機器可從專案根目錄以 `python3 compiler/fxx/tests/ptx/verify.py --directory build-ptx --ptxas /usr/local/cuda/bin/ptxas` 重現。
3. [主機側測試](../../compiler/fxx/results/ai/ptx/driver.log)使用明確的 C 測試替身核對 Driver API 引數、12,610 個值與 20 個錯誤處理位置。它不屬於實際啟動程式。未透過實體 NVIDIA 硬體執行，沒有 CUDA 吞吐或能耗成績。
