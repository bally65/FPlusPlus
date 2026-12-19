# 用 F++ 編譯 F++ 程式

[可獨立使用的工具包](KIT.md) · [詞法處理](scanner.fplus) · [語法、型別檢查和程式碼生成](seed.fplus) · [啟動用 Fortran](stage0.f90) · [執行期](runtime.f90) · [三代重建測試](../../tests/bootstrap/check.py)

**這是一個能重新編譯自己、實際建置命令列應用程式的 F++ 純量編譯器。** F++ 前端會辨認詞彙、匯入同目錄的函式、檢查函式簽章與變數型別，處理運算優先順序、區塊、遞迴與提前離開，最後產生 Fortran。機器碼由 GNU Fortran 生成。日常版仍以 Fortran 支援完整的動態張量、泛型、外部介面、增量建置和裝置後端。這個範圍的自舉結果不能外推到全部功能。

## 從一個可執行的例子開始

在專案根目錄執行下列指令。需要 zsh 和 GNU Fortran，`FC` 可指定完整的編譯器路徑。所有輸出都必須使用新路徑。

```sh
work=$(mktemp -d)
./fpp self kit "$work/kit"
cd "$work/kit"
./self.sh verify
printf '# 本地讀值\n1\n2\n3\n4\n5\n' > readings.txt
./self.sh build summary.fplus -o summary
./summary readings.txt
```

範例會得到 5 筆、最小 1、最大 5、合計 15、平均 3 和母體標準差 √2。工具包也能單獨執行 `./self.sh check`、`./self.sh run`、`./self.sh emit`。工程根目錄則使用 `./fpp self` 加上相同命令。從工具包開始工作時，不需要完整的 F++ 編譯器、Python 或網路。

## 兩條可交叉檢查的重建路徑

```text
日常版 F++ → 編譯 seed.fplus + scanner.fplus → 第一代
第一代     → 翻譯兩份 F++ 原始碼 → A.f90 → GNU Fortran → 第二代
第二代     → 翻譯兩份 F++ 原始碼 → B.f90 → GNU Fortran → 第三代
第三代     → 翻譯兩份 F++ 原始碼 → C.f90
核對條件為 A、B、C 和工具包的 stage0.f90 逐位元組相同

獨立工具包 → GNU Fortran 編譯 stage0.f90 → 翻譯兩份 F++ 原始碼 → A.f90
A.f90     → GNU Fortran → 重新建置的編譯器 → 再翻譯自身 → B.f90
核對條件為 A、B 和 stage0.f90 逐位元組相同
```

翻譯時會暫時清空外部工具搜尋路徑。只有建置腳本負責叫用系統原生編譯器。`runtime.f90` 提供整數檢查、UTF-8、迴圈和 I/O，沒有剖析器或編譯器呼叫。啟動檔使用上一條路徑的新產物，讓第二條路徑能從原始碼獨立開始。若修改任一份編譯器原始碼或啟動檔，請先檢查產碼差異和重建鏈。相同的原始碼不保證二進位完全相同，也無法取代可信來源的外部核對。

```sh
./fpp bootstrap
python3 compiler/fxx/tests/bootstrap/check.py --runs 10
python3 compiler/fxx/tests/bootstrap/standalone.py --trials 100
python3 compiler/fxx/tests/v14/range64.py --m5 --seed
```

## 主分支的二進位處理

現在可以用 `bytes` 讀寫原始資料。編譯器也使用這組功能，先尋找換行位元組，再把每個完整行轉回 UTF-8。自舉測試逐代核對輸出。請參考[驗收方式與支援範圍](../../../../docs/native-tools.zh-TW.md)。

## 先前版本的 M5 結果

- [本輪重建紀錄](../../results/bootstrap/modules.log)包含 10 條獨立建置鏈、每條三代。兩份 F++ 原始碼有 844 行、34 個函式。30 份生成原始碼各為 61,396 bytes，SHA-256 皆為 `00926c8fde4282c5bc3c763c37ee28fee7dad442c7aeac8568455395c87dbfba`。另外驗了 20 個可執行案例、54 個無效來源和 10 個執行期錯誤。
- [獨立工具包](../../results/bootstrap/standalone.log)先重建編譯器，再編譯統計與遷移程式。100 組資料同時比較獨立程式、匯出 Fortran 後的程式、日常版與獨立統計結果。另有 13 組不合法輸入和 200 組文字轉換。工具拒絕覆寫既有檔案，也拒絕一份能編譯但內容不符的啟動原始碼。
- [64 位元迴圈](../../results/v14/range64.log)比較五種日常版建置與獨立編譯器。每種對照 152 組範圍，包含空範圍、跨越浮點精確表示界線、負步長、上下界與提前結束。
- [早期單檔版本的紀錄](../../results/bootstrap/chains.log)另列。早期測試曾在建置期間更新驅動檔，導致第十輪混用版本。後續皆在固定的來源副本執行。

## 用獨立編譯器做版本遷移

```sh
work=$(mktemp -d)
printf 'print(f64(-0.995))\n' > "$work/in.fplus"
./fpp migrate "$work/in.fplus" -o "$work/new.fplus" --self
./fpp migrate "$work/in.fplus" -o "$work/old.fplus" --self --preserve-1.3
./fpp run "$work/new.fplus"
./fpp run "$work/old.fplus"
```

`--self` 會讓獨立編譯器建置並執行[遷移工具](migrate.fplus)，之後交給日常版用原來的模組目錄檢查，成功才建立輸出。新版直接解析 FP64 的結果是 −0.995，保留 1.3 捨入後是 −0.99500000476837158。單獨的工具包只做文字轉換，詳細型別與語意限制見 [KIT.md](KIT.md)。
