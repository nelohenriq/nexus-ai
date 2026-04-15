"""Unit tests for multimodal adapters."""

import pytest
import base64
from unittest.mock import MagicMock, patch

from nexus.adapters.multimodal.vision import (
    VisionAdapter,
    ImageProcessor,
    VisionConfig,
    ImageFormat,
    ImageInfo,
)
from nexus.adapters.multimodal.pdf import (
    PDFProcessor,
    PDFPage,
    PDFMetadata,
)
from nexus.adapters.multimodal.audio import (
    AudioTranscriber,
    TranscriptionConfig,
    AudioFormat,
)


class TestImageProcessor:
    """Tests for ImageProcessor."""

    def test_to_base64(self):
        """Test base64 encoding."""
        processor = ImageProcessor()
        data = b"test image data"
        b64 = processor.to_base64(data)

        assert isinstance(b64, str)
        assert base64.b64decode(b64) == data

    def test_from_base64(self):
        """Test base64 decoding."""
        processor = ImageProcessor()
        data = b"test image data"
        b64 = base64.b64encode(data).decode()
        result = processor.from_base64(b64)

        assert result == data

    def test_get_data_uri(self):
        """Test data URI generation."""
        processor = ImageProcessor()
        data = b"test"
        uri = processor.get_data_uri(data, ImageFormat.JPEG)

        assert uri.startswith("data:image/jpeg;base64,")

    def test_load_image_pil_unavailable(self):
        """Test handling when PIL is not available."""
        processor = ImageProcessor()
        processor._pil_available = False

        with pytest.raises(ImportError):
            processor.load_image(b"fake image data")


class TestVisionAdapter:
    """Tests for VisionAdapter."""

    def test_provider_limits_exist(self):
        """Test that provider limits are defined."""
        assert "openai" in VisionAdapter.PROVIDER_LIMITS
        assert "anthropic" in VisionAdapter.PROVIDER_LIMITS
        assert "google" in VisionAdapter.PROVIDER_LIMITS

    def test_prepare_for_provider_openai(self):
        """Test preparing image for OpenAI."""
        adapter = VisionAdapter()

        with patch.object(adapter._processor, "_pil_available", False):
            result = adapter.prepare_for_provider(b"fake image", "openai")

            assert "type" in result
            assert result["type"] == "image_url"

    def test_prepare_for_provider_anthropic(self):
        """Test preparing image for Anthropic."""
        adapter = VisionAdapter()

        with patch.object(adapter._processor, "_pil_available", False):
            result = adapter.prepare_for_provider(b"fake image", "anthropic")

            assert "type" in result
            assert result["type"] == "image"

    def test_validate_for_provider_pil_unavailable(self):
        """Test validation when PIL is unavailable."""
        adapter = VisionAdapter()
        adapter._processor._pil_available = False

        valid, error = adapter.validate_for_provider(b"data", "openai")
        assert valid is True
        assert error is None


class TestPDFProcessor:
    """Tests for PDFProcessor."""

    def test_is_pdf(self):
        """Test PDF detection."""
        processor = PDFProcessor()

        pdf_header = b"%PDF-1.4\n"
        assert processor.is_pdf(pdf_header) is True

        not_pdf = b"Not a PDF"
        assert processor.is_pdf(not_pdf) is False

    def test_extract_text_no_library(self):
        """Test extraction when no PDF library available."""
        processor = PDFProcessor()
        processor._pypdf_available = False
        processor._pdfplumber_available = False

        result = processor.extract_text(b"%PDF-1.4 test")

        assert result.full_text == ""
        assert len(result.pages) == 0

    def test_get_page_count_no_library(self):
        """Test page count when no library available."""
        processor = PDFProcessor()
        processor._pypdf_available = False
        processor._pdfplumber_available = False

        count = processor.get_page_count(b"%PDF-1.4 test")
        assert count == 0

    def test_chunk_text_empty(self):
        """Test chunking empty text."""
        processor = PDFProcessor()

        with patch.object(processor, "extract_text") as mock_extract:
            from nexus.adapters.multimodal.pdf import PDFExtractionResult

            mock_extract.return_value = PDFExtractionResult(
                pages=[],
                metadata=PDFMetadata(),
                full_text="",
                total_chars=0,
            )

            chunks = processor.chunk_text(b"data")
            assert chunks == []


class TestAudioTranscriber:
    """Tests for AudioTranscriber."""

    def test_detect_format_mp3(self):
        """Test MP3 detection."""
        transcriber = AudioTranscriber()

        mp3_data = b"ID3some tag data"
        assert transcriber.detect_format(mp3_data) == AudioFormat.MP3

        mp3_data2 = b"\xff\xfb audio frame"
        assert transcriber.detect_format(mp3_data2) == AudioFormat.MP3

    def test_detect_format_wav(self):
        """Test WAV detection."""
        transcriber = AudioTranscriber()

        wav_data = b"RIFF....WAVE"
        assert transcriber.detect_format(wav_data) == AudioFormat.WAV

    def test_detect_format_flac(self):
        """Test FLAC detection."""
        transcriber = AudioTranscriber()

        flac_data = b"fLaC audio data"
        assert transcriber.detect_format(flac_data) == AudioFormat.FLAC

    def test_detect_format_ogg(self):
        """Test OGG detection."""
        transcriber = AudioTranscriber()

        ogg_data = b"OggS...."
        assert transcriber.detect_format(ogg_data) == AudioFormat.OGG

    def test_detect_format_webm(self):
        """Test WebM detection."""
        transcriber = AudioTranscriber()

        webm_data = b"\x1a\x45\xdf\xa3webm"
        assert transcriber.detect_format(webm_data) == AudioFormat.WEBM

    def test_detect_format_unknown(self):
        """Test unknown format defaults to MP3."""
        transcriber = AudioTranscriber()

        unknown_data = b"unknown format"
        assert transcriber.detect_format(unknown_data) == AudioFormat.MP3

    def test_validate_audio_empty(self):
        """Test validation of empty audio."""
        transcriber = AudioTranscriber()

        valid, error = transcriber.validate_audio(b"")
        assert valid is False
        assert "empty" in error.lower()

    def test_validate_audio_too_large(self):
        """Test validation of oversized audio."""
        transcriber = AudioTranscriber()

        large_data = b"\xff\xfb" + b"x" * (26 * 1024 * 1024)
        valid, error = transcriber.validate_audio(large_data)
        assert valid is False
        assert "large" in error.lower()

    def test_get_audio_info(self):
        """Test getting audio info."""
        transcriber = AudioTranscriber()

        info = transcriber.get_audio_info(b"ID3test")
        assert info.format == AudioFormat.MP3
        assert info.size_bytes == 7

    def test_chunk_for_transcription(self):
        """Test audio chunking."""
        transcriber = AudioTranscriber()

        small_data = b"ID3" + b"x" * 100
        chunks = transcriber.chunk_for_transcription(small_data, max_chunk_size=50)
        assert len(chunks) > 1

    def test_config_defaults(self):
        """Test default configuration."""
        config = TranscriptionConfig()
        assert config.model == "whisper-1"
        assert config.response_format == "verbose_json"


class TestMultimodalIntegration:
    """Integration tests for multimodal adapters."""

    def test_vision_adapter_config(self):
        """Test vision adapter configuration."""
        config = VisionConfig(max_width=1024, max_height=1024, quality=90)
        adapter = VisionAdapter(config)

        assert adapter.config.max_width == 1024
        assert adapter.config.max_height == 1024
        assert adapter.config.quality == 90

    def test_audio_transcriber_config(self):
        """Test audio transcriber configuration."""
        config = TranscriptionConfig(model="whisper-1", language="en")
        transcriber = AudioTranscriber(config)

        assert transcriber.config.model == "whisper-1"
        assert transcriber.config.language == "en"

    def test_processor_base64_roundtrip(self):
        """Test base64 roundtrip."""
        processor = ImageProcessor()
        original = b"binary image data here"

        b64 = processor.to_base64(original)
        recovered = processor.from_base64(b64)

        assert recovered == original
