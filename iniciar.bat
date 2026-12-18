@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Primeira vez: instalando o programa, aguarde alguns minutos...
    py -3.12 -m venv .venv || python -m venv .venv
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    echo Criando os icones na Area de Trabalho...
    ".venv\Scripts\python.exe" criar_icones.py
)
".venv\Scripts\python.exe" controle_olhar.py %*
if errorlevel 1 pause
