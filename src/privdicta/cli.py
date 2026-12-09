"""コマンドラインの入口。

    privdicta            常駐を開始する
    privdicta toggle     録音の開始・終了を切り替える（start / stop / reload / quit も使える）
    privdicta --self-test base 結果.txt
                         同梱のモデルを読み込めるかを確かめ、結果をファイルに書く（CI 用）
"""

from __future__ import annotations

import argparse
import sys

from privdicta import __version__

CLIENT_COMMANDS = ("toggle", "start", "stop", "reload", "quit")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="privdicta",
                                     description="ローカルで動く日本語音声入力ツール")
    parser.add_argument("command", nargs="?", choices=CLIENT_COMMANDS,
                        help="常駐中のプロセスに送る指示。省略すると常駐を開始する")
    parser.add_argument("--version", action="version", version=__version__)
    # 配布物が動くかを CI で確かめるためのもの。Windows の exe は標準出力を持たないので、結果はファイルに書く
    parser.add_argument("--self-test", nargs=2, metavar=("MODEL", "OUTPUT"), help=argparse.SUPPRESS)
    args = parser.parse_args(argv)

    if args.self_test:
        return _self_test(*args.self_test)

    if args.command:
        return _client(args.command)
    return _run()


def _self_test(model_arch: str, output: str) -> int:
    from pathlib import Path

    from privdicta.engine import self_test

    try:
        result, code = self_test(model_arch), 0
    except Exception as e:
        result, code = f"failed {model_arch}: {type(e).__name__}: {e}", 1
    Path(output).write_text(result + "\n", encoding="utf-8")
    return code


def _client(command: str) -> int:
    from PySide6.QtCore import QCoreApplication

    from privdicta import ipc

    _app = QCoreApplication(sys.argv[:1])
    reply = ipc.send(command)
    if reply is None:
        print("PrivDicta は起動していません", file=sys.stderr)
        return 1
    print(reply)
    return 0 if reply.startswith("ok") else 1


def _run() -> int:
    from PySide6.QtWidgets import QApplication

    from privdicta.app import DictateApp, setup_logging

    setup_logging()
    qt_app = QApplication(sys.argv[:1])
    qt_app.setApplicationName("PrivDicta")
    qt_app.setQuitOnLastWindowClosed(False)  # 録音ウィンドウを閉じても終了しない
    app = DictateApp(qt_app)
    if not app.start():
        print("PrivDicta はすでに起動しています", file=sys.stderr)
        return 1
    return qt_app.exec()
