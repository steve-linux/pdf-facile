; Installatore di PDF Facile (Inno Setup 6). Prima va creato il pacchetto con PyInstaller.
; Uso (dalla cartella principale): iscc installatore\pdf_facile.iss
#define Nome "PDF Facile"
#define Versione "1.5.0"
#define Pacchetto "..\dist\PDF Facile"
#define Icona "..\app\icona.ico"

[Setup]
; AppId non va mai cambiato: serve a riconoscere la versione già installata
AppId={{6B0B3B0E-7E0C-4C0B-9C55-9D0B2C6B7A51}
AppName={#Nome}
AppVersion={#Versione}
AppVerName={#Nome} {#Versione}
AppPublisher={#Nome}
AppPublisherURL=https://github.com/steve-linux/pdf-facile
VersionInfoVersion={#Versione}
; Si installa solo per l'utente: niente permessi di amministratore
PrivilegesRequired=lowest
DefaultDirName={localappdata}\Programs\{#Nome}
MinVersion=10.0
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
; Meno domande possibili: un clic su Installa e basta
DisableDirPage=yes
DisableProgramGroupPage=yes
WizardStyle=modern
; Lingua di Windows, senza chiederla
ShowLanguageDialog=no
UninstallDisplayName={#Nome}
UninstallDisplayIcon={app}\{#Nome}.exe
#if FileExists(AddBackslash(SourcePath) + Icona)
SetupIconFile={#Icona}
#endif
OutputDir=..\dist
OutputBaseFilename=Installa-PDF-Facile
Compression=lzma2/max
SolidCompression=yes

[Languages]
; La prima vale per chi ha Windows in una lingua che non c'è qui
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "it"; MessagesFile: "compiler:Languages\Italian.isl"

[CustomMessages]
en.Descrizione=PDF tools that stay on your computer
it.Descrizione=Strumenti PDF che restano sul tuo computer

[InstallDelete]
; Aggiornamento: via i componenti della versione precedente
Type: filesandordirs; Name: "{app}\_internal"
; Versioni installate con il vecchio file .bat: "PDF Facile" e, prima ancora, "Strumenti PDF"
Type: filesandordirs; Name: "{localappdata}\PDFFacile"
Type: filesandordirs; Name: "{localappdata}\StrumentiPDF"
Type: files; Name: "{userdesktop}\Strumenti PDF.lnk"
Type: files; Name: "{usersendto}\Strumenti PDF.lnk"
Type: files; Name: "{userprograms}\Strumenti PDF.lnk"
Type: files; Name: "{userdesktop}\Converti PDF in Word.bat"
Type: files; Name: "{userdesktop}\Converti PDF in Excel.bat"
Type: files; Name: "{userdesktop}\Crea PDF da immagini.bat"
Type: files; Name: "{userdesktop}\Unisci PDF.bat"
Type: files; Name: "{usersendto}\Converti PDF in Word.bat"
Type: files; Name: "{usersendto}\Converti PDF in Excel.bat"
Type: files; Name: "{usersendto}\Crea PDF da immagini.bat"
Type: files; Name: "{usersendto}\Unisci PDF.bat"

[Files]
Source: "{#Pacchetto}\*"; DestDir: "{app}"; Excludes: "prova_pacchetto.exe"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{userdesktop}\{#Nome}"; Filename: "{app}\{#Nome}.exe"; Comment: "{cm:Descrizione}"; AppUserModelID: "PDFFacile.PDFFacile"
Name: "{userprograms}\{#Nome}"; Filename: "{app}\{#Nome}.exe"; Comment: "{cm:Descrizione}"; AppUserModelID: "PDFFacile.PDFFacile"
Name: "{usersendto}\{#Nome}"; Filename: "{app}\{#Nome}.exe"; AppUserModelID: "PDFFacile.PDFFacile"

[Run]
Filename: "{app}\{#Nome}.exe"; Description: "{cm:LaunchProgram,{#Nome}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Creato dal programma, non dall'installatore
Type: files; Name: "{app}\_internal\registro.txt"
Type: filesandordirs; Name: "{userappdata}\{#Nome}"
