 @echo off
chcp 65001 >nul
title PU-13

if not exist .venv (
    python -m venv .venv
)

call .venv\Scripts\activate

python -m pip install -r requirements.txt

python main.py serve

pause
