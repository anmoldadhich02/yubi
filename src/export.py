"""Export every supported control setting from the actual engine for offline presentation."""
import json
from pathlib import Path
from .challenge import challenge, experiment

def export():
    proofs={}
    for r in range(11):
        for receipt in (0,1):
            for coverage in (0,1):
                proofs[f"{r},{receipt},{coverage}"]=challenge(r,bool(receipt),bool(coverage))
    data=dict(proofs=proofs,holds={w:experiment(w) for w in range(0,101,10)})
    page=Path(__file__).with_name("evidence.html").read_text()
    return page.replace('id="snapshot">null','id="snapshot">'+json.dumps(data,separators=(",",":")))

if __name__=="__main__":
    Path("CallProof-Demo.html").write_text(export())
