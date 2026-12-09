"""Parakeet（NVIDIA Parakeet TDT-CTC 0.6B ja）で認識する（要件 R2.11）。

Moonshine と違い、Parakeet は録音を少しずつ渡して途中結果を出す使い方ができない。そこで、
話している間に Silero VAD で話の区切りを見つけ、区切りが終わるたびに、前後に少し余白を付けて
Parakeet で認識しておく。録音を止めたあとに残る処理は最後の区切りの分だけなので、長く話しても
止めてからの待ち時間は伸びない。

余白を付けるのは、区切りの判定がわずかにずれて文の頭や終わりが欠けるのを防ぐため。
Moonshine では、録音の音量を少し変えただけで文の頭（「今日は」など）が抜けることがあった。
この方式では、利用者の録音7つで、音量を変えても前後に無音を足しても結果が変わらなかった（2026年12月）。

動かすには sherpa-onnx（Apache-2.0）が要る。モデルは scripts/fetch_model.py parakeet で
models/parakeet-ja/ に置く。モデルのライセンスは CC-BY-4.0（NVIDIA）。
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np

from privdicta.recordings import resample

log = logging.getLogger(__name__)

SAMPLE_RATE = 16000
MODEL_FILE = "model.int8.onnx"
TOKENS_FILE = "tokens.txt"
VAD_FILE = "silero_vad.onnx"
FILES = (MODEL_FILE, TOKENS_FILE, VAD_FILE)

# 区切りの前と後ろに付ける余白（秒）
PRE_PAD_SEC = 0.4
POST_PAD_SEC = 0.3
# この長さの無音が続いたら区切りとみなす（秒）。VAD は、区切りの後にこの長さの無音が続いてから
# 区切りを渡すので、後ろの余白（POST_PAD_SEC）はこれ以下にする。そうしないと余白の音声がまだ届いていない
MIN_SILENCE_SEC = 0.5


@dataclass
class ParakeetModel:
    """読み込んだ Parakeet と、録音ごとに VAD を作る関数。"""
    decode: Callable[[np.ndarray], str]
    make_vad: Callable[[], object]


def load(path: Path) -> ParakeetModel:
    import sherpa_onnx

    missing = [name for name in FILES if not (path / name).is_file()]
    if missing:
        raise FileNotFoundError(f"{path} に {', '.join(missing)} がありません。"
                                "scripts/fetch_model.py parakeet でダウンロードしてください")
    recognizer = sherpa_onnx.OfflineRecognizer.from_nemo_ctc(
        model=str(path / MODEL_FILE), tokens=str(path / TOKENS_FILE),
        num_threads=max(1, min(4, os.cpu_count() or 1)))

    def decode(audio: np.ndarray) -> str:
        stream = recognizer.create_stream()
        stream.accept_waveform(SAMPLE_RATE, audio)
        recognizer.decode_stream(stream)
        return stream.result.text

    def make_vad():
        config = sherpa_onnx.VadModelConfig()
        config.silero_vad.model = str(path / VAD_FILE)
        config.silero_vad.min_silence_duration = MIN_SILENCE_SEC
        config.silero_vad.min_speech_duration = 0.25
        config.silero_vad.max_speech_duration = 20  # Parakeet に渡す1区切りの上限
        config.sample_rate = SAMPLE_RATE
        return sherpa_onnx.VoiceActivityDetector(config, buffer_size_in_seconds=600)

    decode(np.zeros(SAMPLE_RATE, dtype=np.float32))  # 初回だけ遅いので、読み込み時に1回動かしておく
    return ParakeetModel(decode, make_vad)


class ParakeetStream:
    """1回の録音。Moonshine のストリームと同じく add_audio / stop / close を持つ。

    on_partial(line_id)        : 話し始めを見つけた（録音ウィンドウに「…」を出すのに使う）
    on_completed(line_id, text): 区切りを認識し終えた
    on_activity()              : 声が続いている（無音タイムアウトの計測をやり直すのに使う）
    """

    def __init__(self, model: ParakeetModel, on_partial: Callable[[int], None],
                 on_completed: Callable[[int, str], None], on_activity: Callable[[], None]):
        self._decode = model.decode
        self._vad = model.make_vad()
        self._on_partial = on_partial
        self._on_completed = on_completed
        self._on_activity = on_activity
        self._chunks: list[np.ndarray] = []
        self._next_id = 0
        self._open_id: int | None = None  # 話し始めを知らせたが、まだ認識し終えていない区切り

    def start(self) -> None:
        pass

    def add_audio(self, audio, rate: int) -> None:
        audio = resample(np.asarray(audio, dtype=np.float32), rate)
        self._chunks.append(audio)
        self._vad.accept_waveform(audio)
        if self._vad.is_speech_detected():
            self._on_activity()
            if self._open_id is None:
                self._open_id = self._take_id()
                self._on_partial(self._open_id)
        self._drain()

    def stop(self) -> None:
        """残りの音声を区切りとして認識する。"""
        self._vad.flush()
        self._drain()
        if self._open_id is not None:  # 話し始めに見えたが、区切りにならなかった
            self._on_completed(self._open_id, "")
            self._open_id = None

    def close(self) -> None:
        self._chunks = []

    # ---- 内部 ----

    def _take_id(self) -> int:
        self._next_id += 1
        return self._next_id

    def _drain(self) -> None:
        while not self._vad.empty():
            segment = self._vad.front
            self._vad.pop()
            line_id = self._open_id if self._open_id is not None else self._take_id()
            self._open_id = None
            text = self._decode(self._padded(segment.start, len(segment.samples)))
            self._on_completed(line_id, text)

    def _padded(self, start: int, length: int) -> np.ndarray:
        audio = np.concatenate(self._chunks) if len(self._chunks) > 1 else self._chunks[0]
        self._chunks = [audio]
        begin = max(0, start - int(PRE_PAD_SEC * SAMPLE_RATE))
        end = min(len(audio), start + length + int(POST_PAD_SEC * SAMPLE_RATE))
        return audio[begin:end]
