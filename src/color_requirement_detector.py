"""
Color Requirement Detection Module for the mini-game.

Detects the small hollow rectangles above each column and left of each row
that indicate how many cells should have each color.
"""

import cv2
import numpy as np
from pathlib import Path
from typing import Dict, List, Tuple

from grid_detector import GridInfo


# Color HSV ranges (OpenCV uses H: 0-180, S: 0-255, V: 0-255)
# Using higher V threshold (150) to detect only bright outlines of hollow rectangles
COLOR_RANGES = {
    'green': ((35, 100, 150), (85, 255, 255)),
    'blue': ((90, 100, 150), (130, 255, 255)),
    'cyan': ((80, 100, 150), (100, 255, 255)),
}


def detect_color_requirements(
    image_path: str,
    grid_info: GridInfo
) -> Dict[str, Dict[str, List[int]]]:
    """
    Detect color requirements for each row and column.
    
    Args:
        image_path: Path to the screenshot image.
        grid_info: Grid information with bounding box and dimensions.
    
    Returns:
        Dictionary mapping color names to their requirements:
        {
            'green': {'request_per_row': [0, 2, 2, 0], 'request_per_col': [0, 2, 2, 0]},
            'blue': {'request_per_row': [4, 2, 2, 4], 'request_per_col': [4, 2, 2, 4]},
        }
    """
    img = cv2.imread(str(image_path))
    if img is None:
        raise ValueError(f"Could not load image: {image_path}")
    
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    height, width = img.shape[:2]
    bx, by, bw, bh = grid_info.bbox
    
    # Scale indicator region based on cell size (which scales with resolution)
    # cell_size = min(width/16, height/9) * 0.733, indicator region ~80% of cell size
    # User reported 6 indicators extending beyond range. Increased from 0.85 to 2.0.
    cell_size = min(width / 16, height / 9) * 0.733
    indicator_size = int(cell_size * 2.0)
    
    above_region = img[max(0, by - indicator_size):by, bx:bx + bw]
    left_region = img[by:by + bh, max(0, bx - indicator_size):bx]
    
    hsv_above = cv2.cvtColor(above_region, cv2.COLOR_BGR2HSV)
    hsv_left = cv2.cvtColor(left_region, cv2.COLOR_BGR2HSV)
    
    results = {}
    
    for color_name, (lower, upper) in COLOR_RANGES.items():
        # Create masks for this color
        mask_above = cv2.inRange(hsv_above, lower, upper)
        mask_left = cv2.inRange(hsv_left, lower, upper)
        
        # Find contours with hierarchy to detect hollow rectangles
        # Hollow rectangles have child contours (the hole inside)
        contours_above, hierarchy_above = cv2.findContours(
            mask_above, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE
        )
        contours_left, hierarchy_left = cv2.findContours(
            mask_left, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE
        )
        
        # Count indicators per column (from above region) - only hollow rectangles
        col_counts = _count_hollow_per_column(
            contours_above, hierarchy_above, grid_info.cols, bw
        )
        
        # Count indicators per row (from left region) - only hollow rectangles
        row_counts = _count_hollow_per_row(
            contours_left, hierarchy_left, grid_info.rows, bh
        )
        
        # Only include colors that have at least one indicator
        if sum(col_counts) > 0 or sum(row_counts) > 0:
            results[color_name] = {
                'request_per_row': row_counts,  # left region shows requirements per row
                'request_per_col': col_counts,  # above region shows requirements per column
            }
    
    return results


def _count_hollow_per_column(contours, hierarchy, num_cols: int, total_width: int) -> List[int]:
    """Count hollow contours per column based on their center position.
    
    Hollow contours are identified by having child contours (the hole inside).
    """
    counts = [0] * num_cols
    col_width = total_width / num_cols
    
    if hierarchy is None or len(contours) == 0:
        return counts
    
    for i, cnt in enumerate(contours):
        x, y, w, h = cv2.boundingRect(cnt)
        area = cv2.contourArea(cnt)
        
        # Hierarchy format: [Next, Previous, First_Child, Parent]
        has_child = hierarchy[0][i][2] != -1
        has_parent = hierarchy[0][i][3] != -1
        
        # Filter: must have area > 50, be hollow (has child), and be top-level (no parent)
        if area > 50 and has_child and not has_parent:
            center_x = x + w / 2
            col = int(center_x / col_width)
            col = min(col, num_cols - 1)
            counts[col] += 1
    
    return counts


def _count_hollow_per_row(contours, hierarchy, num_rows: int, total_height: int) -> List[int]:
    """Count hollow contours per row based on their center position.
    
    Hollow contours are identified by having child contours (the hole inside).
    """
    counts = [0] * num_rows
    row_height = total_height / num_rows
    
    if hierarchy is None or len(contours) == 0:
        return counts
    
    for i, cnt in enumerate(contours):
        x, y, w, h = cv2.boundingRect(cnt)
        area = cv2.contourArea(cnt)
        
        # Hierarchy format: [Next, Previous, First_Child, Parent]
        has_child = hierarchy[0][i][2] != -1
        has_parent = hierarchy[0][i][3] != -1
        
        # Filter: must have area > 50, be hollow (has child), and be top-level (no parent)
        if area > 50 and has_child and not has_parent:
            center_y = y + h / 2
            row = int(center_y / row_height)
            row = min(row, num_rows - 1)
            counts[row] += 1
    
    return counts


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(Path(__file__).parent))
    
    from grid_detector import detect_grid
    
    if len(sys.argv) > 1:
        path = sys.argv[1]
        print(f"Testing color requirement detection on: {path}")
        
        grid = detect_grid(path)
        if grid:
            reqs = detect_color_requirements(path, grid)
            for color, data in reqs.items():
                print(f"{color}:")
                print(f"  request_per_row: {data['request_per_row']}")
                print(f"  request_per_col: {data['request_per_col']}")
        else:
            print("Grid not detected")
