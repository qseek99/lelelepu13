"""Поиск индикатора, выпрямление и чтение полей."""
import json, os
import cv2, numpy as np

TEMPLATES = "templates.npz"

def binarize(img):
    g = img[:, :, 1]  # зелёный канал
    t, _ = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return ((g > max(t, 60)) * 255).astype(np.uint8)

def rectify(frame, size):
    """Две разделительные линии дают 4 точки для гомографии. None - индикатора нет."""
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, (35, 50, 60), (100, 255, 255))
    joined = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 15), np.uint8))
    cnts, _ = cv2.findContours(joined, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    lines = []
    for c in cnts:
        (_, (w, h), _) = cv2.minAreaRect(c)
        if max(w, h) > frame.shape[1] * 0.3 and max(w, h) > 15 * max(min(w, h), 1):
            p = c[:, 0, :]
            lines.append((p[p[:, 0].argmin()], p[p[:, 0].argmax()], max(w, h)))
    lines.sort(key=lambda l: -l[2])
    mid = lambda l: (l[0][1] + l[1][1]) / 2
    # вторая линия не должна быть обломком первой
    other = [l for l in lines[1:] if abs(mid(l) - mid(lines[0])) > 0.08 * lines[0][2] and l[2] > 0.4 * lines[0][2]]
    if not other:
        return None
    long, short = lines[0], other[0]
    if short[2] < 0.9 * long[2]:  # линия порвана: достраиваем по длинной
        (a, b, n), (c, d, _) = long, short
        slope = (b[1] - a[1]) / (b[0] - a[0])
        shift = (c[1] + d[1]) / 2 - (a[1] + slope * ((c[0] + d[0]) / 2 - a[0]))
        short = (a + [0, shift], b + [0, shift], n)
    lines = sorted([long, short], key=mid)
    (tl, tr, _), (bl, br, _) = lines
    W, H = size
    src = np.float32([tl, tr, br, bl])
    dst = np.float32([[10, 45], [W - 10, 45], [W - 10, 145], [10, 145]])
    return cv2.warpPerspective(frame, cv2.getPerspectiveTransform(src, dst), (W, H))

def normalize(b):
    ys, xs = np.nonzero(b)
    if len(xs) < 8:
        return None
    c = b[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    h, w = c.shape
    return c, w / h

def vector(c, shape):
    v = cv2.GaussianBlur(cv2.resize(c, shape), (3, 3), 0).astype(np.float32).ravel()
    v -= v.mean()
    return v / (np.linalg.norm(v) + 1e-6)

def digit_images(b, join=1):
    """Режем по пустым столбцам, оставляем только высокие символы (цифры)."""
    cols = np.append(cv2.dilate(b, np.ones((3, join), np.uint8)).any(axis=0), False)
    parts, start = [], None
    for x, on in enumerate(cols):
        if on and start is None:
            start = x
        elif not on and start is not None:
            n = normalize(b[:, start:x])
            if n:
                parts.append(n[0])
            start = None
    if not parts:
        return []
    hmax = max(p.shape[0] for p in parts)
    out = []
    for p in parts:
        if p.shape[0] >= 0.8 * hmax:
            canvas = np.zeros((p.shape[0], max(p.shape[1], int(p.shape[0] * 0.6))), np.uint8)
            canvas[:, :p.shape[1]] = p
            out.append(canvas)
    return out

class Reader:
    def __init__(self, config="config.json"):
        with open(config, encoding="utf-8") as f:
            self.cfg = json.load(f)
        self.bank = {}  # ключ "группа|метка|номер" -> вектор
        if os.path.exists(TEMPLATES):
            self.bank = dict(np.load(TEMPLATES))

    def crop(self, screen, f):
        x1, y1, x2, y2 = f["roi"]
        b = binarize(screen)[y1:y2, x1:x2]
        # подсвеченный курсором текст инвертируем
        return 255 - b if (b > 0).mean() > 0.5 else b

    def samples(self, b, name, f):
        if f["type"] == "digits":
            return [("d_" + f["font"], vector(d, (20, 32))) for d in digit_images(b, 2 if f["font"] == "big" else 1)]
        n = normalize(b)
        return [("w_" + name, np.append(vector(n[0], (96, 24)), 0))] if n else []

    def match(self, group, v):
        best = {}
        for key, t in self.bank.items():
            g, label, _ = key.split("|")
            if g == group:
                best[label] = max(best.get(label, 0.0), float(np.dot(v, t)))
        return max(best.items(), key=lambda x: x[1]) if best else ("?", 0.0)

    def learn(self, image, labels):
        screen = rectify(cv2.imread(image), self.cfg["size"])
        if screen is None:
            return print("индикатор не найден:", image)
        for name, label in labels.items():
            f = self.cfg["fields"][name]
            s = self.samples(self.crop(screen, f), name, f)
            chars = [c for c in label if c.isdigit()] if f["type"] == "digits" else [label]
            if len(s) != len(chars):
                print(f"{image}: {name}: найдено {len(s)}, в метке {len(chars)}")
                continue
            for (group, v), c in zip(s, chars):
                self.bank[f"{group}|{c}|{len(self.bank)}"] = v
        np.savez(TEMPLATES, **self.bank)

    def read(self, frame):
        screen = rectify(frame, self.cfg["size"])
        if screen is None:
            return None
        result = {}
        for name, f in self.cfg["fields"].items():
            b = self.crop(screen, f)
            if (b > 0).sum() < 8:
                result[name] = {"value": "", "conf": 1.0, "review": False}
                continue
            found = [self.match(g, v) for g, v in self.samples(b, name, f)]
            conf = min((c for _, c in found), default=0.0)
            value = "".join(l for l, _ in found)
            if f["type"] == "digits":
                it, fmt = iter(value), f["format"]
                ok = len(value) == fmt.count("#")
                value = "".join(next(it) if c == "#" else c for c in fmt) if ok else None
                conf = conf if ok else 0.0
            review = conf < self.cfg["min_conf"]
            result[name] = {"value": None if review else value, "conf": round(conf, 2), "review": review}
        return result
