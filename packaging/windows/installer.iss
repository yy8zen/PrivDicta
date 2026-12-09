; Inno Setup のスクリプト。GitHub Actions の Windows ジョブから次のように呼ぶ。
;   iscc /DAppVersion=0.1.0 packaging\windows\installer.iss
; 管理者権限なしで、利用者のフォルダにインストールする。

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
; Parakeet 版は iscc /DEdition=parakeet で作る。インストール先と AppId は標準版と同じで、上書きして入れ替わる
#ifdef Edition
  #define OutputSuffix "-" + Edition
#else
  #define OutputSuffix ""
#endif

[Setup]
AppId={{0BDBFCFA-FCB3-4F6E-85BE-8038513EF67A}
AppName=PrivDicta
AppVersion={#AppVersion}
DefaultDirName={localappdata}\Programs\PrivDicta
DefaultGroupName=PrivDicta
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\..\dist
OutputBaseFilename=privdicta-{#AppVersion}-windows{#OutputSuffix}-setup
Compression=lzma2/max
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64compatible
LicenseFile=..\..\LICENSE

[Languages]
Name: "japanese"; MessagesFile: "compiler:Languages\Japanese.isl"

[Files]
Source: "..\..\dist\PrivDicta\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
; ライセンス全文、帰属表示、使い方をインストール先の直下にも置く（要件 R7.2）
Source: "..\..\docs\user-guide.md"; DestDir: "{app}"; DestName: "使い方.md"
Source: "..\NOTICE.txt"; DestDir: "{app}"
Source: "..\MOONSHINE-LICENSE.txt"; DestDir: "{app}"
Source: "..\..\LICENSE"; DestDir: "{app}"; DestName: "LICENSE.txt"
#ifdef Edition
Source: "..\PARAKEET-NOTICE.txt"; DestDir: "{app}"
#endif

[InstallDelete]
; 前の版の部品を消してから入れる。Parakeet 版から標準版に戻したときに、約 650MB のモデルが残らないようにする
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
Name: "{group}\PrivDicta"; Filename: "{app}\PrivDicta.exe"
Name: "{group}\PrivDicta の使い方"; Filename: "{app}\使い方.md"

[Registry]
; 設定の「ログインしたときに自動で起動する」が書いた値を、アンインストール時に消す
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "PrivDicta"; Flags: uninsdeletevalue dontcreatekey

[Run]
Filename: "{app}\PrivDicta.exe"; Description: "PrivDicta を起動する"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{app}\PrivDicta.exe"; Parameters: "quit"; Flags: runhidden skipifdoesntexist; RunOnceId: "QuitApp"
