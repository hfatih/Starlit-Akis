@echo off
setlocal
chcp 65001 >nul
for %%V in (3.13 3.12 3.11) do (
    py -%%V -I -B -c "import sys; sys.exit(sys.maxsize <= 2**32)" >nul 2>&1
    if not errorlevel 1 (
        py -%%V -I -B "%~dp0setup_audio.py"
        if errorlevel 1 goto failed
        pause
        exit /b 0
    )
)
echo Önce Python 3.11, 3.12 veya 3.13 x64 ve Windows Python başlatıcısını kur.
:failed
echo Ses kurulumu tamamlanamadı.
pause
exit /b 1
