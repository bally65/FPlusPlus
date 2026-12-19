# B06 · 本機服務的吞吐量與尾端延遲

[F++ 服務](../../examples/server/main.fplus) · [Go 標準 HTTP](go/server.go) · [Rust Hyper](rust/src/main.rs) · [請求與驗證](client/check.go) · [量測驅動](run.py) · [工具版本](../results/service/system.txt)

## 測量範圍

以本機 127.0.0.1、HTTP/1.1 持久連線及每條連線同一時間一個請求進行。F++ 和 Rust 各用單一事件執行緒，Go 伺服器用 `GOMAXPROCS=1`，獨立送測程序用 `GOMAXPROCS=4`。此設定約束應用層並行度。沒有鎖定實體核心、固定 CPU 頻率或禁止語言執行期開啟輔助執行緒。完整程序的 CPU 時間與峰值 RSS 均保留。F++ 雖使用應用層的單一迴圈，仍連入平台 C、SQLite、OpenSSL 和 libpq。

每一批各跑 300 個獨立服務程序。五種模式、兩種工作、三種連線數各重複十次。每條連線先暖機 24 筆，接著每個程序總計送出 8,192 筆計時請求。計時包含客戶端寫入、回送、標頭解析和內容檢查，未含開機與建立連線。啟動時間另列。這是封閉迴路測量，沒有模擬開放式到達流量。

- 健康檢查取回固定的 JSON。
- SQLite 查詢每次重新綁定參數、讀取測試資料，再由 SQLite 產生 JSON。三方都只重用預備敘述，不跳過資料庫。Go 與 Rust 使用[相同 SQLite 介面](lookup.c)。F++ 使用通用資料庫模組。所有版本都檢查每次 HTTP 狀態、Content-Length 和回應位元組。另有獨立的 TLS 和 PostgreSQL [功能測試](../../examples/server/README.md)，不併入這份速度結果。

採每種負載下吞吐量中位數最高的 Go 或 Rust 為速度對照，另選 P99 中位數最低者為延遲對照。逐試驗編號相除後再取十個配對比值的中位數。P99 在各程序按最近秩計算。高低範圍取第二和第九小的配對比值，樣本有限且同機調校，請視為描述統計。吞吐量需至少 90%，P99 需不超過 110%，失敗率不能較高。

## 最終數據

[批次 A](../results/service/release-a/summary.csv)與[批次 B](../results/service/release-b/summary.csv)使用同一批程式與不同執行順序，合計 4,915,200 筆計時請求，錯誤數為 0。表格列出 GNU 主機後端，欄內依序為 A 和 B 的中位數。

| 工作 | 連線 | 每秒完成 | P99 μs | 吞吐量比 | P99 比 |
|---|---:|---:|---:|---:|---:|
| 健康 | 1 | 65,918 / 65,762 | 19.54 / 20.06 | 101.0% / 100.8% | 96.0% / 94.7% |
| 查詢 | 1 | 58,735 / 58,902 | 25.42 / 25.17 | 95.4% / 95.0% | 103.8% / 105.1% |
| 健康 | 16 | 231,592 / 233,018 | 123.40 / 124.96 | 101.0% / 101.6% | 99.2% / 98.3% |
| 查詢 | 16 | 210,229 / 208,379 | 122.79 / 123.92 | 97.4% / 96.2% | 100.1% / 99.9% |
| 健康 | 64 | 231,354 / 233,629 | 370.96 / 367.10 | 101.1% / 101.4% | 99.9% / 100.9% |
| 查詢 | 64 | 211,762 / 211,722 | 412.02 / 415.33 | 97.4% / 97.7% | 99.7% / 109.2% |

兩次的 GNU 與 GNU LTO 各六項配對中位數通過。單次啟動和描述區間仍可能超出門檻。LLVM 的最低吞吐比約 82.8%，最高 P99 比約 119.3%，兩批各有三項未通過。第一批及第二批的[全部程序 A](../results/service/release-a/runs.csv)、[全部程序 B](../results/service/release-b/runs.csv)包含 P99.9、最差值和記憶體。此結果沒有證明網際網路、TLS 或其他資料庫負載都能達標。

[初版](../results/service/baseline/summary.csv)的查詢和序列化是分開執行的，每次都準備敘述。之後三方改為重用預備敘述並由資料庫產生 JSON。F++ 新增固定文字折疊、少複製的回傳、Darwin 的事件通知及連續文字串接最佳化。[中間版 A](../results/service/queue/summary.csv)曾經通過，但[中間版 B](../results/service/queue-repeat/summary.csv)的 64 連線查詢 P99 比為 110.8%，仍超出門檻。多個變更同時進入新版，不能把差異完全歸因於單一技術。

## 重現

```sh
python3 benchmarks/service/run.py /tmp/fpp-service-a --include-all --seed 521379
python3 benchmarks/service/run.py /tmp/fpp-service-b --include-all --seed 631021
python3 benchmarks/service/check.py /tmp/fpp-service-a /tmp/fpp-service-b
```

另需 Go、Rust、Cargo、本機 C 工具及資料庫和 TLS 標頭檔。第一次 Cargo 建置會依 Cargo.lock 取得依賴。Go 使用 [net/http](https://pkg.go.dev/net/http)，Rust 使用 [Hyper HTTP/1 builder](https://docs.rs/hyper/latest/hyper/server/conn/http1/struct.Builder.html) 與 Tokio current-thread 執行器。原始每筆延遲使用 gzip 壓縮，依 runs.csv 次序連續寫入有號小端 64 位整數奈秒值，另外放入 `FPlusPlus-M5-service-times.zip`。[逐筆重算紀錄](../results/service/verification.log)含五批結果。
