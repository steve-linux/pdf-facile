@echo off
chcp 65001 >nul
title Disinstalla PDF Facile
echo Questo toglie il programma PDF Facile e le sue icone.
echo Python resta installato. I tuoi PDF e documenti NON vengono toccati.
echo.
choice /m "Vuoi continuare"
if errorlevel 2 exit /b 0
for /f "usebackq delims=" %%D in (`powershell -NoProfile -Command "[Environment]::GetFolderPath('Desktop')"`) do set "DESKTOP=%%D"
for %%P in ("%DESKTOP%" "%APPDATA%\Microsoft\Windows\SendTo" "%APPDATA%\Microsoft\Windows\Start Menu\Programs") do (
  if exist "%%~P\PDF Facile.lnk" del /q "%%~P\PDF Facile.lnk"
)
if exist "%LOCALAPPDATA%\PDFFacile" rmdir /s /q "%LOCALAPPDATA%\PDFFacile"
echo.
echo Fatto: PDF Facile è stato tolto.
pause
