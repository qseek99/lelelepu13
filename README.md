# Спектр: оптический контроль пульта ПУ-13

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

## Интерфейс и эмулятор пульта
После `python main.py serve` откройте http://127.0.0.1:8000. Роли «Инженер-испытатель» и «Руководитель испытаний» переключаются в шапке.

Настоящий пульт не нужен: источник `emu:ok`, `emu:fail` или `emu:hang` запускает эмулятор.
Система сама отправляет эмулятору команду запуска гирокомпасирования (событие «команда» в протоколе)
и по кадрам с «камеры» (наклон до 6 градусов, смещение, колебания света) следит за выставкой.
- `emu:ok` выставка завершается навигацией, итог PASS
- `emu:fail` срыв в ОЖИДАНИЕ, итог MISMATCH
- `emu:hang` отсчёт замирает, итог TIMEOUT

    python main.py run emu:ok emu:fail emu:hang
