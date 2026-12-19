"""Package the measured non-dominance tables as an offline HTML document."""
import csv
import json
import math
from pathlib import Path
import sys


def render(source, output):
    groups = {}
    with source.open(newline="") as f:
        for row in csv.DictReader(f):
            series = groups.setdefault(row["pair"],{}).setdefault(row["workload"],{})
            props = json.loads(row["minimize"])
            if row["variant"] in series or not all(isinstance(x,(int,float)) and math.isfinite(x) for x in props.values()):
                raise ValueError("invalid data")
            series[row["variant"]] = [props,int(row["frontier"]),row["dominated_by"].split("|")if row["dominated_by"]else []]
    if len(groups)!=12:
        raise ValueError("missing questions")
    for sets in groups.values():
        for series in sets.values():
            for name,(cost,top,blockers) in series.items():
                lower=sorted(label for label,(other,_,_) in series.items() if
                             all(other[k]<=v for k,v in cost.items()) and any(other[k]<v for k,v in cost.items()))
                if blockers!=lower or top!=int(not lower):
                    raise ValueError((name,lower))
    text=json.dumps(groups,separators=(",",":"),allow_nan=False).replace("<",r"\u003c")
    template=Path(__file__).with_name("explorer.template").read_text()
    if template.count("__MEASUREMENTS__")!=1:
        raise ValueError("missing placeholder")
    with output.open("x") as out:
        out.write(template.replace("__MEASUREMENTS__",text))
    print("PASS",len(groups),"questions,",sum(map(len,groups.values())),"panels,",output.stat().st_size,"bytes")


if __name__=="__main__":
    render(Path(sys.argv[1]),Path(sys.argv[2]))
