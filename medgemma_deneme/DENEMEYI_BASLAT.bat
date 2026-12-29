@echo off
setlocal EnableExtensions DisableDelayedExpansion
title MedGemma Turkce sikayet denemesi
cd /d "%~dp0"
if not exist "degerlendir.py" goto cikarilmadi
set "PYTHONUTF8=1"
set "MODEL=medgemma2:e4b-q4_K_M"

set "PY="
call :dene py -3
call :dene "%USERPROFILE%\anaconda3\python.exe"
call :dene "%USERPROFILE%\anaconda33\python.exe"
call :dene python
if not defined PY goto python_yok

curl -s -o nul http://127.0.0.1:11434/api/version
if errorlevel 1 goto ollama_yok
curl -s http://127.0.0.1:11434/api/tags | findstr /c:"%MODEL%" >nul
if errorlevel 1 goto model_yok

echo.
echo 30 sikayet tek tek soruluyor. Ilk cevap modeli yukledigi icin uzun surer.
echo Bilgisayarin hizina gore toplam birkac dakika ile bir saat arasi surebilir.
echo.
%PY% degerlendir.py %MODEL%
if errorlevel 1 goto hata
echo.
echo Bitti. Bu klasordeki sonuc_medgemma2_e4b_q4_K_M.json dosyasini sohbete yukle.
pause
exit /b 0

:dene
if defined PY exit /b 0
%* -c "import sys; sys.exit(sys.version_info[:2] < (3,8))" >nul 2>&1
if not errorlevel 1 set PY=%*
exit /b 0

:cikarilmadi
echo Once zip dosyasina sag tiklayip "Tumunu ayikla" de, sonra tekrar ac.
pause
exit /b 1
:python_yok
echo Python bulunamadi. Bu pencerenin ekran goruntusunu sohbete at.
pause
exit /b 1
:ollama_yok
echo Ollama acik degil. Baslat menusunden Ollama'yi ac, sonra tekrar dene.
pause
exit /b 1
:model_yok
echo %MODEL% henuz inmemis. Inmesi bitince tekrar dene.
echo Indirme komutu: ollama pull %MODEL%
pause
exit /b 1
:hata
echo Deneme yarida kaldi. Bu pencerenin ekran goruntusunu sohbete at.
pause
exit /b 1
