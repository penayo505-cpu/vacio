@echo off
setlocal
cd /d "%~dp0" || exit /b 1
py -3 -m venv .venv || exit /b 1
".venv\Scripts\python.exe" -m pip install "pyinstaller>=6,<7" || exit /b 1
".venv\Scripts\python.exe" -m unittest discover -s tests -v || exit /b 1
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onefile --windowed --name AnalizadorFacturas main.py || exit /b 1
echo Ejecutable generado en dist\AnalizadorFacturas.exe
