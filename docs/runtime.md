# F++ 的記憶體、並行與系統 I/O

[工作池示範](../examples/workers/README.md) · [系統測試](../compiler/fxx/tests/system) · [量測資料](../compiler/fxx/results/system) · [HTTP 和資料庫](../examples/server/README.md)

使用 `./fpp build program.fplus --system -o app`，或 `./fpp run program.fplus --system`。這個選項需具 C11 和 pthread 的 POSIX 工具鏈。一般數值程式不會連入這些額外依賴。`--services` 會連入系統模組、TLS 和資料庫。記憶體、通訊與網路模組的 F++ 公開介面在 [stdlib](../compiler/fxx/stdlib)，[平台層](../compiler/fxx/src/system)用 C11 存取作業系統的執行緒、同步原語、原子、原生配置、檔案描述元及函式庫 ABI。演算法、語法與主機程式產生仍由 F++ 和 Fortran 實作。

## 配置與回收

```python
import memory as m

def compute() -> Result[f64]:
    a = try(m.allocate_matrix(3,5,1,64,1))
    defer m.release_buffer(a.base)
    wrote = try(m.store(a,2,4,f64(3.25)))
    return m.load(a,2,4)

assert compute().value == f64(3.25)
assert m.allocation_stats().live_bytes == 0
print("released",m.clear_pool())
```

`allocate_buffer(bytes,alignment,reuse)` 產生清零的區塊。alignment 是 2 的冪，從指標大小到 1 MiB。reuse 為 0 使用直接配置，1 允許從相同大小與對齊的有限池重用。`allocate_matrix(rows,columns,column_major,alignment,reuse)` 會補足主軸跨度。0 是列優先，1 是欄優先。每個 FP64 元素以八個位元組存取，先檢查下標與偏移量溢位。這些資源與語言內建的數值張量分開。

每個代號包含槽位與世代。複製代號不會複製資源，`release_buffer` 只可成功一次。`borrow` 取得子範圍視窗。關閉後新存取會失敗，較早取得存取權的操作可以先完成，再釋放原記憶體。即使原槽位被重用，舊代號仍不會通過檢查。這是執行期防護。代號不是權限憑證，程序中的原生程式碼必須可信，不能代替作業系統隔離。

`set_memory_limit` 限制受管理緩衝區的資料位元組，預設 256 MiB。重用池最多保留 32 個不大於 1 MiB 的區塊，不足時清池。`clear_pool()` 立即釋放閒置資料塊。額度不含代號表、描述元、一般字串、張量、外部函式庫或執行緒堆疊。`allocation_stats()` 的配置數只計這個資料區，完整程序的峰值 RSS 另列。

## 工作執行緒與通道

```python
import threads as t

def send_square(job: t.Work) -> i64:
    q=t.Channel(job.outbox)
    done=t.send(q,job.index*job.index,1000)
    if not done.ok:
        return -1
    return 1

q=t.channel(2).value
worker=t.spawn(send_square,t.Work(0,q.handle,0,12)).value
assert t.receive(q,1000).value==144
assert t.join(worker,1000).value==1
assert t.close(q).ok
assert t.drop_channel(q).ok
```

- `spawn` 接受具體型別為 `fn[Work,i64]` 的頂層函式及按值傳遞的四個 i64 欄位。編譯器將回呼放在模組層。這個工作介面保證函式在程序內常駐。一般 C 回呼仍遵循[同步借用規則](../examples/interop/README.md)。
- 值透過有界 FIFO 傳送。`close` 禁止新寫入、喚醒等待者，剩餘資料仍能讀取。`drop_channel` 解除登記，需要先接收或明確清理未取出的訊息代號。通道滿時會限制生產者，空時消費者等待。等待時間用毫秒，0 為立即嘗試，−1 為無期限。
- `cancel` 是合作式取消。工作應定期檢查 `cancelled()`。通道阻塞、互斥鎖等待和 delay 會在等待片段間檢查取消。取消不會搶占任意外部函式。每個工作都必須呼叫 `join`，逾時可重試。兩個等待者同時 join 只有一個可取出結果。
- `fetch_add` 傳回更新前的值，溢位則不更新。`compare_exchange` 傳回 1 或 0。兩者使用循序一致的原子操作。互斥鎖不允許重入，只能由上鎖者解鎖，持有中不能銷毀。呼叫端應用 `defer` 確保解鎖。使用者仍須避免循環等待。
- 可跨執行緒傳送不可變訊息。`process.message` 建立代號，成功送出後由接收者 `consume`，傳送失敗由發送者 `drop_message`。Thread-local 的呼叫堆疊與明確的字串輸出參數避免不同工作共用回傳長度。

## 檔案與子程序

[streams.fplus](../compiler/fxx/stdlib/streams.fplus)提供分段讀寫、定位、目錄列舉、權限及種類查詢。新檔以 0600 建立，目錄以 0700 建立，實際權限受 umask 限制。一般檔案開啟不跟隨末端符號連結。每次讀寫上限 16 MiB。`copy_new` 不覆蓋既有檔案，若中途發生 I/O 錯誤可能留有部分輸出。

[process.fplus](../compiler/fxx/stdlib/process.fplus)的 `execute` 需要絕對程式路徑、字串參數列表、輸入位元組、輸出上限及逾時。使用作業系統的 posix_spawn 和雙向本機 socket。沒有隱含的 shell，輸出合併標準輸出及錯誤。程序繼承環境與目前目錄。僅執行可信程式。超限與逾時會停止仍受管理的子程序群組並回收直接子程序。它不是隔離執行環境。

## 測試與限制

```sh
compiler/fxx/tests/system/check.sh --m5
compiler/fxx/tests/system/sanitize.sh
python3 compiler/fxx/tests/system/stress.py /tmp/fpp-new-stress.csv --runs 512
python3 benchmarks/system/measure.py /tmp/fpp-new-allocation --llvm
```

[壓測](../compiler/fxx/results/system/stress.csv)按固定種子，在五種模式各啟動 512 個程序，使用 1 到 30 條工作執行緒，合計 14,748,000 筆工作。包含通道關閉、取消、同時遞增、非擁有者解鎖、過期代號與清理。這是有界測試，不能保證所有排程均無競態。[檢測腳本](../compiler/fxx/tests/system/sanitize.sh)另對平台 C 程式使用 Clang 的 [AddressSanitizer](https://clang.llvm.org/docs/AddressSanitizer.html)、未定義行為檢查和 [ThreadSanitizer](https://clang.llvm.org/docs/ThreadSanitizer.html)，並對 Flang 產生的 IR 實際插入存取檢查。沒有檢測所有第三方函式庫。

[延遲量測](../compiler/fxx/results/system/allocation/summary.csv)每輪 10,000 次，依序配置 512 到 32,768 位元組，借用、讀寫最後一位元組後釋放。每個政策和後端各十輪。GNU 的配置池將每輪底層資料區配置從 10,000 次降到 7 次，留存 65,024 位元組，P50 中位數從 333 到 312.5 ns，P99.9 從 1,083 到 1,000 ns。LLVM 的兩種政策 P50 都約 3,458 ns。量測包含檢查與回收，完整程序時間另含輸出。第一次系統時鐘過粗，[原始失敗量測](../compiler/fxx/results/system/coarse-clock/summary.csv)另存。這些數字不能代表整個執行期或服務的延遲。

## 借用範圍與自動清理

下面的函式只接收一段借用範圍。`with_buffer` 擁有配置，函式正常結束和 `try` 傳回錯誤時都會執行清理。呼叫端不需再手動釋放一次。`subview` 不能超出父範圍，切到結尾可借用零個位元組，讀寫零長度範圍會得到錯誤。

```python
import memory as mem

def write_first(view: mem.View) -> Result[i64]:
    part=try(mem.subview(view,1,2))
    ignored=try(mem.write_byte(part,0,77))
    return mem.read_byte(view,1)

result=mem.with_buffer(128,32,1,write_first)
assert result.ok and result.value==77
assert mem.allocation_stats().live_bytes==0
```

使用 `./fpp run FILE --system`。`with_matrix` 接受列數、欄數、列主序或行主序選項、對齊、重用及 `fn[MatrixStorage,Result[f64]]`。回呼傳回後，若保留了舊代號，後續存取會由執行期拒絕。參見[可直接執行的錯誤案例](../compiler/fxx/tests/system/scoped.fplus)與[原生和生成程式的檢查](../compiler/fxx/results/quality/sanitizers.log)。

這套契約依賴執行期代號、型別和界線檢查。`View` 的欄位使用一般結構，並非不可偽造的能力。原生 ABI、程序強制終止、其他函式庫持有的指標，以及任意使用者程式的同步仍需個別檢查。只需一般語言功能的程式可以用 `--deny-unsafe` 拒絕明確的原生介面及連結檔，這個選項也會拒絕包含原生宣告的記憶體模組。

## 預覽版 11 的高頻壓測

一個[常駐程式](../compiler/fxx/tests/system/soak.fplus)啟動四個執行緒，以兩個有界通道收送工作。每 128 件比對回覆集合、配置計數和存活代號。每件工作都會配置、借用、讀寫、釋放，再嘗試使用失效的借用，還會檢查整數和字串的往返轉換。結束時要求各執行緒回報的總數正確、受管配置和池留存為零、所有代號與訊息都已回收。

| 建置與負載 | 處理件數 | 底層配置次數 | 受管資料峰值 | RSS 取樣範圍 | 前／後 12 筆 RSS 中位數 |
|---|---:|---:|---:|---:|---:|
| [先前 GNU 3,600 秒，每批間隔 40 ms](../compiler/fxx/results/system/hour/summary.log) | 10,697,600 | 30 | 112 KiB | 2,368～3,056 KiB | 2,896／2,544 KiB |
| [GNU 600 秒，每批間隔 4 ms](../compiler/fxx/results/system/repeat11/cpu/summary.log) | 11,254,528 | 30 | 112 KiB | 2,480～3,232 KiB | 3,184／2,688 KiB |
| [LLVM 600 秒，每批間隔 4 ms](../compiler/fxx/results/system/repeat11/llvm/summary.log) | 11,968,000 | 30 | 100 KiB | 2,736～3,280 KiB | 3,224／2,768 KiB |

新版兩個程序同時執行，另有平台測試在跑。不能以處理件數判定兩個編譯器的相對速度。取樣每五秒一次，略去第一秒內的啟動樣本。RSS 可能受系統記憶體壓力影響，兩組取樣不構成無洩漏證明。參見 [GNU 取樣](../compiler/fxx/results/system/repeat11/cpu/rss.csv)和 [LLVM 取樣](../compiler/fxx/results/system/repeat11/llvm/rss.csv)。

[長測工具](../compiler/fxx/tests/system/soak.py)只在暫存副本調整指定的批次間隔，紀錄實際工作原始碼的 SHA-256。輸出目錄必須尚未存在。預設 GNU、3,600 秒、40 ms。下列指令同時啟動兩個副本，使用各自的編譯快取。

```sh
work=$(mktemp -d)
FPLUS_BUILD_DIR="$work/cache-cpu" nice -n 10 python3 compiler/fxx/tests/system/soak.py "$work/gnu" 600 --mode cpu --idle-ms 4 &
gnu=$!
FPLUS_BUILD_DIR="$work/cache-llvm" nice -n 10 python3 compiler/fxx/tests/system/soak.py "$work/llvm" 600 --mode llvm --idle-ms 4 &
llvm=$!
wait "$gnu"
wait "$llvm"
```

[另一組啟動測試](../compiler/fxx/results/system/repeat11/stress.csv)則是五種建置模式各啟動 512 個短程序。共處理 14,748,000 筆訊息，工作輸入和結果均與上一輪相符。兩輪使用相同種子。LTO 連結器提示以循序方式執行兩個 LTRANS 工作，測試沒有將這組執行時間用於效能排名。
