import argparse
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from .challenge import challenge, examine, experiment
from .stream import ScopedStream
from .core import Auditor
from .replay import WORDS, audit, read_trace, reduce_trace, simulate

ROOT=Path(__file__).resolve().parent.parent

class Handler(BaseHTTPRequestHandler):
    def reply(self,data,typ,status=200):
        self.send_response(status)
        self.send_header("Content-Type",typ)
        self.send_header("Content-Length",str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path=urlsplit(self.path).path
        files={"/challenge":("src/evidence.html","text/html; charset=utf-8"),"/":("src/judge.html","text/html; charset=utf-8")}
        if path not in files: return self.send_error(404)
        filename,typ=files[path]
        self.reply((ROOT/filename).read_bytes(),typ)

    def do_POST(self):
        try:
            size=int(self.headers.get("Content-Length","0"))
            if not 0<size<=1_000_000: raise ValueError("invalid request size")
            body=json.loads(self.rfile.read(size))
            if self.path=="/proof":
                result=challenge(**body)
            elif self.path=="/hold":
                result=experiment(**body)
            elif self.path=="/audit":
                if not isinstance(body,list): raise ValueError("expected event array")
                result=audit(body)
            elif self.path=="/simulate":
                if not isinstance(body,dict): raise ValueError("expected settings")
                arrival,commit=body.get("arrival",75),body.get("commit",100)
                protected,words=body.get("protected",True),body.get("words",WORDS)
                if any(type(t) is not int or not 50<=t<=200 for t in (arrival,commit)) or type(protected) is not bool or not isinstance(words,str): raise ValueError("invalid settings")
                result=simulate(protected,arrival,commit,words)
            else: return self.send_error(404)
            self.reply(json.dumps(result).encode(),"application/json")
        except (ValueError,TypeError) as err: self.reply(str(err).encode(),"text/plain",400)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=["demo","audit","reduce","stream","evaluate","prove"])
    p.add_argument("path",nargs="?")
    p.add_argument("--port",type=int,default=8765)
    p.add_argument("--code",default="cancellation-claim")
    p.add_argument("--updates", action="store_true", help="stream replacement findings for the affected call and account")
    p.add_argument("--journal", type=Path, help="durable SQLite event history for stream --updates")
    args=p.parse_args()
    if args.journal and not args.updates:
        p.error("--journal requires stream --updates")
    if args.updates and args.mode != "stream":
        p.error("--updates requires stream mode")
    if args.mode=="demo":
        print(f"CallProof · http://127.0.0.1:{args.port}",flush=True)
        ThreadingHTTPServer(("127.0.0.1",args.port),Handler).serve_forever()
    elif args.mode=="prove":
        with open(args.path) as f: spec=json.load(f)
        print(json.dumps(examine(**spec),indent=2))
    elif args.mode=="stream" and args.updates:
        from contextlib import closing, nullcontext
        from .journal import JournalStream
        context = closing(JournalStream(args.journal)) if args.journal else nullcontext(ScopedStream())
        with context as stream:
            for line in sys.stdin:
                print(json.dumps(stream.update(json.loads(line))),flush=True)
    elif args.mode=="stream":
        a=Auditor()
        for line in sys.stdin:
            a.ingest(json.loads(line))
            print(json.dumps(a.findings()),flush=True)
    elif args.mode in ("audit","reduce"):
        events=read_trace(args.path)
        if args.mode=="reduce":
            for e in reduce_trace(events,args.code,"violation"): print(json.dumps(e))
        else: print(json.dumps(audit(events),indent=2))
    else:
        print("Disputed authorization |", challenge()["verdicts"])
        events=read_trace(ROOT/"fixtures/external.jsonl")
        for title,findings in [("External agent",audit(events))]+[(name,r["findings"]) for name,r in [("Protected, early",simulate()),("Protected, late",simulate(arrival=125))]]:
            print(title,"|",", ".join(f['code']+' '+f['status'] for f in findings))
if __name__=="__main__":
    try: main()
    except (ValueError,OSError) as exc: sys.exit(str(exc))
