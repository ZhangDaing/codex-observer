@echo off
cd /d "%~dp0"
python -m unittest || exit /b 1
python -m PyInstaller --clean --noconfirm --windowed --onefile --name CodexObserver --icon mint.ico --add-data "assets/gpt-q:assets/gpt-q" --add-data "LICENSE:." embedded.py || exit /b 1
copy /Y LICENSE dist\LICENSE >nul || exit /b 1
