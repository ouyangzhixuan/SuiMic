@echo off
cd /d "%~dp0"
python -B -X utf8 mic.py
if errorlevel 1 pause
