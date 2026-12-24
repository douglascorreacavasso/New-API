#define AppName "New API - Forja Digital Candidato"
#define AppVersion "0.1.0"
[Setup]
AppId=ForjaDigitalLocalCandidato-188d13ad
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=Douglas Correa Cavasso
DefaultDirName={localappdata}\Programs\Forja Digital Candidato
DefaultGroupName=Forja Digital Candidato
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=no
RestartApplications=no
Compression=lzma2
SolidCompression=yes
SetupIconFile=forja.ico
UninstallDisplayIcon={app}\Forja-Digital.exe
OutputDir=..\dist
OutputBaseFilename=Forja-Digital-Candidato-0.1.0-Windows-x64
[Files]
Source: "..\dist\Forja-Digital.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion
[Icons]
Name: "{group}\Forja Digital Candidato"; Filename: "{app}\Forja-Digital.exe"
Name: "{group}\Manual local"; Filename: "{app}\README.md"
