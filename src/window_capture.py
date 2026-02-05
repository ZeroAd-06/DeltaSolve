"""
Window Capture Module.
"""
import time
import pyautogui
import numpy as np
import cv2

def capture_screen(filename=None):
    """
    Capture the full screen.
    Returns:
        If filename provided, saves to file and returns None.
        If filename is None, returns cv2 image (BGR).
    """
    # Use pyautogui for simplicity and reliability
    screenshot = pyautogui.screenshot()
    
    if filename:
        screenshot.save(filename)
        return None
        
    # Convert to cv2 image
    frame = np.array(screenshot)
    return cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)

def capture_window(window_title, filename=None):
    """
    Capture specific window by title.
    For now, falls back to full screen capture as detecting/cropping 
    window requires win32gui which might be complex to set up perfectly strictly.
    User instructions imply 'endfield.exe'.
    """
    # TODO: Implement strict window cropping if needed
    # For now, full screen is sufficient as the OCR and detection works on full screen screenshots
    return capture_screen(filename)
