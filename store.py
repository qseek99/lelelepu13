"""Storage, протокол, архив, аналитика. Запись сразу в SQLite."""
import csv, datetime, os, shutil, sqlite3
import cv2

COLS = "code,ts,t,step,kind,field,expected,actual,status,conf,frame".split(",")

class Store:
    def __init__(self, root="runs"):
        self.root = root
        os.makedirs(root, exist_ok=True)
        self.path = os.path.join(root, "pu13.db")
        self.sql(f"create table if not exists events(id integer primary key,{','.join(COLS)})")

    def sql(self, query, args=()):
        con = sqlite3.connect(self.path, timeout=10)
        try:
            with con:
                return con.execute(query, args).fetchall()
        finally:
            con.close()

    def add(self, code, t, step, kind, field="", expected="", actual="", status="", conf=None, image=None):
        name = ""
        folder = os.path.join(self.root, code)
        os.makedirs(folder, exist_ok=True)
        if image is not None:
            name = f"{int(t*1000):08d}_{kind}_{field}.png"
            cv2.imencode(".png", image)[1].tofile(os.path.join(folder, name))
        row = (code, datetime.datetime.now().isoformat(timespec="seconds"), round(t, 2),
               step, kind, field, expected, actual, status, conf, name)
        self.sql(f"insert into events({','.join(COLS)}) values({','.join('?'*len(COLS))})", row)

    def rows(self, code):
        return [dict(zip(COLS, r)) for r in
                self.sql(f"select {','.join(COLS)} from events where code=? order by id", (code,))]

    def csv(self, code):
        os.makedirs(os.path.join(self.root, code), exist_ok=True)
        path = os.path.join(self.root, code, "protocol.csv")
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, COLS, delimiter=";")
            w.writeheader()
            w.writerows(self.rows(code))
        return path

    def archive(self, code, extra=("config.json", "program.json", "templates.npz")):
        self.csv(code)
        folder = os.path.join(self.root, code)
        for f in extra:  # копии, с которыми проходил цикл, не перезаписываем
            if os.path.exists(f) and not os.path.exists(os.path.join(folder, f)):
                shutil.copy(f, folder)
        return shutil.make_archive(folder, "zip", folder)

    def analytics(self):
        q = self.sql
        done = q("select status,count(*) from events where kind='итог' group by status")
        checks = q("select field,count(*),sum(status='PASS'),sum(status='MISMATCH'),"
                   "sum(status='UNREADABLE') from events where kind='проверка' group by field")
        return {"cycles": dict(done),
                "fields": {f: {"total": n, "pass": p, "mismatch": m, "unreadable": u}
                           for f, n, p, m, u in checks},
                "anomalies": dict(q("select actual,count(*) from events where kind='аномалия' group by actual")),
                "step_seconds": dict(q("select step,avg(conf) from events where kind='шаг' group by step"))}
