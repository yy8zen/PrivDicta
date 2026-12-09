from types import SimpleNamespace

import numpy as np

from privdicta import parakeet
from privdicta.parakeet import ParakeetModel, ParakeetStream

RATE = parakeet.SAMPLE_RATE


class FakeVad:
    """speech に与えた範囲（サンプル位置）を声とみなす偽の VAD。"""

    def __init__(self, speech):
        self.speech = list(speech)
        self.pos = 0
        self.queue = []
        self.flushed = False

    def accept_waveform(self, audio):
        self.pos += len(audio)
        # 本物の VAD と同じく、区切りの後に MIN_SILENCE_SEC の無音が続いてから区切りを渡す
        silence = int(parakeet.MIN_SILENCE_SEC * RATE)
        while self.speech and self.speech[0][1] + silence <= self.pos:
            start, end = self.speech.pop(0)
            self.queue.append(SimpleNamespace(start=start, samples=np.zeros(end - start)))

    def is_speech_detected(self):
        return bool(self.speech) and self.speech[0][0] <= self.pos

    def empty(self):
        return not self.queue

    @property
    def front(self):
        return self.queue[0]

    def pop(self):
        self.queue.pop(0)

    def flush(self):
        self.flushed = True
        for start, _ in self.speech:  # 終わる前に止めた区切りは、録音の終わりまでとする
            self.queue.append(SimpleNamespace(start=start, samples=np.zeros(self.pos - start)))
        self.speech = []


def run(speech, total, block=1024, rate=RATE):
    decoded, events = [], []

    def decode(audio):
        decoded.append(len(audio))
        return f"区切り{len(decoded)}"

    vad = FakeVad(speech)
    stream = ParakeetStream(ParakeetModel(decode, lambda: vad),
                            lambda i: events.append(("partial", i)),
                            lambda i, t: events.append(("done", i, t)),
                            lambda: events.append("activity"))
    audio = np.zeros(total * rate // RATE, dtype=np.float32)
    for i in range(0, len(audio), block):
        stream.add_audio(audio[i:i + block], rate)
    stream.stop()
    stream.close()
    return decoded, [e for e in events if e != "activity"], events


def test_segments_get_padding_and_ids():
    pre, post = int(parakeet.PRE_PAD_SEC * RATE), int(parakeet.POST_PAD_SEC * RATE)
    decoded, events, _ = run([(16000, 32000), (48000, 64000)], 96000)
    # 区切りの前後に余白を付けて認識する
    assert decoded == [16000 + pre + post, 16000 + pre + post]
    assert events == [("partial", 1), ("done", 1, "区切り1"), ("partial", 2), ("done", 2, "区切り2")]


def test_padding_is_clipped_at_the_edges():
    post = int(parakeet.POST_PAD_SEC * RATE)
    decoded, *_ = run([(1000, 20000)], 20500)
    assert decoded == [20000 + min(post, 500)]  # 録音の前と後ろより外は取らない


def test_stop_completes_open_segment():
    decoded, events, raw = run([(8000, 10 ** 9)], 32000)  # 話している途中で止めた
    assert events == [("partial", 1), ("done", 1, "区切り1")]
    assert "activity" in raw


def test_no_speech_inserts_nothing():
    decoded, events, _ = run([], 32000)
    assert decoded == [] and events == []


def test_other_sample_rates_are_resampled():
    decoded, *_ = run([(16000, 32000)], 64000, rate=48000)
    assert decoded and decoded[0] == 16000 + int(parakeet.PRE_PAD_SEC * RATE) + int(parakeet.POST_PAD_SEC * RATE)


def test_post_padding_fits_in_the_silence_before_a_segment_is_reported():
    assert parakeet.POST_PAD_SEC <= parakeet.MIN_SILENCE_SEC
