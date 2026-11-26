; Pintapp Windows installer - Inno Setup 6
#define AppName "Pintapp"
#define AppVersion "1.0.0"
#define AppPublisher "Pintapp"
#define AppExeName "Pintapp.exe"

[Setup]
AppId={{8A71B0B5-0B21-4F93-9B2A-7A5A8E72B9D1}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={autopf}\Pintapp
DefaultGroupName=Pintapp
DisableProgramGroupPage=yes
OutputDir=..\dist-installer
OutputBaseFilename=Pintapp_Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
ArchitecturesInstallIn64BitMode=x64
UninstallDisplayIcon={app}\{#AppExeName}
LicenseFile=LICENSE.txt
SetupLogging=yes

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "Crear un acceso directo en el escritorio"; GroupDescription: "Accesos directos:"; Flags: unchecked

[Files]
Source: "..\dist\Pintapp\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "Install-UserFonts.ps1"; DestDir: "{app}"; Flags: ignoreversion
Source: "licensed_fonts\*"; DestDir: "{app}\fonts"; Flags: ignoreversion recursesubdirs createallsubdirs skipifsourcedoesntexist

[Icons]
Name: "{group}\Pintapp"; Filename: "{app}\{#AppExeName}"
Name: "{autodesktop}\Pintapp"; Filename: "{app}\{#AppExeName}"; Tasks: desktopicon

[Run]
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\Install-UserFonts.ps1"" -SourceDirectory ""{app}\fonts"""; StatusMsg: "Instalando fuentes autorizadas..."; Flags: runhidden waituntilterminated
Filename: "{app}\{#AppExeName}"; Description: "Iniciar Pintapp"; Flags: postinstall nowait skipifsilent

