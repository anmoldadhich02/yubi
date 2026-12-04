import io
import json
import unittest
from src.app import Handler

class Connection:
    """Supply raw HTTP bytes to the real request parser without using a port."""
    def __init__(self,request):
        self.request=request
        self.response=bytearray()
    def makefile(self,*args): return io.BytesIO(self.request)
    def sendall(self,data): self.response.extend(data)

class HTTP(unittest.TestCase):
    def send(self,method,path,body=None):
        data=b"" if body is None else json.dumps(body).encode()
        con=Connection(f"{method} {path} HTTP/1.0\r\nContent-Length: {len(data)}\r\n\r\n".encode()+data)
        Handler(con,("127.0.0.1",1),None)
        header,body=bytes(con.response).split(b"\r\n\r\n",1)
        return int(header.split()[1]),body
    def test_judge(self):
        status,html=self.send("GET","/")
        self.assertEqual(status,200)
        self.assertIn(b"The too-late line",html)
        for arrival,effects in ((75,0),(125,1)):
            status,data=self.send("POST","/simulate",{"arrival":arrival})
            self.assertEqual(status,200)
            self.assertEqual(json.loads(data)["effects"],effects)
    def test_external(self):
        self.assertEqual(self.send("POST","/audit",[{"v":99}])[0],400)
        self.assertEqual(self.send("POST","/simulate",{"commit":-1})[0],400)
        self.assertEqual(self.send("POST","/audit",[]),(200,b"[]"))
    def test_challenge_endpoints(self):
        self.assertEqual(self.send("GET","/challenge")[0],200)
        status,data=self.send("POST","/proof",{"radius":2,"coverage":False})
        self.assertEqual(status,200)
        self.assertEqual(json.loads(data)["verdicts"]["cancellation"],"indeterminate")
        self.assertEqual(json.loads(self.send("POST","/hold",{"wait":40})[1])["mean_wait"],25)
        self.assertEqual(self.send("POST","/proof",{"radius":True})[0],400)
        self.assertEqual(self.send("POST","/hold",{"wait":101})[0],400)
