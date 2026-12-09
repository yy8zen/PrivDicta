"""同梱する日本語モデルを models/ にダウンロードする（ビルド前に1回実行する）。

    python scripts/fetch_model.py                 # base-ja（同梱する標準のモデル）
    python scripts/fetch_model.py small-streaming # small-streaming-ja
    python scripts/fetch_model.py tiny-streaming  # tiny-streaming-ja
    python scripts/fetch_model.py parakeet        # 試験中の Parakeet（約 650MB。sherpa-onnx の GitHub リリースから）

アプリ本体はネットワーク通信をしない（要件 R2.3）。ダウンロードはこのスクリプトだけが行う。
"""

from __future__ import annotations

import shutil
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from privdicta.engine import MODEL_DIRS  # noqa: E402


SHERPA_RELEASE = "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/"
PARAKEET_ARCHIVE = "sherpa-onnx-nemo-parakeet-tdt_ctc-0.6b-ja-35000-int8"
PARAKEET_NOTICE = """\
このフォルダのファイルは、PrivDicta が作ったものではありません。

model.int8.onnx, tokens.txt
  NVIDIA Parakeet TDT-CTC 0.6B ja（nvidia/parakeet-tdt_ctc-0.6b-ja）を sherpa-onnx 用に変換したもの
  ライセンス：CC-BY-4.0（https://creativecommons.org/licenses/by/4.0/）
  著作権者：NVIDIA Corporation
  元のモデル：https://huggingface.co/nvidia/parakeet-tdt_ctc-0.6b-ja
  変換：k2-fsa/sherpa-onnx（https://github.com/k2-fsa/sherpa-onnx/releases/tag/asr-models）

silero_vad.onnx
  Silero VAD（https://github.com/snakers4/silero-vad）
  ライセンス：MIT
"""


def safe_extract(tar: tarfile.TarFile, dest: Path) -> None:
    """書庫の外にファイルを書き出させない。"""
    try:
        tar.extractall(dest, filter="data")
    except TypeError:  # filter がない古い Python 3.11
        root = dest.resolve()
        for m in tar.getmembers():
            if not (m.isfile() or m.isdir()) or not (root / m.name).resolve().is_relative_to(root):
                raise RuntimeError(f"書庫に不正な項目があります: {m.name}")
        tar.extractall(dest)


def fetch_parakeet(dest: Path) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        print("Parakeet のモデルをダウンロードしています（約 490MB）…", flush=True)
        archive = tmp / "parakeet.tar.bz2"
        urllib.request.urlretrieve(f"{SHERPA_RELEASE}{PARAKEET_ARCHIVE}.tar.bz2", archive)
        with tarfile.open(archive) as tar:
            safe_extract(tar, tmp)
        staged = tmp / "staged"
        staged.mkdir()
        for name in ("model.int8.onnx", "tokens.txt"):
            shutil.move(str(tmp / PARAKEET_ARCHIVE / name), staged / name)
        urllib.request.urlretrieve(f"{SHERPA_RELEASE}silero_vad.onnx", staged / "silero_vad.onnx")
        (staged / "README.txt").write_text(PARAKEET_NOTICE, encoding="utf-8")
        if dest.exists():
            shutil.rmtree(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(staged), dest)


def fetch(arch_key: str, force: bool = True) -> Path:
    """モデルを models/ に保存し、その場所を返す。force=False なら、すでにあれば何もしない。"""
    if arch_key == "parakeet":
        dest = ROOT / "models" / MODEL_DIRS[arch_key][0]
        if force or not dest.is_dir():
            fetch_parakeet(dest)
        return dest
    from moonshine_voice import ModelArch
    from moonshine_voice.download import get_model_for_language

    dirname, arch_name = MODEL_DIRS[arch_key]
    dest = ROOT / "models" / dirname
    if dest.is_dir() and not force:
        return dest
    with tempfile.TemporaryDirectory() as tmp:
        path, _ = get_model_for_language("ja", ModelArch[arch_name], cache_root=Path(tmp))
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(path, dest)
    return dest


def main(argv: list[str]) -> int:
    # Windows のコンソール（cp1252 など）でも日本語のメッセージで落ちないようにする
    sys.stdout.reconfigure(errors="replace")
    arch_key = argv[0] if argv else "base"
    if arch_key not in MODEL_DIRS:
        print(f"モデルの種類は {', '.join(MODEL_DIRS)} のどれかを指定してください")
        return 2
    dest = fetch(arch_key)
    total = sum(f.stat().st_size for f in dest.rglob("*") if f.is_file())
    print(f"{dest} に保存しました（{total / 1e6:.1f}MB）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
