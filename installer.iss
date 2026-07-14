; Script de Inno Setup para el Generador de Descripciones Pro.
; Compila con:  ISCC.exe installer.iss   (o el atajo build_installer.ps1)
; Requiere haber generado antes la carpeta onedir:
;   pyinstaller --noconfirm --distpath dist_qt --workpath build_qt "Generador Descripciones Qt.spec"

#define MyAppName "Generador de Descripciones Pro"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "Samuel Garcia"
#define MyAppExeName "Generador Descripciones.exe"
#define MyAppFolder "Generador Descripciones"    ; nombre de la carpeta onedir en dist_qt

[Setup]
; AppId identifica la app para futuras actualizaciones/desinstalacion. NO cambiarlo entre versiones.
AppId={{A7F3C2E1-9B4D-4E6A-8C21-5D7E9F0A1B23}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
; Instala por usuario (sin pedir admin). Con permisos de admin permite instalar para todos.
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=installer_output
OutputBaseFilename=Instalar Generador de Descripciones {#MyAppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
; SetupIconFile=assets\app.ico   ; (opcional) icono del instalador

[Languages]
; Inno Setup 6 incluye Spanish.isl por defecto. Si el compilador se quejara, comenta esta linea.
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
; Copia TODA la carpeta onedir generada por PyInstaller.
Source: "dist_qt\{#MyAppFolder}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Desinstalar {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent
