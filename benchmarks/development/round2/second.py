"""Use the same timer and scoring rules as round one with a new, fixed task set."""
import sys
from pathlib import Path

CURRENT=Path(__file__).resolve().parent
sys.path.insert(1,str(CURRENT.parent))
import cases
import study
import report

assert cases.HERE==CURRENT
previous=study.sources
study.sources=lambda:{**previous(),**{"round2/"+p:study.digest(CURRENT/p)for p in
                         ["cases.py","tasks.json","second.py","protocol.md"]}}
if __name__=="__main__":
    if sys.argv[1:2]==["audit"]:
        report.audit(Path(sys.argv[2]).resolve(),Path(sys.argv[3]).resolve(),True)
    else:study.main()
