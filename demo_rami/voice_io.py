"""
demo_rami/voice_io.py
---------------------
سمع ونطق الديمو، الاثنان عبر OpenAI (قرار أحمد: أفضل التقاط للعربية وأقل تأخير):

- MicRecorder : تسجيل من المايك (sounddevice) بإنهاء تلقائي بعد صمتٍ يعقب الكلام،
  ومهلة «لا كلام» كي لا يعلق الدور. يُرجع WAV bytes جاهزة للإرسال.
- OpenAISTT   : تفريغ عبر gpt-4o-mini-transcribe (تلميح اللغة يُحسّن الدقة بعد
  اختيار المريض لغته).
- Speaker     : نطق عبر gpt-4o-mini-tts (صوت واحد متعدد اللغات) بتقسيم النص إلى
  جُمل وتوليد الجملة التالية أثناء تشغيل الحالية — يقلّل التأخير المحسوس كثيراً.
"""
from __future__ import annotations

import io
import os
import queue
import re
import tempfile
import threading
import wave

import numpy as np

from demo_rami import config as cfg


# ─────────────────────────────────────────────────────────────────────────────
# التسجيل من المايك
# ─────────────────────────────────────────────────────────────────────────────

class MicRecorder:
    """يسجّل دوراً واحداً من كلام المريض. يُرجع WAV bytes أو None إن لم يُسمع كلام."""

    def record(self) -> bytes | None:
        import sounddevice as sd
        block = int(cfg.SAMPLE_RATE * 0.1)               # كتل 100ms
        frames: list[np.ndarray] = []
        speech_started = False
        silent_blocks = 0
        max_blocks = int(cfg.MAX_UTTERANCE_S / 0.1)
        pre_blocks = int(cfg.PRE_SPEECH_TIMEOUT_S / 0.1)
        tail_blocks = int(cfg.SILENCE_TAIL_S / 0.1)

        with sd.InputStream(samplerate=cfg.SAMPLE_RATE, channels=1, dtype="float32") as stream:
            for i in range(max_blocks):
                data, _ = stream.read(block)
                mono = data[:, 0]
                frames.append(mono)
                rms = float(np.sqrt(np.mean(mono ** 2)) + 1e-9)
                if rms >= cfg.ENERGY_THRESHOLD:
                    speech_started = True
                    silent_blocks = 0
                elif speech_started:
                    silent_blocks += 1
                    if silent_blocks >= tail_blocks:
                        break
                elif i >= pre_blocks:
                    return None                          # لم يبدأ كلام — لا نعلق

        if not speech_started or not frames:
            return None
        return _to_wav_bytes(np.concatenate(frames))


def _to_wav_bytes(audio: np.ndarray) -> bytes:
    pcm = (np.clip(audio, -1.0, 1.0) * 32767).astype("<i2").tobytes()
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(cfg.SAMPLE_RATE)
        w.writeframes(pcm)
    return buf.getvalue()


# ─────────────────────────────────────────────────────────────────────────────
# التفريغ (STT)
# ─────────────────────────────────────────────────────────────────────────────

class OpenAISTT:
    def __init__(self, client) -> None:
        self._client = client

    def transcribe(self, wav_bytes: bytes, language: str | None = None) -> str:
        """فرّغ WAV إلى نص. language ('ar'/'en') تلميح اختياري يرفع الدقة."""
        kwargs = {}
        if language in ("ar", "en"):
            kwargs["language"] = language
        resp = self._client.audio.transcriptions.create(
            model=cfg.STT_MODEL,
            file=("speech.wav", io.BytesIO(wav_bytes), "audio/wav"),
            **kwargs)
        return (resp.text or "").strip()


# ─────────────────────────────────────────────────────────────────────────────
# النطق (TTS) مع خطّ أنابيب جُمل
# ─────────────────────────────────────────────────────────────────────────────

_SENTENCE_RE = re.compile(r"[^.!?؟…\n]+[.!?؟…\n]?")


def split_chunks(text: str, min_chars: int = cfg.TTS_MIN_CHUNK_CHARS) -> list[str]:
    """قسّم النص إلى جُمل، مع دمج القصيرة — نداء TTS لكل مقطع، فالمقاطع الأقل أسرع."""
    parts = [m.group().strip() for m in _SENTENCE_RE.finditer(text) if m.group().strip()]
    chunks: list[str] = []
    buf = ""
    for p in parts:
        buf = (buf + " " + p).strip()
        if len(buf) >= min_chars:
            chunks.append(buf)
            buf = ""
    if buf:
        chunks.append(buf)
    return chunks or ([text.strip()] if text.strip() else [])


class Speaker:
    """نطق OpenAI: يولّد المقطع التالي في خيط بينما يُشغَّل الحالي (تأخير أقل)."""

    def __init__(self, client) -> None:
        self._client = client
        import pygame
        pygame.mixer.init()
        self._pygame = pygame

    def _synth(self, text: str) -> str:
        path = tempfile.mktemp(suffix=".mp3")
        with self._client.audio.speech.with_streaming_response.create(
                model=cfg.TTS_MODEL, voice=cfg.TTS_VOICE, input=text) as resp:
            resp.stream_to_file(path)
        return path

    def _play(self, path: str) -> None:
        m = self._pygame.mixer.music
        m.load(path)
        m.play()
        while m.get_busy():
            self._pygame.time.wait(60)
        m.unload()
        try:
            os.remove(path)
        except OSError:
            pass

    def speak(self, text: str) -> None:
        chunks = split_chunks(text)
        if not chunks:
            return
        q: queue.Queue[str | None] = queue.Queue()

        def producer() -> None:
            try:
                for ch in chunks:
                    q.put(self._synth(ch))
            except Exception as exc:  # noqa: BLE001 - فشل النطق لا يوقف الحوار
                print(f"[tts] فشل توليد الصوت: {exc}")
            finally:
                q.put(None)

        t = threading.Thread(target=producer, daemon=True)
        t.start()
        while True:
            path = q.get()
            if path is None:
                break
            try:
                self._play(path)
            except Exception as exc:  # noqa: BLE001
                print(f"[tts] فشل تشغيل الصوت: {exc}")
        t.join()

    def close(self) -> None:
        try:
            self._pygame.mixer.quit()
        except Exception:  # noqa: BLE001
            pass


class PrintSpeaker:
    """بديل صامت (--mute أو فشل الصوت): يطبع ما كان الروبوت سيقوله."""

    def speak(self, text: str) -> None:
        print(f"🔊 د. رامي: {text}")

    def close(self) -> None:
        pass
