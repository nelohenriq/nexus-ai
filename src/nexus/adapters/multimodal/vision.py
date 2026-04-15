"""Vision Adapter - Image processing and normalization."""

import base64
import io
from typing import Optional, Dict, Any, Tuple
from dataclasses import dataclass
from enum import Enum


class ImageFormat(Enum):
    """Supported image formats."""

    JPEG = "jpeg"
    PNG = "png"
    WEBP = "webp"
    GIF = "gif"


@dataclass
class ImageInfo:
    """Information about an image."""

    width: int
    height: int
    format: ImageFormat
    size_bytes: int
    mode: str


@dataclass
class VisionConfig:
    """Configuration for vision processing."""

    max_width: int = 2048
    max_height: int = 2048
    max_size_bytes: int = 20 * 1024 * 1024
    target_format: ImageFormat = ImageFormat.JPEG
    quality: int = 85


class ImageProcessor:
    """Process and normalize images."""

    def __init__(self, config: Optional[VisionConfig] = None):
        self.config = config or VisionConfig()
        self._pil_available = self._check_pil()

    def _check_pil(self) -> bool:
        """Check if PIL is available."""
        try:
            from PIL import Image

            return True
        except ImportError:
            return False

    def load_image(self, data: bytes) -> Tuple[Any, ImageInfo]:
        """Load image from bytes."""
        if not self._pil_available:
            raise ImportError("PIL is required for image processing")

        from PIL import Image

        img = Image.open(io.BytesIO(data))

        format_name = img.format.lower() if img.format else "jpeg"
        try:
            img_format = ImageFormat(format_name)
        except ValueError:
            img_format = ImageFormat.JPEG

        info = ImageInfo(
            width=img.width,
            height=img.height,
            format=img_format,
            size_bytes=len(data),
            mode=img.mode,
        )

        return img, info

    def normalize(
        self,
        data: bytes,
        max_width: Optional[int] = None,
        max_height: Optional[int] = None,
    ) -> Tuple[bytes, ImageInfo]:
        """Normalize image to target size and format."""
        if not self._pil_available:
            return data, ImageInfo(0, 0, ImageFormat.JPEG, len(data), "unknown")

        from PIL import Image

        img, original_info = self.load_image(data)

        target_width = max_width or self.config.max_width
        target_height = max_height or self.config.max_height

        if img.width > target_width or img.height > target_height:
            ratio = min(target_width / img.width, target_height / img.height)
            new_width = int(img.width * ratio)
            new_height = int(img.height * ratio)
            img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)

        if img.mode in ("RGBA", "P"):
            img = img.convert("RGB")

        output = io.BytesIO()
        img.save(output, format=self.config.target_format.value, quality=self.config.quality)

        result_data = output.getvalue()

        info = ImageInfo(
            width=img.width,
            height=img.height,
            format=self.config.target_format,
            size_bytes=len(result_data),
            mode=img.mode,
        )

        return result_data, info

    def to_base64(self, data: bytes) -> str:
        """Convert image bytes to base64 string."""
        return base64.b64encode(data).decode("utf-8")

    def from_base64(self, b64_data: str) -> bytes:
        """Convert base64 string to image bytes."""
        return base64.b64decode(b64_data)

    def get_data_uri(self, data: bytes, format: Optional[ImageFormat] = None) -> str:
        """Get data URI for image."""
        img_format = format or self.config.target_format
        b64 = self.to_base64(data)
        return f"data:image/{img_format.value};base64,{b64}"


class VisionAdapter:
    """Adapter for vision processing with LLM providers."""

    PROVIDER_LIMITS: Dict[str, Dict[str, Any]] = {
        "openai": {
            "max_width": 2048,
            "max_height": 2048,
            "max_size_mb": 20,
            "formats": ["jpeg", "png", "webp", "gif"],
        },
        "anthropic": {
            "max_width": 8000,
            "max_height": 8000,
            "max_size_mb": 5,
            "formats": ["jpeg", "png", "webp", "gif"],
        },
        "google": {
            "max_width": 4096,
            "max_height": 4096,
            "max_size_mb": 4,
            "formats": ["jpeg", "png", "webp"],
        },
    }

    def __init__(self, config: Optional[VisionConfig] = None):
        self.config = config or VisionConfig()
        self._processor = ImageProcessor(self.config)

    def prepare_for_provider(
        self,
        image_data: bytes,
        provider: str,
    ) -> Dict[str, Any]:
        """Prepare image for a specific provider.

        Returns:
            Dict with 'type', 'image_url' or 'source' key depending on provider
        """
        limits = self.PROVIDER_LIMITS.get(provider, {})
        max_width = limits.get("max_width", self.config.max_width)
        max_height = limits.get("max_height", self.config.max_height)

        normalized_data, info = self._processor.normalize(image_data, max_width, max_height)

        b64_data = self._processor.to_base64(normalized_data)

        if provider == "openai":
            return {
                "type": "image_url",
                "image_url": {
                    "url": self._processor.get_data_uri(normalized_data, info.format),
                },
            }
        elif provider == "anthropic":
            return {
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": f"image/{info.format.value}",
                    "data": b64_data,
                },
            }
        elif provider == "google":
            return {
                "mime_type": f"image/{info.format.value}",
                "data": b64_data,
            }
        else:
            return {
                "type": "image",
                "data": b64_data,
                "format": info.format.value,
            }

    def validate_for_provider(self, image_data: bytes, provider: str) -> Tuple[bool, Optional[str]]:
        """Validate image for provider limits.

        Returns:
            Tuple of (valid, error_message)
        """
        if not self._processor._pil_available:
            return True, None

        _, info = self._processor.load_image(image_data)

        limits = self.PROVIDER_LIMITS.get(provider, {})

        max_size_bytes = limits.get("max_size_mb", 20) * 1024 * 1024
        if info.size_bytes > max_size_bytes:
            return False, f"Image size {info.size_bytes} exceeds limit {max_size_bytes}"

        max_width = limits.get("max_width", 2048)
        if info.width > max_width:
            return False, f"Image width {info.width} exceeds limit {max_width}"

        max_height = limits.get("max_height", 2048)
        if info.height > max_height:
            return False, f"Image height {info.height} exceeds limit {max_height}"

        formats = limits.get("formats", ["jpeg", "png"])
        if info.format.value not in formats:
            return False, f"Format {info.format.value} not supported. Supported: {formats}"

        return True, None

    def get_image_info(self, image_data: bytes) -> ImageInfo:
        """Get information about an image."""
        _, info = self._processor.load_image(image_data)
        return info
