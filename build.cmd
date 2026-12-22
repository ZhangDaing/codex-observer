@echo off
cd /d "%~dp0"
python -m unittest || exit /b 1
python -m PyInstaller --clean --noconfirm --windowed --onefile --name CodexObserver --icon mint.ico observer.py

