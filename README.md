# ПУ-13: программное ядро
## Запуск
    pip install -r requirements.txt
    python main.py learn labels.json      # эталоны: вырезанные экраны в ref/
    python main.py run video.mp4 папка_png
    python main.py serve                  # API: http://127.0.0.1:8000/docs
    python -m pytest
## Структура
sources.py (видео), vision.py (выравнивание и распознавание), engine.py (сценарий, сверка, аномалии),
store.py (SQLite, CSV, архив, аналитика), main.py (CLI и API).
## Форматы
- config.json: size, min_conf, fields {roi [x1,y1,x2,y2], type word|digits, font, format}
- program.json: steps [{name, wait, timeout_s, fail_if, hang {field,s}, check {поле: value+tol | range}}]
- protocol.csv (UTF-8, `;`): code, ts, t, step, kind, field, expected, actual, status, conf, frame.
  Для kind=шаг в conf записана длительность в секундах.
- Статусы: PASS, MISMATCH, UNREADABLE, TIMEOUT, PENDING
