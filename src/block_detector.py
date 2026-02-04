"""
Block Detection Module for the mini-game.

Detects prefilled blocks within the grid using brightness analysis.
Prefilled cells (lock icon or Ø symbol) have higher brightness than empty cells.
"""

import cv2
import numpy as np
from pathlib import Path
from typing import List, Tuple

from grid_detector import GridInfo


def detect_prefilled_blocks(
    image_path: str,
    grid_info: GridInfo
) -> List[List[int]]:
    """
    Detect prefilled blocks within the grid.
    
    Prefilled blocks include:
    - Cells with lock icon (colored background)
    - Cells with Ø symbol (gray striped background)
    
    Both are detected as 1, empty cells with X pattern are 0.
    
    Args:
        image_path: Path to the screenshot image.
        grid_info: Grid information with bounding box and dimensions.
    
    Returns:
        2D list of integers, 1 for prefilled, 0 for empty.
    """
    img = cv2.imread(str(image_path))
    if img is None:
        raise ValueError(f"Could not load image: {image_path}")
    
    height, width = img.shape[:2]
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    
    # Get grid region
    bx, by, bw, bh = grid_info.bbox
    grid = gray[by:by+bh, bx:bx+bw]
    
    # Calculate actual cell size (slightly smaller than stride due to gaps)
    # Formula: cell_size = min(screen_width/16, screen_height/9) * 0.733
    actual_cell_size = min(width / 16, height / 9) * 0.733
    
    # Grid stride (distance between cell centers)
    stride_x = bw / grid_info.cols
    stride_y = bh / grid_info.rows
    
    # Analyze each cell
    result = []
    brightness_values = []
    
    for row in range(grid_info.rows):
        row_data = []
        for col in range(grid_info.cols):
            # Calculate cell position (centered within grid stride)
            cx = int(col * stride_x + stride_x/2 - actual_cell_size/2)
            cy = int(row * stride_y + stride_y/2 - actual_cell_size/2)
            cw = int(actual_cell_size)
            ch = int(actual_cell_size)
            
            # Ensure bounds
            cx = max(0, min(cx, bw - cw))
            cy = max(0, min(cy, bh - ch))
            
            cell = grid[cy:cy+ch, cx:cx+cw]
            
            if cell.size > 0:
                mean_brightness = np.mean(cell)
                brightness_values.append((row, col, mean_brightness))
                row_data.append(mean_brightness)
            else:
                row_data.append(0)
        
        result.append(row_data)
    
    # Fixed threshold to separate prefilled from empty
    # Empty cells: ~15-40 brightness, Prefilled cells: ~50-80 brightness
    threshold = 45
    
    # Convert brightness to binary
    binary_result = []
    for row_data in result:
        binary_row = [1 if b > threshold else 0 for b in row_data]
        binary_result.append(binary_row)
    
    return binary_result


def detect_prefilled_blocks_template(
    image_path: str,
    grid_info: GridInfo,
    template_paths: List[str]
) -> List[List[int]]:
    """
    Detect prefilled blocks using template matching.
    
    This is an alternative method that uses OpenCV template matching.
    """
    img = cv2.imread(str(image_path))
    if img is None:
        raise ValueError(f"Could not load image: {image_path}")
    
    height, width = img.shape[:2]
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    
    # Load and resize templates
    actual_cell_size = int(min(width / 16, height / 9) * 0.733)
    
    templates = []
    for tpath in template_paths:
        t = cv2.imread(str(tpath), cv2.IMREAD_GRAYSCALE)
        if t is not None:
            t_resized = cv2.resize(t, (actual_cell_size, actual_cell_size))
            templates.append(t_resized)
    
    if not templates:
        # Fallback to brightness method
        return detect_prefilled_blocks(image_path, grid_info)
    
    # Get grid region
    bx, by, bw, bh = grid_info.bbox
    grid = gray[by:by+bh, bx:bx+bw]
    
    stride_x = bw / grid_info.cols
    stride_y = bh / grid_info.rows
    
    result = []
    
    for row in range(grid_info.rows):
        row_data = []
        for col in range(grid_info.cols):
            cx = int(col * stride_x + stride_x/2 - actual_cell_size/2)
            cy = int(row * stride_y + stride_y/2 - actual_cell_size/2)
            
            cx = max(0, min(cx, bw - actual_cell_size))
            cy = max(0, min(cy, bh - actual_cell_size))
            
            cell = grid[cy:cy+actual_cell_size, cx:cx+actual_cell_size]
            
            # Check if cell matches any template
            is_prefilled = 0
            for template in templates:
                if cell.shape == template.shape:
                    match = cv2.matchTemplate(cell, template, cv2.TM_CCOEFF_NORMED)
                    if match.max() > 0.7:
                        is_prefilled = 1
                        break
            
            row_data.append(is_prefilled)
        
        result.append(row_data)
    
    return result


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(Path(__file__).parent))
    
    from grid_detector import detect_grid
    
    if len(sys.argv) > 1:
        path = sys.argv[1]
        print(f"Testing block detection on: {path}")
        
        grid = detect_grid(path)
        if grid:
            blocks = detect_prefilled_blocks(path, grid)
            print(f"Prefilled blocks:")
            for row in blocks:
                print(f"  {row}")
        else:
            print("Grid not detected")
