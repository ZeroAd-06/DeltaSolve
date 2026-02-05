"""
Reset Handler Module.

Handles the logic to reset the game state by detecting and clicking 
'Reset' and 'Confirm' buttons using OCR.
"""

import time
import os
from window_capture import capture_screen
from ocr_detector import recognize_text_with_bounds
from automation import click_at

class ResetHandler:
    def __init__(self):
        self.tmp_reset_img = "temp_reset_find.png"
        self.tmp_confirm_img = "temp_reset_confirm.png"

    def _find_center(self, bbox):
        x, y, w, h = bbox
        return int(x + w / 2), int(y + h / 2)

    def _find_text_button(self, texts_with_bounds, target_text):
        """
        Find a button identifying text. 
        Prioritizes EXACT matches over substring matches.
        Returns (x, y) center of the bottom-most occurrence.
        """
        exact_matches = []
        substring_matches = []
        
        print(f"DEBUG: Looking for '{target_text}'...")
        for text, bbox in texts_with_bounds:
            # print(f"  Scanned: '{text}' at {bbox}")
            if text == target_text:
                exact_matches.append(self._find_center(bbox))
            elif target_text in text:
                substring_matches.append(self._find_center(bbox))
        
        if exact_matches:
            print(f"  Found {len(exact_matches)} exact matches. Picking bottom-most.")
            return max(exact_matches, key=lambda p: p[1])
            
        if substring_matches:
            print(f"  Found {len(substring_matches)} substring matches. Picking bottom-most.")
            return max(substring_matches, key=lambda p: p[1])
            
        return None

    def perform_reset(self) -> bool:
        """
        Execute the reset sequence:
        1. Find and click '重置'
        2. Wait
        3. Find and click '确定' (or check if '重置' disappeared?)
           Actually users said: click "重置" -> wait -> click "确定".
        
        Returns:
            True if successful (clicked both), False otherwise.
        """
        try:
            # Step 1: Find '重置' with retry
            clicked_reset = False
            for attempt in range(3):
                capture_screen(self.tmp_reset_img)
                reset_results = recognize_text_with_bounds(self.tmp_reset_img)
                
                reset_pos = self._find_text_button(reset_results, "重置")
                if reset_pos:
                    print(f"ResetHandler: Clicking '重置' at {reset_pos}")
                    click_at(reset_pos[0], reset_pos[1])
                    clicked_reset = True
                    break
                else:
                    print(f"ResetHandler: '重置' not found (Attempt {attempt+1}/3). Waiting...")
                    time.sleep(0.3)
            
            if not clicked_reset:
                print("ResetHandler: Failed to find '重置' button after retries.")
                return False
            
            # Wait for dialog animation
            time.sleep(0.5)
            
            # Step 2: Find '确认' with retry
            # Sometimes animation is slow, retry a few times
            clicked_confirm = False
            for attempt in range(3):
                capture_screen(self.tmp_confirm_img)
                confirm_results = recognize_text_with_bounds(self.tmp_confirm_img)
                
                # Filter matches by length to avoid the dialog "是否确认..."
                valid_confirms = []
                for text, bbox in confirm_results:
                    if "确认" in text and len(text) < 7: # "确认", "确认 ", " 确认" etc.
                        valid_confirms.append((text, bbox))
                
                confirm_pos = self._find_text_button(valid_confirms, "确认")
                
                if confirm_pos:
                     print(f"ResetHandler: Clicking '确认' at {confirm_pos}")
                     click_at(confirm_pos[0], confirm_pos[1])
                     clicked_confirm = True
                     break
                else:
                     print(f"ResetHandler: Direct '确认' not found (Attempt {attempt+1}/3). Checking '取消' fallback.")
                     # Fallback: Find '取消' and offset
                     cancel_pos = self._find_text_button(confirm_results, "取消")
                     if cancel_pos:
                         print(f"ResetHandler: Found '取消' at {cancel_pos}. Clicking offset for Confirm.")
                         offset_x = 240
                         click_at(cancel_pos[0] + offset_x, cancel_pos[1])
                         clicked_confirm = True
                         break
                     else:
                         print(f"ResetHandler: Neither '确认' nor '取消' found (Attempt {attempt+1}/3). Waiting...")
                         time.sleep(0.3)
            
            if not clicked_confirm:
                print("ResetHandler: Failed to find confirmation button after retries.")
                return False
            
            # Wait for reset animation
            time.sleep(1.0) 
            
            return True
            
        except Exception as e:
            print(f"ResetHandler Error: {e}")
            return False
        finally:
            # Cleanup temp images
            if os.path.exists(self.tmp_reset_img):
                os.remove(self.tmp_reset_img)
            if os.path.exists(self.tmp_confirm_img):
                os.remove(self.tmp_confirm_img)

if __name__ == "__main__":
    # Test
    print("Testing ResetHandler...")
    handler = ResetHandler()
    success = handler.perform_reset()
    print(f"Reset success: {success}")
