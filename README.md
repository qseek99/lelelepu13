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
# ПУ-13: программное ядро

Распознавание показаний пульта ПУ-13, контроль гирокомпасирования и протокол испытаний.

## Версии
Проверено на Windows, Python 3.14.11:
- opencv-python 5.1.0.95
- numpy 2.5.5
- fastapi 0.167.0
- uvicorn 0.56.0
- pytest 9.2.0

Нейросетевые модели не используются. Распознавание по шаблонам из templates.npz.
Пересоздать шаблоны: удалить templates.npz и выполнить python main.py learn labels.json

## Установка и запуск
    python -m pip install -r requirements.txt
    python -m pytest
    python main.py serve

Описание API: http://127.0.0.1:8000/docs

## Демонстрация
    python make_demo.py
    python main.py run demo_ok demo_fail

Ожидается PASS для demo_ok и MISMATCH для demo_fail.

## Источник видео
    python main.py run video.mp4       # файл
    python main.py run demo_ok         # папка PNG
    python main.py run 0               # USB-камера
    python main.py run rtsp://адрес    # сетевой поток

## Конфигурация пульта и сценарий
- config.json: size, min_conf, fields {roi [x1,y1,x2,y2], type word|digits, font, format}
- program.json: steps [{name, wait, timeout_s, fail_if, hang, check}]

Изменить можно в файлах или через PUT /config и PUT /program.

## Структура
- sources.py: источники видео
- vision.py: выравнивание и распознавание
- engine.py: сценарий, сверка, аномалии
- store.py: SQLite, CSV, архив, аналитика
- main.py: командная строка и API

## Протокол
runs/<код>/protocol.csv (UTF-8, разделитель ;).
Статусы: PASS, MISMATCH, UNREADABLE, TIMEOUT, PENDING.
