"""マイク入力と Moonshine のストリーミング認識（要件 R2）。

マイクのコールバックは音声をキューに入れるだけにし、認識は専用のスレッドで行う。
認識結果は Qt のシグナルで UI スレッドに渡す（シグナルはスレッドをまたいでも安全に届く）。
"""

from __future__ import annotations

import logging
import queue
import threading
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from privdicta.platform_info import resource_root

log = logging.getLogger(__name__)

SAMPLE_RATE = 16000
BLOCK_FRAMES = 1024

PARAKEET = "PARAKEET"

# model_arch の設定値 → 同梱ディレクトリ名と ModelArch の名前
MODEL_DIRS = {
    "small-streaming": ("small-streaming-ja", "SMALL_STREAMING"),
    "tiny-streaming": ("tiny-streaming-ja", "TINY_STREAMING"),
    # ストリーミング非対応。区切りが確定するまで途中結果は出ないが、Small Streaming より大きい
    "base": ("base-ja", "BASE"),
    # Moonshine ではなく Parakeet（sherpa-onnx）で認識する。Windows の Parakeet 版の配布物にだけ入っている（要件 R2.11）
    "parakeet": ("parakeet-ja", PARAKEET),
}
# Moonshine の認識エンジンに渡す設定（要件 R2.9）。
# max_tokens_per_second は、1秒の音声あたりに出す文字（トークン）の上限で、繰り返しの暴走を止めるためのもの。
# 既定値の 6.5 は英語向けで、日本語では正しい出力まで途中で切ってしまう。公式ドキュメントは日本語に 13.0 を推奨している
# （docs/api/options.md、docs/models/accuracy.md、2026年11月に確認）
TRANSCRIBER_OPTIONS = {"max_tokens_per_second": "13.0"}

BUNDLED_ARCH = "base"  # 配布物に同梱するモデル


@dataclass
class ModelSpec:
    path: Path
    arch_name: str


def resolve_model(model_dir: str, model_arch: str) -> ModelSpec:
    """使うモデルの場所を決める。

    model_dir が空なら、同梱のモデル置き場（models/）から model_arch のモデルを探す（要件 R2.2）。
    配布物に入っているのは small-streaming だけなので、ほかの種類は開発時に
    scripts/fetch_model.py でダウンロードしたものを使う。
    """
    dirname, arch_name = MODEL_DIRS[model_arch]
    if model_dir:
        return ModelSpec(Path(model_dir).expanduser(), arch_name)
    return ModelSpec(resource_root() / "models" / dirname, arch_name)


def find_input_device(name: str):
    """設定のデバイス名（部分一致）からデバイス番号を返す。空なら None（OS の既定）。"""
    if not name:
        return None
    import sounddevice as sd

    needle = name.lower()
    for index, dev in enumerate(sd.query_devices()):
        if dev.get("max_input_channels", 0) > 0 and needle in dev.get("name", "").lower():
            return index
    raise LookupError(f"マイク {name!r} が見つかりません")


def list_input_devices() -> list[str]:
    """マイクの名前の一覧。Windows では同じマイクが API ごとに並ぶので、重複を除く。"""
    try:
        import sounddevice as sd

        names = [d.get("name", "") for d in sd.query_devices() if d.get("max_input_channels", 0) > 0]
    except Exception:
        log.exception("マイクの一覧を取得できませんでした")
        return []
    return list(dict.fromkeys(n for n in names if n))


def available_models(model_dir: str = "") -> list[str]:
    """ディスクにあって選べるモデルの種類。model_dir を指定した場合は、全種類を選べることにする。"""
    if model_dir:
        return list(MODEL_DIRS)
    return [key for key, (dirname, _) in MODEL_DIRS.items()
            if (resource_root() / "models" / dirname).is_dir()]


def load_transcriber(spec: ModelSpec):
    """モデルを読み込む。Parakeet なら ParakeetModel、それ以外は Moonshine の Transcriber を返す。"""
    if not spec.path.is_dir():
        raise FileNotFoundError(f"モデルが見つかりません: {spec.path}")
    if spec.arch_name == PARAKEET:
        from privdicta import parakeet

        return parakeet.load(spec.path)
    from moonshine_voice import ModelArch, Transcriber

    return Transcriber(str(spec.path), ModelArch[spec.arch_name], options=dict(TRANSCRIBER_OPTIONS))


def self_test(model_arch: str) -> str:
    """同梱のモデルを読み込み、1秒の無音を認識してみる。配布物が動くかを CI で確かめるために使う。"""
    import numpy as np

    spec = resolve_model("", model_arch)
    model = load_transcriber(spec)
    silence = np.zeros(SAMPLE_RATE, dtype=np.float32)
    if spec.arch_name == PARAKEET:
        model.make_vad()
        text = model.decode(silence)
    else:
        try:
            transcript = model.transcribe_without_streaming(silence.tolist(), SAMPLE_RATE)
            text = "".join(line.text for line in transcript.lines if line.text)
        finally:
            model.close()
    return f"ok {model_arch} {spec.path} {text!r}"


class Engine(QObject):
    """認識エンジン。`load()` の後、`start()` と `stop()` を繰り返し呼べる。"""

    loaded = Signal()
    load_failed = Signal(str)
    # 認識中の区切りの途中結果（line_id, text）。録音ウィンドウの表示に使う（要件 R4.4）
    line_changed = Signal(object, str)
    # 確定した区切り（line_id, text）（要件 R2.7）
    line_completed = Signal(object, str)
    # 発話を検出した。無音タイムアウトの計測をやり直すのに使う（要件 R3.2）
    activity = Signal()
    # 1回の録音の音声（numpy の配列, サンプリングレート）。keep_audio が真のときだけ、finished の直前に出す（要件 R2.10）
    recorded = Signal(object, int)
    # stop() の後、残りの音声の認識が終わった
    finished = Signal()
    failed = Signal(str)

    _STOP = object()

    def __init__(self) -> None:
        super().__init__()
        self._transcriber = None
        self._backend: str | None = None  # 読み込んだエンジン。"moonshine" か "parakeet"
        self._commands: queue.Queue = queue.Queue()
        self._audio_stream = None
        self.keep_audio = False  # 真なら、録音の音声を recorded で渡す
        self._worker = threading.Thread(target=self._run, name="privdicta-engine", daemon=True)
        self._worker.start()

    # ---- UI スレッドから呼ぶ ----

    def load(self, spec: ModelSpec) -> None:
        self._commands.put(("load", spec))

    @property
    def is_loaded(self) -> bool:
        return self._transcriber is not None

    def start(self, device_name: str) -> None:
        import sounddevice as sd

        device = find_input_device(device_name)
        self._commands.put(("begin", None))
        try:
            self._audio_stream = self._open_stream(sd, device)
        except Exception:
            self._commands.put(("end", None))
            raise

    def stop(self) -> None:
        if self._audio_stream is not None:
            try:
                self._audio_stream.stop()
                self._audio_stream.close()
            finally:
                self._audio_stream = None
        self._commands.put(("end", None))

    def shutdown(self) -> None:
        self.stop()
        self._commands.put(("quit", None))

    # ---- マイク ----

    def _open_stream(self, sd, device):
        def callback(indata, frames, time_info, status):  # PortAudio のスレッド
            if status:
                log.debug("マイク入力の状態: %s", status)
            self._commands.put(("audio", (indata[:, 0].copy(), rate)))

        try:
            rate = SAMPLE_RATE
            stream = sd.InputStream(samplerate=rate, blocksize=BLOCK_FRAMES, device=device,
                                    channels=1, dtype="float32", callback=callback)
        except Exception:
            # 16kHz を受け付けないデバイスでは、デバイス本来のレートで録って Moonshine に変換させる
            rate = int(sd.query_devices(device, "input")["default_samplerate"])
            stream = sd.InputStream(samplerate=rate, blocksize=BLOCK_FRAMES, device=device,
                                    channels=1, dtype="float32", callback=callback)
        stream.start()
        return stream

    # ---- 認識スレッド ----

    def _run(self) -> None:
        stream = None
        kept: list = []
        kept_rate = SAMPLE_RATE
        while True:
            command, payload = self._commands.get()
            try:
                if command == "load":
                    self._load(payload)
                elif command == "begin":
                    kept = []
                    stream = self._begin()
                elif command == "audio" and stream is not None:
                    audio, rate = payload
                    if self.keep_audio:
                        kept.append(audio)
                        kept_rate = rate
                    stream.add_audio(audio.tolist() if self._backend == "moonshine" else audio, rate)
                elif command == "end" and stream is not None:
                    stream.stop()  # 残りの音声を認識し、最後のイベントを出す
                    stream.close()
                    stream = None
                    if kept:
                        import numpy as np

                        self.recorded.emit(np.concatenate(kept), kept_rate)
                        kept = []
                    self.finished.emit()
                elif command == "quit":
                    return
            except Exception as e:  # pragma: no cover - ネイティブ側の失敗
                log.exception("認識でエラーが起きました")
                if stream is not None:
                    try:
                        stream.close()
                    except Exception:
                        pass
                    stream = None
                self.failed.emit(str(e))
                self.finished.emit()

    def _load(self, spec: ModelSpec) -> None:
        backend = "parakeet" if spec.arch_name == PARAKEET else "moonshine"
        try:
            if self._backend is not None and backend != self._backend:
                # Moonshine と sherpa-onnx は版の違う ONNX Runtime を使い、Windows では
                # 1つのプロセスに1つの版しか読み込めない。切り替えは再起動のときに行う
                raise RuntimeError("Moonshine と Parakeet を切り替えるには、PrivDicta を再起動してください")
            self._transcriber = load_transcriber(spec)
            self._backend = backend
        except Exception as e:
            log.exception("モデルの読み込みに失敗しました")
            self.load_failed.emit(str(e))
            return
        log.info("モデルを読み込みました: %s", spec.path)
        self.loaded.emit()

    def _begin(self):
        if self._transcriber is None:
            raise RuntimeError("モデルを読み込んでいません")
        if self._backend == "parakeet":
            from privdicta.parakeet import ParakeetStream

            def partial(line_id: int) -> None:
                self.activity.emit()
                self.line_changed.emit(line_id, "…")

            def completed(line_id: int, text: str) -> None:
                self.activity.emit()
                self.line_completed.emit(line_id, text)

            return ParakeetStream(self._transcriber, partial, completed, self.activity.emit)
        from moonshine_voice import LineCompleted, LineStarted, LineTextChanged

        stream = self._transcriber.create_stream()

        def listener(event) -> None:
            line = getattr(event, "line", None)
            if line is None:
                if hasattr(event, "error"):
                    log.error("認識のエラー: %s", event.error)
                return
            if isinstance(event, (LineStarted, LineTextChanged)):
                self.activity.emit()
                self.line_changed.emit(int(line.line_id), line.text or "")
            elif isinstance(event, LineCompleted):
                self.activity.emit()
                self.line_completed.emit(int(line.line_id), line.text or "")

        stream.add_listener(listener)
        stream.start()
        return stream
