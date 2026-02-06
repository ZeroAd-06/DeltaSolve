"""
Automation Module.

Handles mouse and keyboard inputs using pynput.
Includes logic for mouse movement, clicking, dragging, and key presses (rotation).
"""

import time
import math
from pynput.mouse import Button, Controller as MouseController
from pynput.keyboard import Key, Controller as KeyboardController

mouse = MouseController()
keyboard = KeyboardController()

# Configuration
MOVE_DURATION = 0.15  # seconds for mouse movement
ACTION_DELAY = 0.05   # seconds between actions
CLICK_DELAY = 0.05    # seconds holding click

def ease_out_quad(t):
    """Quadratic easing out: t * (2 - t)"""
    return t * (2 - t)

def move_mouse_smooth(x, y, duration=MOVE_DURATION):
    """
    Move mouse to (x, y) smoothly over duration.
    Uses pynput to set position in small steps.
    """
    start_x, start_y = mouse.position
    dx = x - start_x
    dy = y - start_y
    
    start_time = time.time()
    while True:
        elapsed = time.time() - start_time
        if elapsed >= duration:
            break
            
        progress = elapsed / duration
        eased_progress = ease_out_quad(progress)
        
        current_x = start_x + dx * eased_progress
        current_y = start_y + dy * eased_progress
        
        mouse.position = (int(current_x), int(current_y))
        time.sleep(0.01)  # 100Hz update
        
    mouse.position = (int(x), int(y))

def click_at(x, y):
    """Click at specific position."""
    move_mouse_smooth(x, y, duration=0.2)
    time.sleep(ACTION_DELAY)
    mouse.press(Button.left)
    time.sleep(CLICK_DELAY)
    mouse.release(Button.left)
    time.sleep(ACTION_DELAY)

def drag_and_rotate(
    start_x, start_y, 
    end_x, end_y, 
    rotations=0,
    prevent_drop=False
):
    """
    Drag piece from start to end, and rotate while holding.
    
    Args:
        start_x, start_y: Piece center position (pickup point)
        end_x, end_y: Target anchor position (drop point)
        rotations: Number of 90-degree rotations (pressing 'r')
        prevent_drop: If True, moves back to start before releasing (DEBUG)
    """
    # 1. Move to pickup
    move_mouse_smooth(start_x, start_y)
    time.sleep(ACTION_DELAY)
    
    # 2. Press down
    mouse.press(Button.left)
    time.sleep(ACTION_DELAY)
    
    # 3. Drag to target
    move_mouse_smooth(end_x, end_y)
    time.sleep(ACTION_DELAY)
    
    # 4. Rotate (while holding left click)
    for _ in range(rotations):
        keyboard.press('r')
        time.sleep(0.05)
        keyboard.release('r')
        time.sleep(0.2)
        
    if prevent_drop:
        print("[DEBUG] Prevent Drop Active: Holding for 2s then returning...")
        time.sleep(2.0)
        move_mouse_smooth(start_x, start_y, duration=0.5)
        time.sleep(ACTION_DELAY)
    
    # 5. Release
    mouse.release(Button.left)
    time.sleep(ACTION_DELAY)

if __name__ == "__main__":
    # Test (warning: moves mouse!)
    # print("Testing mouse movement found in 3 seconds...")
    # time.sleep(3)
    # move_mouse_smooth(500, 500)
    # click_at(600, 600)
    pass
