"""learn labels.json | run ИСТОЧНИК... | serve"""
import json, logging, sys, threading, uuid
import cv2
from fastapi import FastAPI, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from engine import Engine, validate_config, validate_program
from sources import frames
from store import Store
from vision import Reader

logging.basicConfig(level=logging.INFO, filename="pu13.log", encoding="utf-8")
app, store, runs = FastAPI(title="PU-13"), Store(), {}

def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)

class Run:
    def __init__(self, step=0):
        self.code = uuid.uuid4().hex[:8]
        self.engine = Engine(self.code, load("program.json"), store, step)
        self.reader, self.stop, self.frame = Reader(), threading.Event(), None
        self.thread = None

    def execute(self, source):
        e, t = self.engine, 0
        try:
            e.log(t, "источник", actual=source)
            for t, frame in frames(source):
                if self.stop.is_set() or e.verdict:
                    break
                self.frame = frame
                e.feed(t, self.reader.read(frame), frame)
            e.finish(t, "PENDING", "остановлен оператором" if self.stop.is_set() else "источник закончился")
        except Exception as ex:
            logging.exception("сбой цикла %s на %.2f с", self.code, t)
            e.finish(t, "PENDING", f"ошибка: {ex}")
        store.archive(self.code)

    def start(self, source):
        if self.thread and self.thread.is_alive():
            raise ValueError("цикл ещё выполняется")
        self.stop.clear()
        self.thread = threading.Thread(target=self.execute, args=(source,), daemon=True)
        self.thread.start()
        runs[self.code] = self
        return {"code": self.code}

@app.exception_handler(Exception)
def on_error(_: Request, ex: Exception):
    status = 404 if isinstance(ex, KeyError) else 400
    return JSONResponse({"error": type(ex).__name__, "message": str(ex)}, status)

@app.post("/cycles")
def start(source: str, from_step: int = 0):
    return Run(from_step).start(source)

@app.post("/cycles/{code}/stop")
def stop(code: str):
    runs[code].stop.set()
    return {"ok": True}

@app.post("/cycles/{code}/retry")
def retry(code: str, source: str, step: int):
    run = runs[code]
    if run.thread.is_alive():
        raise ValueError("сначала остановите цикл")
    run.engine.go(step)
    return run.start(source)

@app.get("/cycles/{code}")
def status(code: str):
    r = runs[code]
    return {"step": r.engine.i, "verdict": r.engine.verdict, "fields": r.engine.last,
            "events": store.rows(code)}

@app.get("/cycles/{code}/frame")
def frame(code: str):
    if runs[code].frame is None:
        raise KeyError("кадра ещё нет")
    return Response(cv2.imencode(".jpg", runs[code].frame)[1].tobytes(), media_type="image/jpeg")

@app.get("/cycles/{code}/{kind}")
def export(code: str, kind: str):
    if not store.rows(code):
        raise KeyError("нет такого цикла")
    path = {"csv": store.csv, "archive": store.archive}[kind](code)
    return FileResponse(path, filename=code + (".csv" if kind == "csv" else ".zip"))

@app.get("/analytics")
def analytics():
    return store.analytics()

@app.get("/{name}")
def get_json(name: str):
    return load({"config": "config.json", "program": "program.json"}[name])

@app.put("/{name}")
def put_json(name: str, data: dict):
    path, check = {"config": ("config.json", validate_config),
                   "program": ("program.json", validate_program)}[name]
    check(data)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    return {"ok": True}

import os
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(CORSMiddleware, allow_methods=["*"], allow_headers=["*"],
                   allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?")

@app.get("/cycles/{code}/evidence/{name}")
def evidence(code: str, name: str):
    if not name or name not in {r["frame"] for r in store.rows(code)}:
        raise KeyError("нет такого кадра")
    return FileResponse(os.path.join(store.root, code, name))
if __name__ == "__main__":
    cmd, args = (sys.argv[1] if len(sys.argv) > 1 else "serve"), sys.argv[2:]
    if cmd == "learn":
        reader = Reader()
        for image, labels in load(args[0]).items():
            reader.learn(image, labels)
    elif cmd == "run":
        total = {}
        for source in args:
            run = Run()
            run.execute(source)
            total[run.engine.verdict] = total.get(run.engine.verdict, 0) + 1
            print(source, run.code, run.engine.verdict)
        print("Итого:", total)
    else:
        import uvicorn
        uvicorn.run(app, host="127.0.0.1", port=8000)
