@echo off
setlocal EnableExtensions DisableDelayedExpansion
title Dahiliye demo paneli
cd /d "%~dp0"
if not exist "app.py" goto cikarilmadi
if not exist "veri\sentetik_5000.db.xz" goto cikarilmadi

set "ORTAM=%LOCALAPPDATA%\bitirme_panel\venv"
set "VPY=%ORTAM%\Scripts\python.exe"

rem Daha once kurulduysa dogrudan ac
if not exist "%VPY%" goto kur
fc /b requirements.txt "%ORTAM%\kurulan.txt" >nul 2>&1
if errorlevel 1 goto kur
goto ac

:kur
set "PY="
set "CONDA_YOL="
call :dene py -3
call :conda "%USERPROFILE%\anaconda3"
call :conda "%USERPROFILE%\anaconda33"
call :conda "%USERPROFILE%\miniconda3"
call :conda "%ProgramData%\anaconda3"
call :dene python
if not defined PY goto python_yok

echo.
echo Ilk kurulum yapiliyor. Internet gerekir, birkac dakika surebilir.
echo Bu adim sadece bir kez calisir.
echo.
%PY% -m venv --clear "%ORTAM%"
if errorlevel 1 goto kurulum_hatasi
"%VPY%" -m pip install --disable-pip-version-check --only-binary=:all: -r requirements.txt
if errorlevel 1 goto kurulum_hatasi
if defined CONDA_YOL >"%ORTAM%\conda.txt" echo %CONDA_YOL%
copy /y requirements.txt "%ORTAM%\kurulan.txt" >nul

:ac
rem Anaconda ile kurulduysa DLL klasoru yola eklenir
set "CONDA_YOL="
if exist "%ORTAM%\conda.txt" set /p CONDA_YOL=<"%ORTAM%\conda.txt"
if defined CONDA_YOL set "PATH=%CONDA_YOL%;%CONDA_YOL%\Library\bin;%PATH%"
echo.
echo Panel aciliyor, tarayici birazdan kendiliginden acilir.
echo Acilmazsa asagidaki "URL" satirindaki adresi tarayiciya yaz.
echo Paneli kapatmak icin bu pencereyi kapat.
echo.
"%VPY%" -m streamlit run app.py
echo.
echo Panel kapandi. Yukarida hata yaziyorsa ekran goruntusunu al.
pause
exit /b 1

:dene
if defined PY exit /b 0
%* -c "import sys,ssl,venv,sqlite3,lzma; sys.exit(sys.version_info[:2] < (3,9) or sys.maxsize < 2**32)" >nul 2>&1
if not errorlevel 1 set PY=%*
exit /b 0

:conda
if defined PY exit /b 0
if not exist "%~1\python.exe" exit /b 0
set "ESKI_PATH=%PATH%"
set "PATH=%~1;%~1\Library\bin;%PATH%"
call :dene "%~1\python.exe"
if defined PY set "CONDA_YOL=%~1"
if not defined PY set "PATH=%ESKI_PATH%"
exit /b 0

:cikarilmadi
echo.
echo Panel dosyalari bulunamadi. Once zip dosyasina sag tiklayip
echo "Tumunu ayikla" de, sonra ayiklanan klasordeki PANELI_AC dosyasini ac.
echo.
pause
exit /b 1

:python_yok
echo.
echo Uygun Python bulunamadi (64 bit, 3.9 veya ustu gerekir).
echo https://www.python.org/downloads/ adresinden kur,
echo kurarken "Add python.exe to PATH" kutusunu isaretle, sonra tekrar dene.
echo.
pause
exit /b 1

:kurulum_hatasi
echo.
echo Kurulum tamamlanamadi. Internet baglantisini kontrol edip tekrar dene.
echo Olmazsa bu pencerenin ekran goruntusunu al.
echo.
pause
exit /b 1
