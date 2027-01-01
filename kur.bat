@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo SesKalkan kuruluyor. Ilk kurulum internet hizina gore 10-30 dakika surebilir.
if not exist .venv\Scripts\python.exe (
  py -3.11 -m venv .venv || goto :python_yok
)
set PY=.venv\Scripts\python.exe
%PY% -m pip install --upgrade pip || goto :hata
where nvidia-smi >nul 2>nul
if errorlevel 1 (
  echo NVIDIA ekran karti bulunamadi, islemci surumu kuruluyor. Analiz daha yavas olur.
  %PY% -m pip install torch --index-url https://download.pytorch.org/whl/cpu || goto :hata
) else (
  %PY% -m pip install torch --index-url https://download.pytorch.org/whl/cu128 || goto :hata
)
%PY% -m pip install -r requirements.txt || goto :hata
echo.
echo Kurulum tamam. Acmak icin baslat.bat dosyasina cift tikla.
pause
exit /b 0
:python_yok
echo Python 3.11 bulunamadi. python.org adresinden kurup tekrar dene.
pause
exit /b 1
:hata
echo Kurulum yarida kaldi. Internetini kontrol edip kur.bat dosyasini tekrar calistir.
pause
exit /b 1
