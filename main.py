"""learn labels.json | run ИСТОЧНИК... | serve"""
import json, logging, sys, threading, uuid
import cv2
from fastapi import FastAPI, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from emulator import Emulator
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
            emu = Emulator(source[4:]) if source.startswith("emu:") else None
            for t, frame in (emu.frames() if emu else frames(source)):
                if self.stop.is_set() or e.verdict:
                    break
                self.frame = frame
                if emu and not emu.started and e.i == 0 and t >= 1:
                    emu.send("ГИРОКОМПАСИРОВАНИЕ", t)  # цикл сам запускает выставку
                    e.log(t, "команда", actual="запуск гирокомпасирования", image=frame)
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
    if code not in runs:
        rows = store.rows(code)
        done = [x["status"] for x in rows if x["kind"] == "итог"]
        return {"step": 0, "verdict": done[0] if done else None, "fields": None, "events": rows}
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

import os
from fastapi import Body
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from vision import rectify

@app.get("/")
def root():
    return RedirectResponse("/ui/")

@app.get("/cycles")
def cycles():
    q = ("select code,min(ts),max(case when kind='итог' then status end),sum(kind='аномалия'),"
         "max(case when kind='источник' then actual end) from events group by code order by min(id) desc limit 100")
    return [dict(zip(("code", "ts", "verdict", "anomalies", "source"), r)) for r in store.sql(q)]

@app.get("/protocol/{code}")
def protocol_rows(code: str):
    return store.rows(code)

@app.get("/screen")
def screen(code: str = ""):
    run = runs.get(code)
    img = run.frame if run is not None and run.frame is not None else cv2.imread("ref/navigation.png")
    flat = rectify(img, load("config.json")["size"])
    if flat is None:
        raise KeyError("индикатор не обнаружен")
    return Response(cv2.imencode(".jpg", flat)[1].tobytes(), media_type="image/jpeg")

@app.put("/upload")
async def upload(name: str, request: Request):
    os.makedirs("uploads", exist_ok=True)
    path = os.path.join("uploads", os.path.basename(name))
    with open(path, "wb") as f:
        f.write(await request.body())
    return {"path": path}

@app.post("/batch")
def batch(sources: list[str] = Body(...)):
    """До 20 записей, сбой одной не останавливает остальные."""
    if not 0 < len(sources) <= 20:
        raise ValueError("нужно от 1 до 20 записей")
    batch_runs = [Run() for _ in sources]
    for r in batch_runs:
        runs[r.code] = r
    def go():
        for r, src in zip(batch_runs, sources):
            r.execute(src)
    threading.Thread(target=go, daemon=True).start()
    return {"codes": [r.code for r in batch_runs]}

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
app.mount("/ui", StaticFiles(directory="web", html=True), name="ui")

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
