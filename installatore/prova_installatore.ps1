# Installa, usa e disinstalla PDF Facile come farebbe una persona, senza rete.
# Per le macchine di prova di GitHub: tocca il firewall e le cartelle dell'utente.
$ErrorActionPreference = 'Stop'
$radice = Split-Path $PSScriptRoot
$setup = Join-Path $radice 'dist\Installa PDF Facile.exe'
$immagini = Join-Path $radice 'dist\immagini'
$dest = "$env:LOCALAPPDATA\Programs\PDF Facile"
$desktop = [Environment]::GetFolderPath('Desktop')
$menu = [Environment]::GetFolderPath('Programs')
$invia = [Environment]::GetFolderPath('SendTo')
New-Item -ItemType Directory -Force $immagini, $desktop, $menu, $invia | Out-Null

function Verifica($condizione, $cosa) {
    if (-not $condizione) { throw "NON RIUSCITO: $cosa" }
    Write-Host "ok  $cosa"
}

function Fotografa($nome) {
    Add-Type -AssemblyName System.Windows.Forms, System.Drawing
    $s = [Windows.Forms.Screen]::PrimaryScreen.Bounds
    $b = New-Object Drawing.Bitmap $s.Width, $s.Height
    [Drawing.Graphics]::FromImage($b).CopyFromScreen(0, 0, 0, 0, $b.Size)
    $b.Save("$immagini\$nome.png")
}

function Esegui($file, $argomenti) {
    $p = Start-Process $file -ArgumentList $argomenti -PassThru -Wait
    Verifica ($p.ExitCode -eq 0) "$(Split-Path $file -Leaf) (codice $($p.ExitCode))"
}

# Finge un PC con la vecchia "Strumenti PDF" e la versione installata col .bat
New-Item -ItemType Directory -Force "$env:LOCALAPPDATA\StrumentiPDF\tessdata", "$env:LOCALAPPDATA\PDFFacile" | Out-Null
$vecchi = "$env:LOCALAPPDATA\StrumentiPDF\app.py", "$env:LOCALAPPDATA\PDFFacile\app.py", "$desktop\Strumenti PDF.lnk",
    "$menu\Strumenti PDF.lnk", "$invia\Strumenti PDF.lnk", "$desktop\Unisci PDF.bat"
$vecchi | ForEach-Object { Set-Content $_ 'vecchio' }
Set-Content "$desktop\documento mio.txt" 'da non toccare'

# Da qui in poi niente rete per il programma
Set-NetFirewallProfile -All -Enabled True -DefaultInboundAction Allow -DefaultOutboundAction Allow
foreach ($e in $setup, "$dest\PDF Facile.exe", "$dest\prova_pacchetto.exe") {
    New-NetFirewallRule -DisplayName "Prova $(Split-Path $e -Leaf)" -Direction Outbound -Program $e -Action Block | Out-Null
}
# e niente Python o altri programmi della macchina di prova
$env:PATH = "$env:WINDIR\System32;$env:WINDIR"
Get-ChildItem env:PYTHON* | Remove-Item

# La finestra dell'installatore, solo per vederla
$p = Start-Process $setup -PassThru
Start-Sleep 8
Fotografa 'installatore'
Get-Process | Where-Object { $_.Path -like '*Installa PDF Facile*' } | Stop-Process -Force

Esegui $setup '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', "/LOG=`"$immagini\installazione.txt`""
Verifica (Test-Path "$dest\PDF Facile.exe") 'programma installato'
Verifica (-not (Test-Path "$dest\prova_pacchetto.exe")) 'il programma di prova non viene installato'
foreach ($c in $desktop, $menu, $invia) {
    $l = (New-Object -ComObject WScript.Shell).CreateShortcut("$c\PDF Facile.lnk")
    Verifica ($l.TargetPath -eq "$dest\PDF Facile.exe") "collegamento in $c"
}
foreach ($v in $vecchi) { Verifica (-not (Test-Path $v)) "tolto $v" }
Verifica (-not (Test-Path "$env:LOCALAPPDATA\StrumentiPDF")) 'tolta la cartella della vecchia versione'

# Lavori veri con i componenti installati
Copy-Item "$radice\dist\PDF Facile\prova_pacchetto.exe" $dest
$lavori = Join-Path $env:TEMP 'prova pdf facile è'
$env:PYTHONIOENCODING = 'utf-8'
& "$dest\prova_pacchetto.exe" $lavori --senza-rete
Verifica ($LASTEXITCODE -eq 0) 'conversioni e OCR senza rete'
Remove-Item "$dest\prova_pacchetto.exe"

# La finestra vera, aperta come da "Invia a"
$p = Start-Process "$dest\PDF Facile.exe" -ArgumentList "`"$lavori\tabella.pdf`"" -PassThru
foreach ($i in 1..60) { Start-Sleep 1; $p.Refresh(); if ($p.MainWindowTitle -eq 'PDF Facile') { break } }
Start-Sleep 2
Fotografa 'programma'
Verifica ($p.MainWindowTitle -eq 'PDF Facile') 'la finestra si apre'
$p.CloseMainWindow() | Out-Null
Verifica ($p.WaitForExit(15000)) 'la finestra si chiude'
$registro = "$dest\_internal\registro.txt"
Verifica (Test-Path $registro) 'registro.txt creato'
Get-Content $registro
Verifica (-not (Select-String -Path $registro -Pattern 'Traceback', 'Error' -Quiet)) 'nessun errore nel registro'

# Aggiornamento sopra la versione installata, poi disinstallazione
Esegui $setup '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART'
Verifica (Test-Path "$dest\_internal\tessdata\ita.traineddata") 'aggiornamento'
Start-Process "$dest\PDF Facile.exe" -PassThru | ForEach-Object { Start-Sleep 5; Stop-Process $_ -Force; $_.WaitForExit() }
Esegui "$dest\unins000.exe" '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART'
Start-Sleep 5
Verifica (-not (Test-Path $dest)) 'disinstallato, senza lasciare la cartella'
foreach ($c in $desktop, $menu, $invia) { Verifica (-not (Test-Path "$c\PDF Facile.lnk")) "collegamento tolto da $c" }
Verifica (Test-Path "$desktop\documento mio.txt") 'i file della persona non sono stati toccati'
