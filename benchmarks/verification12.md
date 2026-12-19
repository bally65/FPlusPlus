# F++ 1.4 預覽版 12 複測條件

這份紀錄固定測量方法，保留舊資料和後續測量。所有速度比較限定同一台 M5 32 GiB。新的正式計時與本專案的虛擬機、整合檢查、平行重建分開執行。macOS 及其他應用可能仍有背景活動。每次重複執行時記錄完整結果。不同版本、不同模式和不同精度分開判讀。

## 重建與啟動

- [命令列啟動](language/host_cache.py)以預覽版 11 的乾淨副本對照。各自使用新的編譯快取，先建置工具，每個項目暖機兩次。30 輪各隨機排列五種命令，固定種子 87121。測量包含新程序啟動、前端、必要的語法檢查、執行和退出。額外的 `check --cache` 只在新版本提供。執行輸入相同，完整輸出需相同。最慢時間和 30 輪排序第 2、29 筆另列。
- [大型建置](scale/batch.py)固定使用 Libxc 7.2.1 非官方移植和測試資料 101。每次十輪，兩個模式、兩種編輯情況，每輪交替先後順序。先做一次準備建置。比較相同應用的逐檔和批次核對，不開啟完整程式快取。編輯 `unit000` 的第一個輸出時，在對照的 C++ 同位置加入相同數字。目標是確認相依結果逐位元相等，兩個模式只需各重建一個編譯單元，並完整量出耗時差異。
- [產物比對](language/translation_match.py)核對九個 GNU 數值核心的 Fortran 來源和 LLVM 物件檔。比較上一版和本版的相同輸入。[整個執行檔的測試](../docs/reproducible.zh-TW.md)另外比較不同路徑的成品。

```sh
dir=$(mktemp -d)
python3 -B benchmarks/language/host_cache.py "$PRIOR_SOURCE" "$dir/startup12"
python3 -B benchmarks/language/translation_match.py "$PRIOR_SOURCE" "$dir/translation.csv"
python3 -B benchmarks/scale/batch.py "$LIBXC_SOURCE" "$dir/paired12"
```

## 原生和科學運算

B02 原生部分沿用[九組語言對照](language/README.md)，每組與 C++ 或 Rust 的最快合格實作比較。B03 依照[第 11 版數值流程](scientific/verification11.md)，採納事先知道矩陣結構的手寫對照。先以原第二批的種子 970101 到 970110 重播輸入，每個計時區間縮短到四次，只比對結果。再換用 981201 到 981210，每個區間 96 次，保留全部十輪和所有方法。以 5 類等權幾何平均 0.90 倍及至少兩類 1.10 倍為門檻。矩陣和 FFT 使用 Accelerate。

```sh
FPP_RUST=1 ./benchmarks/language/run.sh "$dir/machine"
python3 benchmarks/scientific/run.py "$dir/replay-app" "$dir/replay12" --fftw "$FFTW" --start 970101 --runs 10 --repeat 4
python3 benchmarks/scientific/summary.py "$dir/replay12"
python3 benchmarks/scientific/run.py "$dir/check-app" "$dir/series12" --fftw "$FFTW" --start 981201 --runs 10 --repeat 96
python3 benchmarks/scientific/summary.py "$dir/series12"
```

## 模型和硬體

- B04 依照[Qwen3 預先固定的權重摘要和六項輸入](../examples/qwen/cases.py)。0.6B、1.7B、8B 三個模型各做十輪，最多 96 個新 token，採用原先的順序種子 347871。每輪比較 mlx-lm、F++ 呼叫 MLX 的 BF16 路徑與獨立的 Fortran／Metal 混合精度路徑。總計 540 個程序，速度、峰值和第一個分歧都必須保留。只有品質相同的路徑可以用來評估等精度速度。
- 依照[原本的判定](../examples/qwen/summarize.py)，每組 prefill 與 decode 的中位數皆至少 0.90 倍，兩階段中至少一個跨案例的幾何平均達 1.10 倍。逐組十輪的各自最大記憶體比最高為 1.10。另列最差單次配對，顯示此判定與要求每輪都通過的差別。
- B05 依照[MNIST 訓練規則](../examples/vision/protocol.md)，使用原先十組初始化與資料排列、八種方法和順序種子 84651。對每組最快的合格 PyTorch 方法比較步速，同時要求步速中位數達 0.90 倍及十組品質達標。核對 GNU 和 LLVM 權重摘要、每一份存檔重播及各框架獨立訓練時的分類差異。
- [異質運算檢查](../examples/heterogeneous/check.py)使用已匯出的寬網路及 10,000 張測試影像，另測 12 種配置與錯誤情境。硬體同步和整機能量仍需用[原始硬體取樣](../examples/heterogeneous/README.md)和[功耗程序](../examples/heterogeneous/power.md)解讀。不能把分類相同當成新的實體裝置重疊證據。

先依[推論說明](../examples/qwen/README.md)和[訓練說明](../examples/vision/README.md)準備相同的本地環境。下列命令分別從各範例目錄執行。可使用不同的虛擬環境。`dir` 應為新的絕對目錄。

```sh
# examples/vision
TORCHINDUCTOR_COMPILE_THREADS=1 python3 compare.py "$DATA" "$dir/vision12" --built build --trials 10 --seed 84651
python3 summarize.py "$dir/vision12"
# examples/qwen
python3 verify.py
python3 run.py "$dir/qwen12" --methods mlx bf16 native --trials 10 --limit 96 --seed 347871
python3 summarize.py "$dir/qwen12"
```

量測包只保存公開測試題、token、分類和權重的雜湊、時間、計數和試驗設定。沒有包含實際模型權重或資料集。
