"""Audio Transcription - Convert audio to text."""

import io
from typing import Optional, List, Dict, Any
from dataclasses import dataclass
from enum import Enum
import logging
import base64

logger = logging.getLogger(__name__)


class AudioFormat(Enum):
    """Supported audio formats."""

    MP3 = "mp3"
    WAV = "wav"
    M4A = "m4a"
    WEBM = "webm"
    OGG = "ogg"
    FLAC = "flac"


@dataclass
class AudioInfo:
    """Information about an audio file."""

    format: AudioFormat
    duration_seconds: Optional[float] = None
    sample_rate: Optional[int] = None
    channels: Optional[int] = None
    size_bytes: int = 0


@dataclass
class TranscriptionResult:
    """Result of audio transcription."""

    text: str
    duration_seconds: Optional[float] = None
    language: Optional[str] = None
    segments: List[Dict[str, Any]] = None


@dataclass
class TranscriptionConfig:
    """Configuration for audio transcription."""

    model: str = "whisper-1"
    language: Optional[str] = None
    response_format: str = "verbose_json"
    temperature: float = 0.0


class AudioTranscriber:
    """Transcribe audio files."""

    def __init__(self, config: Optional[TranscriptionConfig] = None):
        self.config = config or TranscriptionConfig()
        self._openai_client = None

    def _get_openai_client(self):
        """Get or create OpenAI client."""
        if self._openai_client is None:
            try:
                import openai

                self._openai_client = openai.OpenAI()
            except ImportError:
                raise ImportError("openai package required for transcription")
        return self._openai_client

    def transcribe(self, audio_data: bytes) -> TranscriptionResult:
        """Transcribe audio to text using OpenAI Whisper."""
        try:
            client = self._get_openai_client()

            audio_file = io.BytesIO(audio_data)
            audio_file.name = "audio.mp3"

            response = client.audio.transcriptions.create(
                model=self.config.model,
                file=audio_file,
                response_format=self.config.response_format,
                language=self.config.language,
                temperature=self.config.temperature,
            )

            if self.config.response_format == "verbose_json":
                return TranscriptionResult(
                    text=response.text,
                    duration_seconds=getattr(response, "duration", None),
                    language=getattr(response, "language", None),
                    segments=getattr(response, "segments", []),
                )
            else:
                return TranscriptionResult(text=response.text)

        except Exception as e:
            logger.error(f"Transcription failed: {e}")
            raise

    def transcribe_file(self, file_path: str) -> TranscriptionResult:
        """Transcribe audio from file path."""
        with open(file_path, "rb") as f:
            audio_data = f.read()
        return self.transcribe(audio_data)

    def detect_format(self, audio_data: bytes) -> AudioFormat:
        """Detect audio format from bytes."""
        if audio_data.startswith(b"ID3") or audio_data.startswith(b"\xff\xfb"):
            return AudioFormat.MP3
        elif audio_data.startswith(b"RIFF"):
            return AudioFormat.WAV
        elif audio_data.startswith(b"fLaC"):
            return AudioFormat.FLAC
        elif audio_data.startswith(b"OggS"):
            return AudioFormat.OGG
        elif audio_data.startswith(b"\x1a\x45\xdf\xa3"):
            return AudioFormat.WEBM
        else:
            return AudioFormat.MP3

    def validate_audio(self, audio_data: bytes) -> tuple[bool, Optional[str]]:
        """Validate audio for transcription.

        Returns:
            Tuple of (valid, error_message)
        """
        if len(audio_data) == 0:
            return False, "Audio data is empty"

        if len(audio_data) > 25 * 1024 * 1024:
            return False, "Audio file too large (max 25MB)"

        detected_format = self.detect_format(audio_data)

        supported = [
            AudioFormat.MP3,
            AudioFormat.WAV,
            AudioFormat.M4A,
            AudioFormat.WEBM,
            AudioFormat.OGG,
            AudioFormat.FLAC,
        ]
        if detected_format not in supported:
            return False, f"Unsupported audio format: {detected_format.value}"

        return True, None

    def get_audio_info(self, audio_data: bytes) -> AudioInfo:
        """Get information about audio data."""
        detected_format = self.detect_format(audio_data)

        return AudioInfo(
            format=detected_format,
            size_bytes=len(audio_data),
        )

    def chunk_for_transcription(
        self,
        audio_data: bytes,
        max_chunk_size: int = 25 * 1024 * 1024,
    ) -> List[bytes]:
        """Chunk large audio files.

        Note: This is a simple chunking strategy. For best results,
        use audio editing tools to split at silence points.
        """
        if len(audio_data) <= max_chunk_size:
            return [audio_data]

        chunks: List[bytes] = []
        offset = 0

        while offset < len(audio_data):
            end = min(offset + max_chunk_size, len(audio_data))
            chunks.append(audio_data[offset:end])
            offset = end

        return chunks

    def transcribe_chunks(
        self,
        audio_data: bytes,
        max_chunk_size: int = 25 * 1024 * 1024,
    ) -> TranscriptionResult:
        """Transcribe potentially large audio, chunking if needed."""
        chunks = self.chunk_for_transcription(audio_data, max_chunk_size)

        if len(chunks) == 1:
            return self.transcribe(chunks[0])

        texts: List[str] = []
        total_duration = 0.0
        all_segments: List[Dict[str, Any]] = []

        for i, chunk in enumerate(chunks):
            result = self.transcribe(chunk)
            texts.append(result.text)

            if result.duration_seconds:
                total_duration += result.duration_seconds

            if result.segments:
                for seg in result.segments:
                    seg["chunk"] = i + 1
                    all_segments.append(seg)

        return TranscriptionResult(
            text=" ".join(texts),
            duration_seconds=total_duration if total_duration > 0 else None,
            segments=all_segments,
        )
