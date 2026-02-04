"""
Test OCR detection module.

Verifies that the OCR detector correctly identifies "源石电路模块" text
in all valid screenshots and correctly rejects bad_img.png.
"""

import pytest
from pathlib import Path

# Add src to path
import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from ocr_detector import detect_game_text, recognize_text

# Path to screenshots directory
SCREENSHOTS_DIR = Path(__file__).parent.parent / "plan" / "img" / "screenshots"


def get_all_screenshots():
    """Get all PNG files from screenshots directory."""
    return list(SCREENSHOTS_DIR.glob("*.png"))


def get_valid_screenshots():
    """Get all valid screenshots (excluding bad_img.png)."""
    return [p for p in get_all_screenshots() if p.name != "bad_img.png"]


class TestOcrDetection:
    """Test suite for OCR detection."""
    
    @pytest.mark.parametrize("screenshot_path", get_valid_screenshots(), ids=lambda p: p.stem)
    def test_detect_game_text_valid(self, screenshot_path):
        """Test that valid screenshots are correctly detected."""
        result = detect_game_text(str(screenshot_path))
        assert result is True, f"Failed to detect '源石电路模块' in {screenshot_path.name}"
    
    def test_detect_game_text_bad_image(self):
        """Test that bad_img.png is correctly rejected."""
        bad_img_path = SCREENSHOTS_DIR / "bad_img.png"
        if bad_img_path.exists():
            result = detect_game_text(str(bad_img_path))
            assert result is False, "bad_img.png should not contain '源石电路模块'"
    
    def test_recognize_text_returns_list(self):
        """Test that recognize_text returns a list of strings."""
        valid_screenshots = get_valid_screenshots()
        if valid_screenshots:
            result = recognize_text(str(valid_screenshots[0]))
            assert isinstance(result, list)
            for line in result:
                assert isinstance(line, str)


class TestOcrDiagnostics:
    """Diagnostic tests to show OCR output for debugging."""
    
    def test_show_ocr_output(self, capsys):
        """Print OCR output for each screenshot (for manual inspection)."""
        for screenshot_path in get_all_screenshots():
            print(f"\n{'='*60}")
            print(f"File: {screenshot_path.name}")
            print("="*60)
            
            try:
                lines = recognize_text(str(screenshot_path))
                full_text = "".join(lines)
                print(f"Lines recognized: {len(lines)}")
                for i, line in enumerate(lines[:10]):  # Show first 10 lines
                    print(f"  [{i}] {line}")
                if len(lines) > 10:
                    print(f"  ... and {len(lines) - 10} more lines")
                
                contains_target = "源石电路模块" in full_text
                print(f"\nContains '源石电路模块': {contains_target}")
            except Exception as e:
                print(f"Error: {e}")


if __name__ == "__main__":
    # Run quick test
    print("Running OCR detection tests...")
    
    valid_count = 0
    valid_screenshots = get_valid_screenshots()
    
    for path in valid_screenshots:
        result = detect_game_text(str(path))
        status = "✓" if result else "✗"
        print(f"{status} {path.name}: {'Detected' if result else 'NOT detected'}")
        if result:
            valid_count += 1
    
    print(f"\nValid screenshots: {valid_count}/{len(valid_screenshots)}")
    
    # Test bad image
    bad_img = SCREENSHOTS_DIR / "bad_img.png"
    if bad_img.exists():
        result = detect_game_text(str(bad_img))
        status = "✓" if not result else "✗"
        print(f"\n{status} bad_img.png: {'Correctly rejected' if not result else 'INCORRECTLY detected'}")
