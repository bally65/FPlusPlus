"""Synthetic stress and domain-aware inputs for the translated formulas."""
from pathlib import Path
import argparse,csv,hashlib,json,random


def create(project,folder,seeds,domain=False):
    with (project/"functions.tsv").open() as f:
        funcs=list(csv.DictReader(f,delimiter="\t"))
    eel={row["id"] for row in funcs if row["symbol"].startswith("eel_")}
    slots=json.loads((project/"fields.json").read_text())
    folder.mkdir(parents=True,exist_ok=False)
    with (folder/"inputs.csv").open('w',newline="") as index:
        w=csv.writer(index,lineterminator="\n")
        w.writerow(["seed","rows","columns","sha256"])
        for seed in seeds:
            r=random.Random(341205+seed)
            path=folder/f"test{seed}.csv"
            defaults={"p->cam_alpha":.25,"p->cam_beta":.375,"p->cam_omega":.125,
                      "p->zeta_threshold":2.**-42,"p->dens_threshold":2.**-40}
            coeffs=[0.]*len(slots)
            for name,position in sorted(slots.items()):
                coeffs[position-16]=defaults.get(name,r.randint(48,660)/1024)
            suffix=","+",".join(format(x,".17g")for x in coeffs)if coeffs else ""
            with path.open("w",encoding="ascii",newline="\n") as out:
                for row in funcs:
                    # Sample positive interior points and keep 1+z and 1-z
                    # coherent. Free coefficients are numerical test data.
                    z=r.randint(-475,475)/1024
                    nums={"z":z,"zeta":z,"opz":1+z,"omz":1-z,"rs":r.randint(580,2471)/1024}
                    inputs=[nums.get(n,r.randint(82,866)/1024)for n in row["arguments"].split(",")]
                    tail=suffix
                    if domain:
                        # These domains have different meanings for z and zeta.
                        # The EEL coefficients are taken from src/mgga_x_eel.c.
                        symbol=row["symbol"]
                        if symbol=="hjs_f1_core_k":
                            inputs[1]=max(abs(z),1./1024)
                        if symbol=="tpss_fxnum_core_k":
                            inputs[1]=max(abs(z),1./1024)
                        if symbol.startswith("pbe_c_erf_gws_") and "e" in row["arguments"].split(","):
                            index_e=row["arguments"].split(",").index("e")
                            inputs[index_e]=-abs(inputs[index_e])/8
                        if symbol.startswith("eel_") or eel.intersection(row["children"].split(",")):
                            c=coeffs.copy()
                            for field,value in (("c",4.759279),("x0",0.14118847627290322299),("a0",3.0)):
                                key="params->"+field
                                if key in slots:c[slots[key]-16]=value
                            if symbol=="eel_k_k":inputs[0]=3.
                            tail=","+",".join(format(x,".17g")for x in c)
                    assert 0<len(inputs)<=16
                    inputs.extend([0.]*(16-len(inputs)))
                    out.write(",".join(format(x,".17g")for x in inputs)+tail+"\n")
            w.writerow([seed,len(funcs),16+len(slots),hashlib.sha256(path.read_bytes()).hexdigest()])


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("project",type=Path)
    parser.add_argument("folder",type=Path)
    parser.add_argument("--trials",type=int,default=10)
    parser.add_argument("--domain",action="store_true")
    parser.add_argument("--start",type=int,default=1)
    a=parser.parse_args()
    if min(a.start,a.trials)<1:parser.error("start and trials must be positive")
    create(a.project,a.folder,range(a.start,a.start+a.trials),a.domain)
