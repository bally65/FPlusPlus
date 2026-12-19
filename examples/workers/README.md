# 多執行緒目錄統計

[主程式](main.fplus) · [獨立對照](verify.py) · [M5 原始紀錄](../../compiler/fxx/results/system/workers.csv)

從原始碼包的根目錄執行。第一個參數是要掃描的目錄，第二個是工作執行緒數，第三個是新的輸出路徑。

```sh
./fpp build examples/workers/main.fplus --system -o tally
./tally compiler/fxx/stdlib 4 stdlib.jsonl
```

每個一般檔案輸出一行 JSON，依 UTF-8 名稱排序。`bytes` 為位元組數，`newlines` 計 LF，`records` 在末尾沒有 LF 時把最後一段也算一筆，`zero_bytes` 為零位元組數。空檔案的四個數值都是 0。不進入子目錄，也不跟隨最後一層符號連結。檔案名稱需要合法 UTF-8，內容可為二進位資料。目錄列舉與開檔分開執行，掃描中途移動檔案會導致遺漏或讀取錯誤，請使用固定的輸入目錄。

工作池由 F++ 實作。資料經過兩個有界通道，最多有兩倍工作執行緒數的待處理任務。每個工作者用 64 KiB 讀取區塊。主程式保留檔名與結果以便排序，因此總記憶體仍隨檔案數增加。最多使用 32 條工作執行緒。這份範例把所有報告合併寫入新檔，仍受 `FPP_MAX_TEXT_BYTES` 約束。

測試命令 `python3 examples/workers/verify.py /tmp/fpp-tally-new.csv`。測試程式自行建立暫存檔案和符號連結，逐檔用 Python 核對結果並比對原始輸出雜湊。每種建置模式十次，含 1、2、4、8、16 和 32 條工作執行緒。每次 86 個檔案合計 2,000,372 位元組。另檢查空目錄和拒絕覆蓋現有檔案。
