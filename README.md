# PrivDicta
Windows・macOS・Linux 対応の、ローカルで動く日本語の音声入力ツール。

ホットキーを押すと録音が始まり、話した日本語がフォーカスのあるアプリに入力されます。操作は Windows 11 の音声入力（Win+H）に合わせています。音声認識はすべて PC の中で行い、ネットワーク通信は一切しません。

Powered by Moonshine AI

配布物を使う人向けの説明は [docs/user-guide.md](docs/user-guide.md) にあります。同じ内容を、インストーラーと dmg の中に `使い方.md` として、リリースのページに `privdicta-user-guide-ja.md` として入れています。

## インストールして起動する

配布ファイルは GitHub の [Releases](https://github.com/yy8zen/privdicta/releases) からダウンロードします。

### Windows

1. `privdicta-<バージョン>-windows-setup.exe` を実行します。管理者権限は要りません。`%LOCALAPPDATA%\Programs\PrivDicta` にインストールされます。
2. 「Windows によって PC が保護されました」と表示されたら、「詳細情報」を押してから「実行」を押します。配布ファイルに電子署名がないため表示されます。
3. インストールの最後の画面で「PrivDicta を起動する」にチェックを入れたまま「完了」を押すと起動します。次からはスタートメニューの「PrivDicta」から起動します。

Windows には、Parakeet 版のインストーラー `privdicta-<バージョン>-windows-parakeet-setup.exe`（約 750MB）もあります。標準版より正確ですが、句読点がほとんど付きません。使うメモリは標準版の約 450MB に対して約 870MB です。初めて入れたときは Parakeet で認識します。前から PrivDicta を使っている場合は、設定画面の「モデル」で「Parakeet」を選び、PrivDicta を再起動してください。標準版と同じ場所に入り、後から入れたほうに置き換わります。

**スマート アプリ コントロールがオンの PC では動かない場合があります。** 配布ファイルに電子署名がないため、「アプリケーション制御ポリシーによってこのファイルがブロックされました」と表示され、インストーラーやアプリが止められることがあります。初めて実行したときだけ止められ、もう一度実行すると動く場合もあります。何度実行しても止められる場合は、ファイルを個別に許可する方法はありません。「Windows セキュリティ > アプリとブラウザーの制御 > スマート アプリ コントロール」をオフにするしかありません。会社が管理する PC では、管理者に相談してください。

### macOS（Apple Silicon）

1. `privdicta-<バージョン>-macos-arm64.dmg` を開き、`PrivDicta.app` を「アプリケーション」フォルダにドラッグします。
2. 「アプリケーション」フォルダで PrivDicta を右クリックして「開く」を選びます。macOS 15 以降でこの方法では開けない場合は、一度ダブルクリックして警告を閉じてから、「システム設定 > プライバシーとセキュリティ」の下にある「このまま開く」を押します。配布ファイルが Apple の署名と公証を受けていないため、この手順が要ります。
3. マイクとアクセシビリティの許可を求められたら、許可します（[macOS の注意](#macos)を参照）。
4. Dock にはアイコンが出ません。メニューバーにマイクのアイコンが出れば起動しています。

### Linux

1. `privdicta-<バージョン>-linux-x86_64.AppImage` に実行権限を付けて、実行します。

   ```
   chmod +x privdicta-*-linux-x86_64.AppImage
   ./privdicta-*-linux-x86_64.AppImage
   ```

2. 「libfuse.so.2 が見つからない」というエラーで起動しない場合は、FUSE 2 のライブラリを入れてください。Ubuntu 24.04 では `sudo apt install libfuse2t64`、22.04 では `sudo apt install libfuse2` です。

### 起動・終了・自動起動

- 初めて起動したときは、使い方の画面が出ます。トレイのアイコンのメニューの「使い方」から、いつでも開き直せます。
- 起動すると、モデルを読み込む間はトレイのアイコンが黄色になり、使えるようになると灰色になります。
- すでに起動している状態でもう一度起動すると、「すでに起動しています」と表示して終わります。2つ同時には動きません。
- 終了するときは、トレイのアイコンのメニューから「終了」を選びます。
- ログインしたときに自動で起動させるには、使い方の画面か設定画面で「ログインしたときに自動で起動する」をオンにします。

### ソースコードから起動する

Python 3.11 以降が必要です。

```
git clone https://github.com/yy8zen/privdicta.git
cd privdicta
python -m pip install -e .
python scripts/fetch_model.py      # 日本語モデル base（約140MB）を models/ にダウンロードする。最初の1回だけ
python -m privdicta        # 起動する
```

試験中の Parakeet で認識する場合は、次の手順でモデルを入れ、設定画面の「モデル」で「Parakeet」を選んでから PrivDicta を再起動します。Parakeet は base より正確ですが、句読点がほとんど付きません。モデルは約 650MB あり、配布物では Windows の Parakeet 版にだけ入っています。

```
python -m pip install -e ".[parakeet]"
python scripts/fetch_model.py parakeet
```

## 使い方

1. アプリを起動すると、タスクトレイ（macOS ではメニューバー）にマイクのアイコンが出ます。アイコンが灰色になったら使えます。モデルを読み込んでいる間は黄色です。
2. 文字を入れたい場所をクリックしてから、**Ctrl+Alt+Space**（macOS では **Control+Option+Space**）を押します。画面の下に録音ウィンドウが出て、マイクのボタンが赤く点灯します。
3. 話します。認識した文字は、話の区切りごとに録音ウィンドウに表示されます。
4. 次のどれかで録音が終わります。
   - もう一度ホットキーを押す
   - 録音ウィンドウのマイクのボタンを押す
   - 無音が60秒続く

テキストの入れ方は2種類あり、設定ファイルで選べます。

| 設定値 | 入るタイミング | 方法 |
| --- | --- | --- |
| `clipboard`（標準） | 録音の終了時に全文 | クリップボードに入れて Ctrl+V（macOS は Cmd+V）を送る。貼り付けの後、元のクリップボードの内容に戻す |
| `live` | 話の区切りが確定するたび | Windows と Linux はクリップボード経由で区切りごとに貼り付ける。macOS はキー入力として送る |

コマンドラインからも操作できます。OS のショートカットキーに割り当てる場合などに使います。

```
privdicta toggle   # 録音の開始・終了を切り替える（start / stop / reload / quit も使える）
```

`privdicta` の部分は、OS ごとに次のパスに置き換えてください。

| OS | コマンドのパス |
| --- | --- |
| Windows | `"%LOCALAPPDATA%\Programs\PrivDicta\PrivDicta.exe"` |
| macOS | `/Applications/PrivDicta.app/Contents/MacOS/PrivDicta` |
| Linux | AppImage のファイルのパス（例：`~/Applications/privdicta-0.2.0-linux-x86_64.AppImage`） |
| ソースコードから | `python -m privdicta` |

## 設定を変える

トレイのアイコンのメニューから「設定…」を選ぶと、設定画面が開きます。「保存」を押すと、アプリを再起動せずにすぐ反映されます。

| 項目 | 内容 |
| --- | --- |
| ホットキー | 欄をクリックしてから、使いたいキーの組み合わせを押します。Ctrl や Alt などの修飾キーと組み合わせてください。単独で使えるのは F1〜F20 だけです |
| 入れ方 | 録音の終了時にまとめて入れるか、話の区切りごとに入れるか |
| 無音で終了するまで | 無音がこの秒数続くと録音を終えます |
| マイク | 使うマイク。「OS の既定のマイク」なら OS の設定に従います |
| 句読点 | 認識結果のまま（文の途中の「。」は「、」に直す）／区切りの終わりに「。」か「、」を足す／句読点を入れない |
| モデル | 配布物には `base` が入っています。Windows の Parakeet 版には `parakeet` も入っています。ソースコードから動かす場合は、`python scripts/fetch_model.py small-streaming` でダウンロードすれば、話している途中から文字が出る `small-streaming` も選べます。ただし精度は base より低いです |
| 置換表 | 認識結果の中の文字列を、別の文字列に置き換えます。例えば「でぃすこーど」を「Discord」にします |

モデルを切り替えると、読み込みが終わるまで（トレイのアイコンが黄色の間）は録音できません。録音中に切り替えた場合は、録音が終わってから読み込みます。

設定は次の場所の設定ファイル（TOML）に保存されます。初回の起動時に、標準値で作られます。各項目の説明はファイルの中にコメントで書いてあります。ファイルを直接編集した場合は、トレイのメニューの「設定の再読み込み」で反映されます。

| OS | 場所 |
| --- | --- |
| Windows | `%APPDATA%\privdicta\config.toml` |
| macOS | `~/Library/Application Support/privdicta/config.toml` |
| Linux | `~/.config/privdicta/config.toml` |

設定できる項目は、ホットキー、無音で終了するまでの秒数、テキストの入れ方、クリップボードを元に戻すか、マイクのデバイス、効果音、ログイン時の自動起動、ログの出力量、認識結果の置換表です。ログは設定ファイルと同じフォルダの `privdicta.log` に出ます。

## OS ごとの注意

### macOS

配布しているアプリは Apple の署名と公証を受けていません。

- 初回の開き方は[インストールして起動する](#macosapple-silicon)を参照してください。ダブルクリックだけでは警告が出て開けません。
- 「システム設定 > プライバシーとセキュリティ」で、**マイク**と**アクセシビリティ**を許可してください。アクセシビリティは、ホットキーの検出とテキストの入力に使います。
- アップデートした後にホットキーが効かなくなったら、アクセシビリティの一覧から PrivDicta を一度削除して、もう一度許可してください。

### Linux（X11）

すべての機能が使えます。AppImage を使わずに動かす場合、Ubuntu では `libxcb-cursor0` と `libportaudio2` が必要です。

### Linux（Wayland）

Wayland では、セキュリティの仕組み上、ほかのアプリのキー入力を監視できません。そのため次の制限があります。

- ホットキーはアプリでは登録しません。OS の設定でショートカットキーを追加し、コマンド `privdicta toggle` を割り当ててください（GNOME では「設定 > キーボード > ショートカットを表示およびカスタマイズ > カスタムショートカット」）。
- テキストは `wl-copy`（パッケージ名 `wl-clipboard`）でクリップボードに入れ、`ydotool` があれば Ctrl+V を送ります。`ydotool` がない場合は、通知が出たら自分で Ctrl+V を押してください。
- ライブ入力は使えず、クリップボード方式で動きます。

## 開発

```
python -m pip install -e ".[dev]"
python scripts/fetch_model.py      # 同梱する日本語モデルを models/ にダウンロードする
python -m privdicta        # 起動する
python -m pytest                   # テスト（Linux では xvfb-run -a python -m pytest）
python scripts/benchmark_accuracy.py   # 例文を読み上げて、設定ごとの文字の誤り率と待ち時間を測る
pyinstaller packaging/privdicta.spec   # 配布用に固める
```

要件は [docs/requirements.md](docs/requirements.md) にまとめています。配布物は GitHub Actions（`.github/workflows/build.yml`）で作ります。リリースの手順は次のとおりです。

1. `src/privdicta/__init__.py` と `pyproject.toml` のバージョン番号を上げ、`docs/release-notes/v<バージョン>.md` にリリースノートを書く
2. Actions の「build」を、`release_tag` に `v<バージョン>` を指定して main で実行する（`v` で始まるタグを push しても同じ）。Windows のインストーラー、macOS の dmg（Apple Silicon 版のみ）、Linux の AppImage を添付したリリースの下書きができる。タグとコードのバージョン番号が一致しなければ、下書きを作らない
3. Actions の「publish」を、公開するタグを指定して実行する。配布ファイル、ライセンスのファイル、サードパーティのライセンス一覧がそろっていない場合や、旧名称のファイルがある場合は、公開しない

## 📄 ライセンス

### ソースコード
このリポジトリに含まれるソースコードは [MIT License](LICENSE) の下で公開されています。

### 配布バイナリ・音声認識モデルについて
リリースページで配布している実行ファイル（`.exe` / `.dmg` / `.AppImage`）には、Moonshine AI の日本語音声認識モデル `base-ja` が同梱されています。このモデルには **Moonshine AI Community License** が適用されます。全文は [packaging/MOONSHINE-LICENSE.txt](packaging/MOONSHINE-LICENSE.txt)（SECTION 2）、帰属表示は [packaging/NOTICE.txt](packaging/NOTICE.txt) にあります。

- 研究や非商用の目的では、無料で使えます。
- 商用の目的で使う場合は、Moonshine AI への登録が必要です。年間売上が100万ドルを超える組織は、別のライセンスが必要です。詳しくはライセンス全文を確認してください。
- ライブラリの moonshine-voice と、ストリーミング対応のモデル（small-streaming など）は MIT License です。

### 同梱しているそのほかのソフトウェア
配布物には、Qt / PySide6（LGPL-3.0）、pynput（LGPL-3.0）、python-xlib（LGPL-2.1 以降）、numpy、ONNX Runtime、PortAudio などを同梱しています。ライセンスの本文と、ソースコードの入手先の一覧（`THIRD-PARTY-NOTICES.md`）は、ビルドのたびに [scripts/collect_licenses.py](scripts/collect_licenses.py) が配布物の中身から作り、配布物の `third_party_licenses` フォルダに入れます。LGPL のライブラリは変更せず、利用者が差し替えられるよう、共有ライブラリと Python のソースファイルのまま同梱しています。
