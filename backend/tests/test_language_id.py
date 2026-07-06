import math
import struct
import wave

import pytest
from langdetect import DetectorFactory

from app.models.enums import Modality
from app.services.language_id import (
    detect_language_for_file,
    detect_language_from_audio,
    detect_language_from_text,
)

DetectorFactory.seed = 0


def _write_tone_wav(path, duration_seconds: float = 1.0, framerate: int = 16000) -> None:
    with wave.open(str(path), "w") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(framerate)
        for i in range(int(framerate * duration_seconds)):
            value = int(3000 * math.sin(2 * math.pi * 440 * i / framerate))
            wav_file.writeframes(struct.pack("<h", value))


# --- text detection ---


def test_detect_english_text():
    text = (
        "The quick brown fox jumps over the lazy dog. "
        "Language detection works well for English text."
    )
    result = detect_language_from_text(text)
    assert result["language"] == "en"
    assert result["confidence"] > 0.5


def test_detect_chinese_text():
    text = (
        "这是一段中文测试文字，用于测试语言识别功能是否正常工作。"
        "系统应该正确识别这是中文，并返回相应的置信度。"
    )
    result = detect_language_from_text(text)
    assert result["language"] in ("zh-cn", "zh-tw")
    assert result["confidence"] > 0.5


def test_detect_spanish_text():
    text = (
        "El rápido zorro marrón salta sobre el perro perezoso. "
        "La detección de idiomas funciona bien para el español."
    )
    result = detect_language_from_text(text)
    assert result["language"] == "es"
    assert result["confidence"] > 0.5


def test_detect_arabic_text():
    text = (
        "هذا نص عربي لاختبار التعرف على اللغة. "
        "يجب أن يتعرف النظام على هذا النص باعتباره عربياً."
    )
    result = detect_language_from_text(text)
    assert result["language"] == "ar"
    assert result["confidence"] > 0.5


def test_detect_empty_text_returns_unknown():
    result = detect_language_from_text("   ")
    assert result["language"] == "unknown"
    assert result["confidence"] == 0.0


def test_detect_document_language(tmp_path):
    path = tmp_path / "hello.txt"
    path.write_text(
        "This is a sample English document for testing language identification. "
        "It contains enough words for reliable detection."
    )
    result = detect_language_for_file(str(path), Modality.DOCUMENT)
    assert result["language"] == "en"
    assert result["confidence"] > 0.5


def test_detect_pcap_returns_unknown(tmp_path):
    path = tmp_path / "capture.pcap"
    path.write_bytes(b"\xd4\xc3\xb2\xa1")
    result = detect_language_for_file(str(path), Modality.PCAP)
    assert result["language"] == "unknown"
    assert result["confidence"] == 0.0


def test_detect_audio_language_uses_whisper(tmp_path, monkeypatch):
    path = tmp_path / "tone.wav"
    _write_tone_wav(path)

    from app.services import language_id

    class _MockInfo:
        language = "en"
        language_probability = 0.97

    class _MockModel:
        def transcribe(self, audio_path, **kwargs):
            return iter([]), _MockInfo()

    monkeypatch.setattr(language_id, "_whisper_model", _MockModel())

    result = detect_language_from_audio(str(path))
    assert result["language"] == "en"
    assert result["confidence"] == 0.97


def test_detect_video_file_dispatches_to_audio(tmp_path, monkeypatch):
    path = tmp_path / "clip.mp4"
    path.write_bytes(b"\x00" * 16)

    from app.services import language_id

    class _MockInfo:
        language = "fr"
        language_probability = 0.91

    class _MockModel:
        def transcribe(self, audio_path, **kwargs):
            return iter([]), _MockInfo()

    monkeypatch.setattr(language_id, "_whisper_model", _MockModel())

    result = detect_language_for_file(str(path), Modality.VIDEO)
    assert result["language"] == "fr"
    assert result["confidence"] == 0.91
