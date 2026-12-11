import json, cv2, numpy as np
from engine import Engine, compare, validate_config
from store import Store
from vision import rectify

def r(state, alt="0123.5"):
    f = lambda v: {"value": v, "conf": 1.0, "review": False}
    return {"state": f(state), "alt": f(alt)}

PROGRAM = {"steps": [{"name": "ГК", "wait": {"state": "НАВИГАЦИЯ"}, "timeout_s": 10,
                      "fail_if": {"state": "ОЖИДАНИЕ"}, "check": {"alt": {"value": "0123.5", "tol": 1}}}]}

def play(tmp_path, readings):
    e = Engine("c", PROGRAM, Store(str(tmp_path)))
    for t, x in enumerate(readings):
        e.feed(t, x)
    return e

def test_pass_and_csv(tmp_path):
    e = play(tmp_path, [r("НАВИГАЦИЯ")] * 3)
    assert e.verdict == "PASS"
    assert "проверка" in open(e.store.csv("c"), encoding="utf-8-sig").read()

def test_failures(tmp_path):
    assert play(tmp_path / "a", [r("ОЖИДАНИЕ")]).verdict == "MISMATCH"
    assert play(tmp_path / "b", [r("ВЫСТАВКА")] * 12).verdict == "TIMEOUT"

def test_anomaly(tmp_path):
    e = play(tmp_path, [r("ВЫСТАВКА"), r("ВЫСТАВКА"), r("ВЫСТАВКА", "0999.0")])
    assert any(x["kind"] == "аномалия" for x in e.store.rows("c"))

def test_unreadable():
    assert compare({"value": "1"}, {"value": None, "review": True}) == "UNREADABLE"

def test_config():
    validate_config(json.load(open("config.json", encoding="utf-8")))

def test_rectify():
    img = np.zeros((300, 800, 3), np.uint8)
    assert rectify(img, (660, 190)) is None
    for y in (80, 200):
        cv2.line(img, (80, y), (720, y + 30), (0, 255, 0), 3)
    assert rectify(img, (660, 190)).shape == (190, 660, 3)
