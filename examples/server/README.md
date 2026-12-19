# 本機 HTTP、TLS 與 SQL 範例

[F++ 伺服器](main.fplus) · [用戶端](client.fplus) · [請求解析器](../../compiler/fxx/stdlib/http.fplus) · [資料庫](../../compiler/fxx/stdlib/database.fplus) · [服務測量](../../benchmarks/service/README.md)

這個服務只監聽 `127.0.0.1`，使用作業系統配置的連接埠。預設建立內存中的 SQLite 資料庫，含 128 筆測試資料。每次 `GET /items/0` 都以綁定參數查詢，回傳含中文的 JSON。`GET /health` 回傳健康狀態。對照組共用相同資料和 SQL，詳見基準目錄。

## 跑一筆查詢

`--services` 需要 GNU Fortran、C11、pthread、pkg-config、OpenSSL、SQLite 及 libpq 開發檔。以下命令只建立本機臨時服務。第一個參數指定新的就緒通知檔，第二個指定服務在一筆請求後關閉。

```sh
d=$(mktemp -d)
./fpp build examples/server/main.fplus --services -o "$d/server"
./fpp build examples/server/client.fplus --services -o "$d/client"
"$d/server" "$d/ready" 1 &
pid=$!
while [ ! -s "$d/ready" ] && kill -0 "$pid" 2>/dev/null; do sleep 0.05; done
"$d/client" 127.0.0.1 "$(cat "$d/ready")"
wait "$pid"
```

完整輸入依序為通知檔、目標請求數、同時連線上限、閒置毫秒、伺服器憑證、私鑰、資料庫種類、PostgreSQL Unix socket 目錄與連接埠。目標請求數為 0 時，可建立 `就緒通知檔.stop` 請求結束。伺服器會停止接受新連線，等待已排入佇列的回應送完或逾時。未送達的回應會反映在 served、completed 及 timeouts 的差異。

## 介面和責任範圍

- F++ 處理 [HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html) 的無請求內容 GET 子集。只支援 ASCII 請求首部，須有 Host，拒絕多重 Host、折行、非零 Content-Length 與 Transfer-Encoding。支援同一連線上的接續請求。這個教學服務不含公開部署所需的存取控制、完整 URI 處理或 HTTP/2。
- [平台層](../../compiler/fxx/src/system/network.inc)用非阻塞 socket 和 OpenSSL 管理握手與讀寫。macOS 預設 kqueue，可用 `FPP_POLL_BACKEND=poll` 改用可攜路徑。每個連線最多 8 KiB 接收及 16 KiB 輸出緩衝區。仍有待送資料時暫停該連線的新讀取。握手、閒置和寫出有各自的時間限制。TLS 的 WANT_READ 與 WANT_WRITE 依 [OpenSSL 非阻塞說明](https://docs.openssl.org/3.5/man7/ossl-guide-tls-client-non-block/) 重試。
- 用戶端的信任來源若為空字串就用明文。設為 `system` 時驗證系統預設信任鏈，設為憑證檔路徑時使用該信任來源。TLS 同時檢查主機或 IP。範例開啟 TLS 時最低版本設為 1.2。測試中的自簽憑證與私鑰僅存在於當次暫存目錄，套件不附私鑰。
- `database.execute` 和 `database.scalar` 分別執行單一命令及取得一列一欄。字串參數與 SQL 分開傳入。SQLite 使用 [預備敘述](https://www.sqlite.org/c3ref/prepare.html)，保留最近一個可重用的唯讀敘述，每次重新綁定參數。PostgreSQL 使用 libpq，範例只開本機 Unix socket。這兩條資料庫路徑是同步的，慢查詢仍會佔用事件執行緒。用戶端的主機名稱解析也可能阻塞。未量測遠端資料庫的網路延遲。
- 一般資源管理與原生呼叫的限制見[系統文件](../../docs/runtime.md)。不接受來自請求的 SQL 敘述或子程序命令。只在可信測試目錄和本機回送網路使用這個範例。

## 重現驗證

```sh
python3 examples/server/verify.py /tmp/fpp-http-check.csv --runs 10 --modes debug cpu llvm incremental lto
python3 examples/server/fanout.py /tmp/fpp-clients-check.csv --runs 10 --clients 512
FPP_PG_HTTP_RESULTS=/tmp/fpp-db-http-check.csv compiler/fxx/tests/system/postgres.sh
```

最後一項需要本機 PostgreSQL 工具，使用非 root 帳號及單獨的私人暫存目錄。測試會建立臨時叢集，明確關閉 TCP 監聽，驗證啟動參數，完成後只停止這個叢集。測試使用自行產生的資料。不要將臨時的本機認證設定移植至正式資料庫。

[五種模式的 SQLite 結果](../../compiler/fxx/results/system/services.csv) · [PostgreSQL 結果](../../compiler/fxx/results/system/postgres-service.csv) · [512 條並行連線](../../compiler/fxx/results/system/clients512.csv) · [可攜 poll 路徑](../../compiler/fxx/results/system/poll.csv)
