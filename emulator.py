"""Эмулятор ПУ-13: «камера» смотрит на пульт, пульт реагирует на команду запуска.
Сценарии: ok (выставка и навигация), fail (срыв в ОЖИДАНИЕ), hang (зависание отсчёта)."""
import os, time
import cv2, numpy as np

SCENARIOS = ("ok", "fail", "hang")

class Emulator:
    def __init__(self, scenario="ok"):
        if scenario not in SCENARIOS:
            raise ValueError("сценарии эмулятора: " + ", ".join(SCENARIOS))
        self.sc, self.started, self.k = scenario, False, 0
        self.pace = float(os.environ.get("PU13_PACE", 0.2))  # секунд между кадрами
        self.dt = 10 if scenario == "hang" else 1            # шаг модельного времени
        self.rng = np.random.default_rng(13)
        names = ("ozhidanie", "vystavka08", "vystavka05", "navigation")
        self.img = {n: cv2.imread(f"ref/{n}.png") for n in names}
        if any(v is None for v in self.img.values()):
            raise RuntimeError("для эмулятора нужны эталоны в папке ref")

    def send(self, command, t):
        """Команда пульту: после неё он уходит в режим выставки."""
        self.started = True

    def screen(self):
        if not self.started:
            return "ozhidanie"
        k = self.k
        if self.sc == "ok":
            return "vystavka08" if k < 6 else "vystavka05" if k < 16 else "navigation"
        if self.sc == "fail":
            return "vystavka08" if k < 4 else "vystavka05" if k < 8 else "ozhidanie"
        return "vystavka08" if k < 4 else "vystavka05"

    def camera(self, img):
        """Кадр как с камеры: смещение, наклон до 6 градусов, колебания света."""
        k = 900 / img.shape[1]
        s = cv2.resize(img, None, fx=k, fy=k)
        h, w = s.shape[:2]
        canvas = np.zeros((720, 1280, 3), np.uint8)
        x, y = 190 + int(self.rng.integers(-20, 20)), 260 + int(self.rng.integers(-20, 20))
        canvas[y:y + h, x:x + w] = s
        m = cv2.getRotationMatrix2D((640, 360), self.rng.uniform(-6, 6), 1)
        canvas = cv2.warpAffine(canvas, m, (1280, 720))
        return cv2.convertScaleAbs(canvas, alpha=self.rng.uniform(0.8, 1.1))

    def frames(self, limit=120):
        for i in range(limit):
            frame = self.camera(self.img[self.screen()])
            if self.started:
                self.k += 1
            yield i * self.dt, frame
            time.sleep(self.pace)
