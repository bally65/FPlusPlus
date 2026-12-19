"""Generate a standalone, local HTML view of the 48-row acceptance register."""
from pathlib import Path
from collections import Counter
import csv
from html import escape as esc
import re

ROOT=Path(__file__).resolve().parents[2]
DOC=ROOT/"docs"
groups={"L":"語言與編譯器","S":"系統與平台","A":"AI 與裝置","E":"開發工具","B":"量化門檻","V":"代表性工程"}
states={"局部達標":"ok","部分完成":"part","未達標":"miss","未驗收":"open"}


def make():
    with (DOC/"acceptance.tsv").open()as f:
        raw=list(csv.reader(f,delimiter="\t"))[1:]
    if len(raw)!=48 or len(set(r[0]for r in raw))!=48:raise ValueError("expected 48 unique entries")
    tally=Counter(r[4]for r in raw)
    score=(tally["局部達標"]+.5*tally["部分完成"])/48*100
    cards=[]
    for key,label,threshold,goal,stage,note,link in raw:
        if not re.fullmatch("[LSAEBV][0-9]{2}",key):raise ValueError(key)
        if link!="—":
            file=(ROOT/link).resolve()
            if not file.is_relative_to(ROOT)or not file.is_file():raise ValueError(link)
            target=f'<a class="evidence" href="../{esc(link)}">查看證據 <span aria-hidden="true">↗</span></a>'
        else:target='<span class="hint">尚無獨立證據檔</span>'
        detail=""
        for heading,col in zip(("判定門檻","比較對象") if key[0] in "BV" else ("原始缺口","要求"),(threshold,goal)):
            if col:detail+=f"<div><dt>{heading}</dt><dd>{esc(col)}</dd></div>"
        cards.append(f'''<details class="entry {states[stage]}" id="{key}" data-area="{key[0]}" data-status="{states[stage]}">
<summary><span class="id">{key}</span><span class="title">{esc(label)}</span><span class="tag">{esc(stage)}</span><span class="angle" aria-hidden="true"></span></summary>
<div class="body"><p>{esc(note)}</p><dl>{detail}</dl>{target}</div></details>''')
    nav="".join(f'<option value="{k}">{esc(name)}</option>'for k,name in groups.items())
    marks="".join(f'<span class="{states[r[4]]}" title="{r[0]} {r[4]}"></span>'for r in raw)
    legend="".join(f'<li class="{code}"><i></i>{name} <b>{tally[name]}</b></li>'for name,code in states.items())
    opts="".join(f'<option value="{code}">{name}（{tally[name]}）</option>'for name,code in states.items())
    tokens={"SCORE":f"{score:.1f}%","NAV":nav,"CARDS":"\n".join(cards),"MARKS":marks,"KEY":legend,"OPTIONS":opts,
            "SCOPED":str(tally["局部達標"]),"TODO":str(48-tally["局部達標"])}
    html=Path(__file__).with_name("template.html").read_text()
    for key,text in tokens.items():html=html.replace("%%"+key+"%%",text)
    if re.search("%%[A-Z]+%%",html):raise ValueError("unfilled template")
    (DOC/"checklist.html").write_text(html)
    print(len(raw),"entries",tokens["SCORE"],dict(tally))


if __name__=="__main__":make()
