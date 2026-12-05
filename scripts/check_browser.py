"""Exercise the live judge experience with the runner's Chrome/ChromeDriver."""
import json
import time
import shutil
from urllib.error import HTTPError
from urllib.request import Request, urlopen

DRIVER = "http://127.0.0.1:9515"

def request(method, path, body=None):
    data = None if body is None else json.dumps(body).encode()
    req = Request(DRIVER+path, data=data, method=method, headers={"Content-Type":"application/json"})
    try:
        with urlopen(req,timeout=90) as response:
            return json.load(response)["value"]
    except HTTPError as exc:
        raise RuntimeError(exc.read().decode()) from exc

def until(check):
    end=time.monotonic()+15
    while time.monotonic()<end:
        if check():
            return
        time.sleep(.1)
    raise AssertionError("Timed out waiting for expected browser state")

def main():
    capabilities={"alwaysMatch":{"browserName":"chrome","goog:chromeOptions":{
        "binary":shutil.which("google-chrome"),
        "args":["--headless","--disable-dev-shm-usage","--no-sandbox","--remote-debugging-pipe","--no-first-run"]}}}
    session=request("POST","/session",{"capabilities":capabilities})["sessionId"]
    path="/session/"+session
    def script(js):
        return request("POST",path+"/execute/sync",{"script":js,"args":[]})
    def value(id):
        return script(f"return document.getElementById('{id}')?.textContent")
    def click(id):
        element=request("POST",path+"/element",{"using":"css selector","value":"#"+id})
        request("POST",path+"/element/"+element["element-6066-11e4-a52e-4f735466cecf"]+"/click",{})
    try:
        request("POST",path+"/url",{"url":"http://127.0.0.1:8765/challenge"})
        until(lambda:value("debit")=="Confirmed" and value("authorization")=="Insufficient evidence")
        assert value("cancellation")=="No"
        click("challenge")
        until(lambda:"History 2" in value("witnesses"))
        click("coverage")
        until(lambda:value("cancellation")=="Insufficient evidence" and value("debit")=="Confirmed")
        click("receipt")
        until(lambda:value("debit")=="Insufficient evidence")
        request("POST",path+"/url",{"url":"http://127.0.0.1:8765/"})
        until(lambda:"blocked" in (value("money") or ""))
        click("late")
        until(lambda:"settled" in (value("money") or "") and value("claim")=="False")
        print("Passed live browser replay, alternate histories, and evidence removal.")
    finally:
        request("DELETE",path)
if __name__=="__main__":
    main()
