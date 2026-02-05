"""
OCR Detection Module using Windows Runtime API.

Uses Windows.Media.Ocr to detect text in images, specifically looking for
"源石电路模块" to identify the mini-game.
"""

import asyncio
from pathlib import Path
from typing import Optional

from PIL import Image
from winsdk.windows.graphics.imaging import (
    BitmapDecoder,
    SoftwareBitmap,
)
from winsdk.windows.media.ocr import OcrEngine
from winsdk.windows.storage import (
    FileAccessMode,
    StorageFile,
)
from winsdk.windows.globalization import Language


async def _load_image_as_software_bitmap(image_path: str) -> SoftwareBitmap:
    """Load an image file as a Windows SoftwareBitmap."""
    path = Path(image_path).resolve()
    storage_file = await StorageFile.get_file_from_path_async(str(path))
    stream = await storage_file.open_async(FileAccessMode.READ)
    decoder = await BitmapDecoder.create_async(stream)
    software_bitmap = await decoder.get_software_bitmap_async()
    return software_bitmap


async def _recognize_text_async(image_path: str, language_tag: str = "zh-Hans-CN") -> list[str]:
    """
    Perform OCR on an image and return recognized text lines.
    
    Args:
        image_path: Path to the image file.
        language_tag: BCP-47 language tag for OCR (default: Simplified Chinese).
    
    Returns:
        List of recognized text strings.
    """
    # Create OCR engine with specified language
    language = Language(language_tag)
    
    if not OcrEngine.is_language_supported(language):
        # Fallback to user profile languages if specified language not supported
        engine = OcrEngine.try_create_from_user_profile_languages()
        if engine is None:
            raise RuntimeError("No OCR language available on this system")
    else:
        engine = OcrEngine.try_create_from_language(language)
    
    # Load image and perform OCR
    software_bitmap = await _load_image_as_software_bitmap(image_path)
    result = await engine.recognize_async(software_bitmap)
    
    # Extract all recognized text lines
    lines = []
    for line in result.lines:
        lines.append(line.text)
    
    return lines


async def _recognize_text_with_bounds_async(image_path: str, language_tag: str = "zh-Hans-CN") -> list[tuple[str, tuple[int, int, int, int]]]:
    """
    Perform OCR and return text with bounding boxes.
    Returns: List of (text, (x, y, w, h))
    """
    language = Language(language_tag)
    if not OcrEngine.is_language_supported(language):
        engine = OcrEngine.try_create_from_user_profile_languages()
        if engine is None:
            raise RuntimeError("No OCR language available")
    else:
        engine = OcrEngine.try_create_from_language(language)
    
    software_bitmap = await _load_image_as_software_bitmap(image_path)
    result = await engine.recognize_async(software_bitmap)
    
    results = []
    for line in result.lines:
        # Windows OCR often adds spaces between Chinese characters, e.g. "重 置"
        # We strip spaces for matching, similar to detect_game_text
        line_text = line.text.replace(" ", "")
        
        if not line.words:
            continue
            
        # Calculate union bounding box of all words in the line
        min_x = float('inf')
        min_y = float('inf')
        max_x = float('-inf')
        max_y = float('-inf')
        
        for word in line.words:
            rect = word.bounding_rect
            # rect has x, y, width, height
            x, y, w, h = rect.x, rect.y, rect.width, rect.height
            
            if x < min_x: min_x = x
            if y < min_y: min_y = y
            if x + w > max_x: max_x = x + w
            if y + h > max_y: max_y = y + h
            
        # If valid bounds found
        if min_x != float('inf'):
            union_w = max_x - min_x
            union_h = max_y - min_y
            bbox = (int(min_x), int(min_y), int(union_w), int(union_h))
            results.append((line_text, bbox))
            
    return results

def recognize_text_with_bounds(image_path: str, language_tag: str = "zh-Hans-CN") -> list[tuple[str, tuple[int, int, int, int]]]:
    """Synchronous wrapper for text with bounds."""
    return asyncio.run(_recognize_text_with_bounds_async(image_path, language_tag))


def recognize_text(image_path: str, language_tag: str = "zh-Hans-CN") -> list[str]:
    """
    Perform OCR on an image and return recognized text lines (synchronous wrapper).
    
    Args:
        image_path: Path to the image file.
        language_tag: BCP-47 language tag for OCR (default: Simplified Chinese).
    
    Returns:
        List of recognized text strings.
    """
    return asyncio.run(_recognize_text_async(image_path, language_tag))


def detect_game_text(image_path: str, target_text: str = "源石电路模块") -> bool:
    """
    Detect if the target text appears in the image.
    
    Args:
        image_path: Path to the image file.
        target_text: Text to search for (default: "源石电路模块").
    
    Returns:
        True if target text is found, False otherwise.
    """
    # Common OCR misrecognitions: actual_char -> recognized_as
    # We replace misrecognized chars with the correct ones before matching
    OCR_SUBSTITUTIONS = {
        "崃": "块",  # 块 is often misrecognized as 崃
    }
    
    try:
        lines = recognize_text(image_path)
        # Join all lines and remove all spaces (Windows OCR adds spaces between CJK chars)
        full_text = "".join(lines).replace(" ", "")
        
        # Apply character substitutions for known OCR errors
        for wrong_char, correct_char in OCR_SUBSTITUTIONS.items():
            full_text = full_text.replace(wrong_char, correct_char)
        
        target_normalized = target_text.replace(" ", "")
        return target_normalized in full_text
    except Exception as e:
        print(f"OCR error for {image_path}: {e}")
        return False


if __name__ == "__main__":
    # Quick test
    import sys
    
    if len(sys.argv) > 1:
        path = sys.argv[1]
        print(f"Testing OCR on: {path}")
        lines = recognize_text(path)
        print(f"Recognized {len(lines)} lines:")
        for line in lines:
            print(f"  {line}")
        
        detected = detect_game_text(path)
        print(f"\nGame detected: {detected}")
