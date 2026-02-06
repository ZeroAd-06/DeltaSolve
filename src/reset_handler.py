"""
Reset Handler Module.

Handles the logic to reset the game state using coordinate-based clicks.
"""

import time
import pyautogui
from automation import click_at

class ResetHandler:
    def __init__(self):
        pass

    def perform_reset(self) -> bool:
        """
        Execute the reset sequence using absolute coordinates based on screen resolution.
        Formula: pixel = min(screen_width / 16, screen_height / 9)
        Reset Button: Bottom-Left anchor, offset (2 * pixel, 0.7 * pixel) from bottom-left
        Confirm Button: Center anchor, offset (1.5 * pixel, 1.3 * pixel) from center
        """
        try:
            # Get screen resolution
            screen_width, screen_height = pyautogui.size()
            
            # Calculate pixel unit
            pixel = min(screen_width / 16, screen_height / 9)
            
            # Reset Button Calculation
            # Left: 2 * num, Bottom: 0.7 * num
            # x = 0 + 2 * pixel
            # y = height - 0.7 * pixel
            reset_x = int(2 * pixel)
            reset_y = int(screen_height - 0.7 * pixel)
            
            print(f"ResetHandler: Clicking 'Reset' at ({reset_x}, {reset_y})")
            click_at(reset_x, reset_y)
            
            # Wait for dialog animation
            time.sleep(1.0)
            
            # Confirm Button Calculation
            # Center anchor, offset right 1.5 * num, offset down 1.3 * num
            # x = width/2 + 1.5 * pixel
            # y = height/2 + 1.3 * pixel
            confirm_x = int(screen_width / 2 + 1.5 * pixel)
            confirm_y = int(screen_height / 2 + 1.3 * pixel)
            
            print(f"ResetHandler: Clicking 'Confirm' at ({confirm_x}, {confirm_y})")
            click_at(confirm_x, confirm_y)
            
            # Wait for reset animation
            time.sleep(1.5)
            
            return True
            
        except Exception as e:
            print(f"ResetHandler Error: {e}")
            return False

if __name__ == "__main__":
    # Test
    print("Testing ResetHandler...")
    handler = ResetHandler()
    success = handler.perform_reset()
    print(f"Reset success: {success}")
