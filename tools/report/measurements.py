"""Build the self-contained M5 comparison page directly from the measured tables."""
import argparse
import csv
import json
import math
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT/"benchmarks/results"
DOC=ROOT/"docs"
cases=dict(map="逐元素融合 · FP32",dot="有序內積 · FP32",map64="逐元素 · FP64",gemm32="矩陣 128² · FP32",
           gemm64="矩陣 96² · FP64",gemm_tail="矩陣 31 × 47 × 35",batch="批次矩陣乘法",bias="偏置與 ReLU",
           permute="轉置與加法",geomean="九項幾何平均")
science=dict(matrix="矩陣乘法",fourier="傅立葉轉換",sparse="稀疏矩陣",solvers="線性求解器",simulation="振動模擬",overall="五類綜合")
prompts=dict(sky="天空",river="河流",count="計數",copy="抄寫",report="觀測報告",code="程式設計")


def rows(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def link(path):
    if not path.is_file():
        raise ValueError(path)
    return "../"+path.relative_to(ROOT).as_posix()


def point(row,value,low,high):
    result=[float(row[k]) for k in (value,low,high)]
    if not all(math.isfinite(x) and x>0 for x in result) or not result[1]<=result[0]<=result[2]:
        raise ValueError((value,result))
    return result


def line(name,note,*values):
    return dict(name=name,note=note,values=list(values))


def panel(label,headline,description,series,data,source,units="倍",interval="十次排序第 2 到第 9 筆",direction=1):
    if not data or not all(len(r["values"])==len(series)for r in data):
        raise ValueError(label)
    return dict(label=label,headline=headline,description=description,series=series,data=data,source=link(source),
                units=units,interval=interval,direction=direction)


def core(folder,label):
    source=BASE/"language"/folder/"strongest.csv"
    data=[]
    for row in rows(source):
        note=row["fastest_reference"] or "每題取較快的合格對照"
        data.append(line(cases[row["case"]],note,
                         *(point(row,k+"_relative",k+"_lo",k+"_hi")for k in ("F++GNU","F++LLVM"))))
    if len(data)!=10:
        raise ValueError("native rows")
    return panel(label,"九個原生運算核心","每項與同機最快的受測 C++ 或 Rust 實作比較。數值越高越快。1.00 倍代表與對照相同。整體挑戰值為 0.90 倍。",
                 ["GNU","LLVM"],[data[-1],*data[:-1]],source,interval="十次排序第 2 到第 9 筆")


def scientific(folder,label):
    source=BASE/"scientific"/folder/"summary.csv"
    mapping={(item["engine"],item["group"]):item for item in rows(source) if item["comparison"]=="stencil"}
    data=[]
    stat=json.loads((source.parent/"verification.json").read_text())
    for key in ("overall","matrix","fourier","sparse","solvers","simulation"):
        note="單輪最低值 "+" / ".join(f'{float(mapping[(m,key)]["worst"]):.3f}' for m in ("cpu","llvm"))
        data.append(line(science[key],note,*(point(mapping[m,key],"median","order2","order9")for m in ("cpu","llvm"))))
    counts=[stat["stencil_"+m]["both_in_same_trial"]for m in ("cpu","llvm")]
    return panel(label,"五類科學計算","使用含手寫三對角計算的對照。要求綜合達 0.90 倍且兩類達 1.10 倍。"
                 f"十輪中同時通過的次數，GNU 為 {counts[0]}，LLVM 為 {counts[1]}。矩陣與 FFT 共用 Accelerate。",
                 ["GNU","LLVM"],data,source)


def inference(folder,label):
    source=BASE/"ai"/folder/"cases.csv"
    totals={item["method"]:item for item in rows(source.parent/"summary.csv")}
    info=totals["bf16"]
    data=[line("18 組幾何平均","同一權重、批次 1，每組十次",
               *(point(info,k+"_geomean",k+"_geomean_lo",k+"_geomean_hi")for k in ("prompt","decode")))]
    records=rows(source)
    native={(r["model"],r["case"]):r for r in records if r["method"]=="native"}
    for r in records:
        if r["method"]!="bf16":
            continue
        other=native[r["model"],r["case"]]
        diff=int(other["first_difference"])
        status=f'原生最早第 {diff} 個 token 不同' if diff else '原生全同'
        data.append(line(r["model"]+"B · "+prompts[r["case"]],
                         f'{r["input_tokens"]} 個輸入 token · BF16 一致 {r["exact"]}/{r["trials"]} · '+status,
                         *(point(r,k+"_ratio",k+"_lo",k+"_hi")for k in ("prompt","decode"))))
    if len(data)!=19:
        raise ValueError("Qwen3 rows")
    lo,hi=float(info["prompt_geomean_lo"]),float(info["prompt_geomean_hi"])
    prompt_interval=f"提示處理 95% 區間 {lo:.4f}～{hi:.4f} 倍。"
    if lo<1.1<=hi:
        prompt_interval+="區間橫跨 1.10 倍，無法確認穩定快 10%。"
    return panel(label,"Qwen3 與 mlx-lm",
                 f'圖中 F++ 的 BF16 路徑共用 MLX，逐 token 一致 {info["exact"]}/{info["total"]}。'
                 f'原生混合精度一致 {totals["native"]["exact"]}/{totals["native"]["total"]}，未列入等品質速度圖。'
                 f'各組峰值 footprint 比最高 {float(info["footprint_max"]):.3f}。'
                 f'最差單輪 RSS 比為 {float(info["rss_max_pair"]):.3f}。'+prompt_interval,
                 ["提示處理","解碼"],data,source,interval="配對重抽樣 95% 區間")


def vision(folder,label):
    source=BASE/"ai"/folder/"summary.csv"
    data=[]
    for r in rows(source):
        if r["method"] not in ("cpu","llvm"):
            continue
        caption="GNU" if r["method"]=="cpu" else "LLVM"
        data.append(line(caption,f'正確率 {float(r["median_pct"]):.2f}% · 品質通過 {r["passed_quality"]}/10',
                         point(r,"step_ratio","lo","hi"),point(r,"inference_ratio","infer_lo","infer_hi")))
    return panel(label,"手寫數字分類與 PyTorch","每個種子分別選訓練及推論最快的合格 PyTorch 設定。比較十組相同初值。"
                 "F++ 的 CPU 路徑使用 Accelerate。訓練要求步速比不低於 0.90，且每組都通過品質條件。",
                 ["訓練步速","推論吞吐"],data,source,interval="配對重抽樣 95% 區間")


def services(folder,metric,label):
    source=BASE/"service"/folder/"summary.csv"
    m={(int(r["clients"]),r["case"],r["method"]):r for r in rows(source)}
    data=[]
    speed=metric=="rps"
    for c in (1,16,64):
        for task in ("health","query"):
            group=[m[c,task,k]for k in ("fpp","llvm","lto")]
            reference=group[0]["fastest_server" if speed else "best_p99_server"]
            name=("健康檢查" if task=="health" else "資料查詢")+f" · {c} 連線"
            data.append(line(name,"對照 "+reference.title()+" · 每種十次",
                             *(point(item,"paired_"+metric,"low_"+metric,"high_"+metric)for item in group)))
    return panel(label,"本機服務"+("吞吐量" if speed else "第 99 百分位延遲"),
                 "Go 與 Rust 分別取各情境中位數較佳者。"+("吞吐比越大越好，門檻為 0.90。" if speed else
                 "P99 為 F++ 延遲除以對照延遲，越小越好，門檻為 1.10。")+"每組的兩項條件都符合才算通過。",
                 ["GNU","LLVM","LTO"],data,source,direction=1 if speed else -1)


def compiler(folder,label):
    source=BASE/"scale/paired12"/folder/"summary.csv"
    lookup={(r["phase"],r["metric"]):r for r in rows(source)}
    data=[]
    for case,name in (("unchanged","未改動"),("edit","單一模組變更")):
        data.append(line(name,"重用 "+("114" if case=="unchanged" else "113")+" / 114 個單元",
                         *(point(lookup[case,method],"median","order2","order9") for method in ("single_s","batch_s"))))
    return panel(label,"20 萬行工程的重建時間","用相同的 F++ 編譯器和四個編譯工作，測量兩種模組核對流程。"
                 "無整個程式快取。每輪修改同步套用到 C++。這裡比較兩種 F++ 建置時間，數值越低越好。",
                 ["逐檔核對","批次核對"],data,source,"秒",direction=-1)


def build(out,prior_only=False):
    groups=[]
    for title,key,fn,prior,latest in (
        ("原生運算","B02",core,"series2","series12"),
        ("科學計算","B03",scientific,"series2","series12"),
        ("Qwen3","B04",inference,"qwen","qwen12"),
        ("MNIST","B05",vision,"vision","vision12"),
        ("重建時間","B07",compiler,"before-path-update","")):
        panels=[] if prior_only else [fn(latest,"預覽版 12 複測")]
        panels.append(fn(prior,"調整路徑前" if key=="B07" else "前一批實測"))
        groups.append(dict(title=title,key=key,panels=panels))
    groups.insert(4,dict(title="服務測試",key="B06",panels=[services(folder,metric,label+" · "+name)
                    for folder,label in (("release-b","第二批"),("release-a","第一批"))
                    for metric,name in (("rps","吞吐量"),("p99","P99"))]))
    html=Path(__file__).with_name("measurements.template").read_text()
    raw=json.dumps(groups,ensure_ascii=False,allow_nan=False,separators=(",",":")).replace("<","\\u003c")
    out.write_text(html.replace("%%MEASUREMENTS%%",raw))
    print("PASS",len(groups),"groups,",sum(len(g["panels"])for g in groups),"result sets")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path,nargs="?",default=DOC/"measurements.html")
    parser.add_argument("--prior-only",action="store_true",help="preview the earlier measured series only")
    opt=parser.parse_args()
    build(opt.output,opt.prior_only)
