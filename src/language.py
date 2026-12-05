import argparse
import json
from pathlib import Path
from .core import intent
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("corpus",type=Path,nargs="?",default=Path(__file__).resolve().parent.parent/"fixtures/utterances.json")
    cases=json.loads(parser.parse_args().corpus.read_text())
    hits=0
    for text,expected,family in cases:
        actual=intent(text)
        hits+=actual==expected
        print(f"{family:24} {expected:10} {actual:10} {text}")
    print(f"{hits}/{len(cases)} raw utterances matched")
