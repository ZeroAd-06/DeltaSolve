"""
Grid Detection Module for the mini-game.

Detects the main grid area's bounding box and determines the number of rows and columns.
Uses the gray corner marks (#8f8e8f) at each cell corner to locate the grid precisely.
"""

import cv2
import numpy as np
from pathlib import Path
from dataclasses import dataclass
from typing import Optional, Tuple, List


@dataclass
class GridInfo:
    """Information about a detected grid."""
    bbox: Tuple[int, int, int, int]  # (x, y, width, height)
    rows: int
    cols: int
    cell_size: int  # Approximate cell size in pixels


# Target color for corner marks: #8f8e8f = RGB(143, 142, 143) = BGR(143, 142, 143)
CORNER_MARK_COLOR = np.array([143, 142, 143])
CORNER_MARK_TOLERANCE = 15


def detect_grid(image_path: str) -> Optional[GridInfo]:
    """
    Detect the grid area in a screenshot using corner marks.
    
    Corner marks are small gray bars (#8f8e8f) at each cell corner.
    They come in L-shaped pairs (one horizontal + one vertical bar).
    
    Args:
        image_path: Path to the screenshot image.
    
    Returns:
        GridInfo with bounding box and dimensions, or None if not found.
    """
    img = cv2.imread(str(image_path))
    if img is None:
        raise ValueError(f"Could not load image: {image_path}")
    
    height, width = img.shape[:2]
    
    # Create mask for corner mark color
    lower = CORNER_MARK_COLOR - CORNER_MARK_TOLERANCE
    upper = CORNER_MARK_COLOR + CORNER_MARK_TOLERANCE
    mask = cv2.inRange(img, lower, upper)
    
    # Apply ROI to focus on the game area - expanded region for larger grids
    # The grid can appear in various positions, so use a wider search area
    roi_x1 = int(width * 0.2)   # Expanded from 0.3
    roi_x2 = int(width * 0.75)  # Expanded from 0.65
    roi_y1 = int(height * 0.1)  # Expanded from 0.2
    roi_y2 = int(height * 0.9)  # Expanded from 0.82
    
    roi_mask = np.zeros_like(mask)
    roi_mask[roi_y1:roi_y2, roi_x1:roi_x2] = 255
    mask = cv2.bitwise_and(mask, roi_mask)
    
    # Find connected components
    num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(mask, connectivity=8)
    
    # Filter for thin bar-shaped components (corner marks)
    corner_marks = []
    for i in range(1, num_labels):
        area = stats[i, cv2.CC_STAT_AREA]
        w = stats[i, cv2.CC_STAT_WIDTH]
        h = stats[i, cv2.CC_STAT_HEIGHT]
        x = stats[i, cv2.CC_STAT_LEFT]
        y = stats[i, cv2.CC_STAT_TOP]
        cx, cy = centroids[i]
        
        # Corner marks are thin bars: wide+short OR tall+narrow
        # Stricter size constraints
        is_h_bar = 8 <= w <= 15 and 1 <= h <= 4 and 15 < area < 80
        is_v_bar = 1 <= w <= 4 and 8 <= h <= 15 and 15 < area < 80
        
        if is_h_bar or is_v_bar:
            corner_marks.append((x, y, w, h, cx, cy, area))
    
    if len(corner_marks) < 8:  # At least 4 corners, 2 marks each
        return None
    
    # Find L-shaped pairs by looking for nearby marks
    # Each corner has one horizontal and one vertical bar close together
    corner_positions = []
    used = set()
    
    for i, m1 in enumerate(corner_marks):
        if i in used:
            continue
        for j, m2 in enumerate(corner_marks):
            if j <= i or j in used:
                continue
            # Check if they're close to each other (within ~20 pixels)
            dist = np.sqrt((m1[4] - m2[4])**2 + (m1[5] - m2[5])**2)
            if dist < 25:
                # Found an L-shaped pair - use their midpoint as corner position
                corner_x = (m1[4] + m2[4]) / 2
                corner_y = (m1[5] + m2[5]) / 2
                corner_positions.append((corner_x, corner_y))
                used.add(i)
                used.add(j)
                break
    
    if len(corner_positions) < 4:
        return None
    
    # Calculate grid bounds from corner positions
    all_cx = [c[0] for c in corner_positions]
    all_cy = [c[1] for c in corner_positions]
    
    x_min, x_max = min(all_cx), max(all_cx)
    y_min, y_max = min(all_cy), max(all_cy)
    
    grid_width = x_max - x_min
    grid_height = y_max - y_min
    
    # Compute bounding box
    bbox = (int(x_min), int(y_min), int(grid_width), int(grid_height))
    
    # Calculate cell size from screen dimensions
    # The game UI is designed for 16:9 aspect ratio with fixed grid cell scaling
    # cell_size = min(screen_width/16, screen_height/9) * 0.733
    cell_size = min(width / 16, height / 9) * 0.733
    
    # Calculate rows and columns from bounding box and cell size
    rows = round(grid_height / cell_size)
    cols = round(grid_width / cell_size)
    
    # Ensure minimum grid size
    rows = max(2, rows)
    cols = max(2, cols)
    
    return GridInfo(bbox=bbox, rows=rows, cols=cols, cell_size=int(cell_size))


def _cluster_positions(positions: List[float], threshold: float) -> List[float]:
    """Cluster nearby positions and return representative values."""
    if not positions:
        return []
    
    sorted_pos = sorted(positions)
    clusters = []
    current_cluster = [sorted_pos[0]]
    
    for pos in sorted_pos[1:]:
        if pos - current_cluster[-1] < threshold:
            current_cluster.append(pos)
        else:
            clusters.append(np.mean(current_cluster))
            current_cluster = [pos]
    
    clusters.append(np.mean(current_cluster))
    return clusters


def save_grid_crop(image_path: str, output_path: str, grid_info: GridInfo) -> None:
    """Crop and save the grid region from an image."""
    img = cv2.imread(str(image_path))
    if img is None:
        raise ValueError(f"Could not load image: {image_path}")
    
    x, y, w, h = grid_info.bbox
    cropped = img[y:y+h, x:x+w]
    cv2.imwrite(str(output_path), cropped)


def draw_grid_debug(image_path: str, output_path: str, grid_info: GridInfo) -> None:
    """Draw debug visualization on image."""
    img = cv2.imread(str(image_path))
    if img is None:
        raise ValueError(f"Could not load image: {image_path}")
    
    x, y, w, h = grid_info.bbox
    
    # Draw bounding box
    cv2.rectangle(img, (x, y), (x + w, y + h), (0, 0, 255), 2)
    
    # Draw grid lines
    cell_w = w / grid_info.cols
    cell_h = h / grid_info.rows
    
    for i in range(1, grid_info.cols):
        cx = int(x + i * cell_w)
        cv2.line(img, (cx, y), (cx, y + h), (0, 255, 0), 1)
    
    for i in range(1, grid_info.rows):
        cy = int(y + i * cell_h)
        cv2.line(img, (x, cy), (x + w, cy), (0, 255, 0), 1)
    
    # Add text
    cv2.putText(img, f"{grid_info.rows}x{grid_info.cols}", (x, y - 10),
                cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
    
    cv2.imwrite(str(output_path), img)


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        path = sys.argv[1]
        print(f"Testing grid detection on: {path}")
        
        result = detect_grid(path)
        
        if result:
            print(f"Grid detected:")
            print(f"  Bounding box: {result.bbox}")
            print(f"  Rows: {result.rows}")
            print(f"  Columns: {result.cols}")
            print(f"  Cell size: {result.cell_size}px")
        else:
            print("Grid not detected")
