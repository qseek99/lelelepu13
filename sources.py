"""Video Input: файл, папка PNG, USB-камера, RTSP."""
import glob, logging, os, re, time
import cv2, numpy as np

def frames(source):
    """Отдаёт (секунды, кадр). Битый кадр пишется в лог и пропускается."""
    if os.path.isdir(source):
        files = sorted((int((re.findall(r"\d+", os.path.basename(p)) or [0])[-1]), p)
                       for p in glob.glob(os.path.join(source, "*.png")))
        if not files:
            raise RuntimeError("нет PNG в " + source)
        for ms, p in files:
            img = cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_COLOR)
            if img is None:
                logging.warning("не декодирован кадр %s", p)
                continue
            yield (ms - files[0][0]) / 1000, img
        return
    live = source.isdigit() or "://" in source
    cap = cv2.VideoCapture(int(source) if source.isdigit() else source)
    if not cap.isOpened():
        raise RuntimeError("не открыт источник " + source)
    fps, i, t0 = cap.get(cv2.CAP_PROP_FPS) or 25, 0, time.time()
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            yield (time.time() - t0 if live else i / fps), frame
            i += 1
    finally:
        cap.release()
