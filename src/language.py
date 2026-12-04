import json
from pathlib import Path
from .core import intent
if __name__=="__main__":
    cases=json.loads((Path(__file__).resolve().parent.parent/"fixtures/utterances.json").read_text())
    hits=0
    for text,expected,family in cases:
        actual=intent(text)
        hits+=actual==expected
        print(f"{family:24} {expected:10} {actual:10} {text}")
    print(f"{hits}/{len(cases)} raw utterances matched")
