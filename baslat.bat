@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Once kur.bat dosyasini calistir.
  pause
  exit /b 1
)
echo SesKalkan aciliyor. Ilk analizde modeller iner, sonra hizlanir.
.venv\Scripts\python.exe -m app.app
pause
