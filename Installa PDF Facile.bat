@echo off
chcp 65001 >nul
title Installazione PDF Facile
echo ================================================
echo   Installazione PDF Facile
echo ================================================
echo.

if not exist "%~dp0app\app.py" (
  echo ERRORE: manca la cartella "app". Estrai TUTTO lo zip in una cartella e rilancia.
  pause
  exit /b 1
)

call :trovapy
if defined PY goto :pip

echo [1/5] Installo Python, attendi qualche minuto...
where winget >nul 2>&1
if errorlevel 1 (
  echo ERRORE: winget non disponibile su questo PC.
  echo Installa Python a mano da https://www.python.org e rilancia questo file.
  pause
  exit /b 1
)
winget install -e --id Python.Python.3.13 --scope user --silent --accept-package-agreements --accept-source-agreements
call :trovapy
if not defined PY (
  echo ERRORE: Python non trovato dopo l'installazione.
  echo Riavvia il PC e rilancia questo file.
  pause
  exit /b 1
)

:pip
echo [2/5] Installo i componenti necessari...
"%PY%" -m pip install --upgrade pdf2docx "pymupdf>=1.26,<1.28" pillow openpyxl opencv-python-headless
if errorlevel 1 (
  echo ERRORE durante l'installazione dei componenti. Controlla la connessione a internet.
  pause
  exit /b 1
)
rem Facoltativi: trascinare i file nella finestra, foto HEIC degli iPhone
"%PY%" -m pip install --upgrade tkinterdnd2 >nul 2>&1
"%PY%" -m pip install --upgrade pillow-heif >nul 2>&1

echo [3/5] Copio il programma...
set "DEST=%LOCALAPPDATA%\PDFFacile"
set "VECCHIA=%LOCALAPPDATA%\StrumentiPDF"
if not exist "%DEST%" mkdir "%DEST%"
rem dalla versione "Strumenti PDF": recupera i dati OCR gia' scaricati
if exist "%VECCHIA%\tessdata\ita.traineddata" (
  if not exist "%DEST%\tessdata" mkdir "%DEST%\tessdata"
  copy /y "%VECCHIA%\tessdata\*.traineddata" "%DEST%\tessdata\" >nul
)
xcopy "%~dp0app" "%DEST%\" /e /i /y /q >nul
if errorlevel 1 (
  echo ERRORE durante la copia dei file.
  pause
  exit /b 1
)

echo [4/5] Scarico i dati per l'OCR, italiano e inglese, circa 7 MB...
if not exist "%DEST%\tessdata" mkdir "%DEST%\tessdata"
for %%L in (ita eng) do (
  if not exist "%DEST%\tessdata\%%L.traineddata" (
    set "LINGUA=%%L"
    powershell -NoProfile -Command "$ProgressPreference='SilentlyContinue'; [Net.ServicePointManager]::SecurityProtocol='Tls12'; Invoke-WebRequest -UseBasicParsing -Uri ('https://github.com/tesseract-ocr/tessdata_fast/raw/main/' + $env:LINGUA + '.traineddata') -OutFile (Join-Path $env:DEST ('tessdata\' + $env:LINGUA + '.traineddata'))"
  )
)
if not exist "%DEST%\tessdata\ita.traineddata" (
  echo ATTENZIONE: download dei dati OCR non riuscito.
  echo Il programma funziona lo stesso, ma scansioni e foto non verranno lette.
  echo Puoi rilanciare questo file piu tardi per riprovare.
  echo.
)

echo [5/5] Creo l'icona sul Desktop, nel menu Start e in "Invia a"...
set "PYW="
for %%P in ("%PY%") do if exist "%%~dpPpyw.exe" set "PYW=%%~dpPpyw.exe"
if not defined PYW for /f "delims=" %%P in ('where pyw 2^>nul') do if not defined PYW set "PYW=%%P"
if not defined PYW (
  echo ERRORE: non trovo pyw.exe, il lanciatore di Python.
  pause
  exit /b 1
)
for /f "usebackq delims=" %%D in (`powershell -NoProfile -Command "[Environment]::GetFolderPath('Desktop')"`) do set "DESKTOP=%%D"
powershell -NoProfile -Command "$w = New-Object -ComObject WScript.Shell; $app = Join-Path $env:DEST 'app.py'; $dove = @($env:DESKTOP, (Join-Path $env:APPDATA 'Microsoft\Windows\SendTo'), (Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs')); foreach ($d in $dove) { $s = $w.CreateShortcut((Join-Path $d 'PDF Facile.lnk')); $s.TargetPath = $env:PYW; $s.Arguments = [char]34 + $app + [char]34; $s.WorkingDirectory = $env:DEST; $s.IconLocation = (Join-Path $env:DEST 'icona.ico'); $s.Description = 'PDF Facile - strumenti PDF in locale'; $s.Save() }"

rem toglie le versioni precedenti (icone e cartella "Strumenti PDF")
for %%B in ("Converti PDF in Word.bat" "Converti PDF in Excel.bat" "Crea PDF da immagini.bat" "Unisci PDF.bat") do (
  if exist "%DESKTOP%\%%~B" del /q "%DESKTOP%\%%~B"
  if exist "%APPDATA%\Microsoft\Windows\SendTo\%%~B" del /q "%APPDATA%\Microsoft\Windows\SendTo\%%~B"
)
for %%P in ("%DESKTOP%" "%APPDATA%\Microsoft\Windows\SendTo" "%APPDATA%\Microsoft\Windows\Start Menu\Programs") do (
  if exist "%%~P\Strumenti PDF.lnk" del /q "%%~P\Strumenti PDF.lnk"
)
if exist "%VECCHIA%" rmdir /s /q "%VECCHIA%"

echo.
echo Installazione completata!
echo.
echo Apri "PDF Facile" dal Desktop o dal menu Start,
echo oppure clic destro sui file ^> Invia a ^> PDF Facile.
echo.
pause
exit /b 0

:trovapy
set "PY="
if exist "%LOCALAPPDATA%\Programs\Python\Launcher\py.exe" set "PY=%LOCALAPPDATA%\Programs\Python\Launcher\py.exe"
if not defined PY if exist "%WINDIR%\py.exe" set "PY=%WINDIR%\py.exe"
if not defined PY (
  where py >nul 2>&1
  if not errorlevel 1 set "PY=py"
)
exit /b 0
