"""Test Engine, Validation Engine, аномалии."""
import re

STABLE = 3  # кадров подряд для подтверждения состояния

def number(s):
    if "°" in s:
        p = [int(x) for x in re.findall(r"\d+", s)] + [0]
        return p[0] * 3600 + p[1] * 60 + p[2] + (p[3] / 100 if len(p) > 4 else 0)
    return float(s)

def compare(rule, got):
    """rule: {value, tol} или {range: [min, max]}"""
    if not got or got["review"] or got["value"] is None:
        return "UNREADABLE"
    val = got["value"]
    try:
        if "range" in rule:
            ok = rule["range"][0] <= number(val) <= rule["range"][1]
        elif "tol" in rule:
            d = abs(number(val) - number(rule["value"]))
            if "°" in val:
                d = min(d, 1296000 - d)
            ok = d <= rule["tol"]
        else:
            ok = val == rule["value"]
    except ValueError:
        return "UNREADABLE"
    return "PASS" if ok else "MISMATCH"

def validate_program(p):
    if not p.get("steps"):
        raise ValueError("в сценарии нет steps")
    for s in p["steps"]:
        if not {"name", "wait", "timeout_s"} <= s.keys():
            raise ValueError("шагу нужны name, wait, timeout_s")

def validate_config(c):
    w, h = c["size"]
    for name, f in c["fields"].items():
        x1, y1, x2, y2 = f["roi"]
        if not (0 <= x1 < x2 <= w and 0 <= y1 < y2 <= h):
            raise ValueError("неверная зона " + name)
        if f["type"] not in ("word", "digits"):
            raise ValueError("неверный тип " + name)
        if f["type"] == "digits" and not {"font", "format"} <= f.keys():
            raise ValueError("нужны font и format: " + name)

class Engine:
    def __init__(self, code, program, store, start=0):
        validate_program(program)
        self.code, self.steps, self.store = code, program["steps"], store
        self.last, self.prev, self.seen = None, {}, {}
        self.go(start)

    def go(self, index):
        """Старт или повтор с шага; накопленные записи не удаляются."""
        if not 0 <= index < len(self.steps):
            raise ValueError("нет такого шага")
        self.i, self.t0, self.count, self.verdict = index, None, 0, None
        self.mark = None

    def log(self, t, kind, **kw):
        step = self.steps[self.i]["name"]
        self.store.add(self.code, t, step, kind, **kw)

    def finish(self, t, status, reason, image=None):
        if self.verdict:
            return
        self.verdict = status
        self.log(t, "итог", status=status, actual=reason, image=image)

    def anomalies(self, t, reading, image):
        state = reading.get("state", {}).get("value")
        if state != self.prev.get("state"):
            self.prev, self.seen = {"state": state}, {}
            return
        for name, got in reading.items():
            if name in ("state", "time", "minutes"):
                continue
            val, old = got["value"], self.prev.get(name)
            problem = None
            if old and got["review"]:
                problem = "нечитаемо или нарушен формат"
            elif old and val == "":
                problem = "пропадание поля"
            elif old and val and val != old:
                try:
                    a, b = number(old), number(val)
                    problem = "перескок значения" if abs(a - b) > max(abs(a) * 0.01, 1) else "дрейф значения"
                except ValueError:
                    problem = "изменение без команды"
            if problem and self.seen.get(name) != problem:
                self.log(t, "аномалия", field=name, expected=old, actual=problem,
                         conf=got["conf"], image=image)
            self.seen[name] = problem
            if val:
                self.prev[name] = val

    def feed(self, t, reading, image=None):
        self.last = reading
        if self.verdict:
            return
        step = self.steps[self.i]
        if self.t0 is None:
            self.t0 = self.changed = t
        if t - self.t0 > step["timeout_s"]:
            return self.finish(t, "TIMEOUT", "таймаут шага", image)
        if reading is None:
            self.count = 0
            return
        self.anomalies(t, reading, image)
        value = lambda f: reading.get(f, {}).get("value")
        if any(value(f) == v for f, v in step.get("fail_if", {}).items()):
            return self.finish(t, "MISMATCH", "срыв: недопустимое состояние", image)
        hang = step.get("hang")
        if hang and value(hang["field"]):
            if value(hang["field"]) != self.mark:
                self.mark, self.changed = value(hang["field"]), t
            elif t - self.changed > hang["s"]:
                return self.finish(t, "TIMEOUT", "зависание", image)
        ready = all(value(f) == v for f, v in step["wait"].items())
        self.count = self.count + 1 if ready else 0
        if self.count < STABLE:
            return
        bad = []
        for name, rule in step.get("check", {}).items():
            got = reading.get(name)
            status = compare(rule, got)
            self.log(t, "проверка", field=name, expected=str(rule.get("value", rule.get("range"))),
                     actual=got and got["value"], status=status, conf=got and got["conf"], image=image)
            if status != "PASS":
                bad.append(status)
        self.log(t, "шаг", status="PASS" if not bad else "MISMATCH",
                 conf=round(t - self.t0, 2), image=image)  # conf = длительность, с
        if bad:
            return self.finish(t, "MISMATCH" if "MISMATCH" in bad else "UNREADABLE", "проверка шага", image)
        if self.i + 1 == len(self.steps):
            return self.finish(t, "PASS", "все шаги пройдены", image)
        self.i, self.t0, self.count, self.mark = self.i + 1, None, 0, None
