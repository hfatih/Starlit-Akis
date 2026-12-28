@echo off
setlocal
chcp 65001 >nul
set "python="
set "player=%~1"
if not defined player if exist "%~dp0..\Akis\mpv.exe" set "player=%~dp0..\Akis\mpv.exe"
if not defined player if exist "%~dp0..\..\Akis\mpv.exe" set "player=%~dp0..\..\Akis\mpv.exe"
if not defined player set "player=%LOCALAPPDATA%\Starlit Akis\mpv.exe"
for %%P in ("%player%") do set "player=%%~fP"
if not exist "%player%" goto missing
if not exist "%~dp0akis_mcp.py" goto missing
for %%P in ("%player%") do findstr /L /C:"Starlit.Akis.Video.v1" "%%~dpPportable_config\pencere.lua" >nul 2>&1
if errorlevel 1 goto missing
py -3 -I -B -c "import sys; sys.exit(sys.version_info < (3,10))" >nul 2>&1
if errorlevel 1 goto python
codex mcp get akis >nul 2>&1
if not errorlevel 1 goto exists
for /f "delims=" %%X in ('py -3 -I -B -c "import sys;print(sys.executable)"') do set "python=%%X"
if not defined python goto python
codex mcp add akis -- "%python%" -I -B "%~dp0akis_mcp.py" --player "%player%"
if errorlevel 1 goto failed
echo Akış bağlandı. Codex'i yeniden başlatıp Akış'ta Ctrl+Alt+M ile paylaşımı aç.
pause
exit /b 0
:missing
echo MCP destekli Akış bulunamadı. Akış klasöründeki mpv.exe dosyasını bu komutun üzerine sürükle.
goto failed
:python
echo Python 3.10 veya üstü ve Windows Python başlatıcısı gerekiyor.
goto failed
:exists
echo Codex'te akis kaydı zaten var. Mevcut bağlantı değiştirilmedi.
goto done
:failed
echo Bağlantı kurulamadı. Codex CLI ve Akış yollarını denetle.
:done
pause
exit /b 1
