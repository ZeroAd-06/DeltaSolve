"""
Piece Shape and Color Detection Module.

Detects the shape (2D array of cells) and color of each puzzle piece.
"""

import cv2
import numpy as np
from pathlib import Path
from typing import List, Tuple, Dict, Any

from piece_detector import detect_pieces


# Color HSV ranges for classification
COLOR_RANGES = {
    'green': (35, 85),   # H range
    'blue': (85, 130),
    'cyan': (75, 95),
}


def detect_piece_color(piece_img: np.ndarray) -> str:
    """
    Detect the color of a piece by analyzing hue of bright pixels.
    
    Args:
        piece_img: BGR image of the piece.
    
    Returns:
        Color name ('green', 'blue', 'cyan', or 'unknown').
    """
    hsv = cv2.cvtColor(piece_img, cv2.COLOR_BGR2HSV)
    
    # Get bright, saturated pixels (the colored blocks)
    mask = (hsv[:, :, 1] > 100) & (hsv[:, :, 2] > 100)
    
    if np.sum(mask) == 0:
        return 'unknown'
    
    hues = hsv[:, :, 0][mask]
    mean_hue = np.mean(hues)
    
    # Check colors in order: cyan first (narrow range), then green, then blue
    # Cyan: H ~84-85 (OpenCV 0-180 scale)
    # Green: H ~35-75
    # Blue: H ~100-130
    if 80 < mean_hue < 95:
        return 'cyan'
    elif 35 < mean_hue < 80:
        return 'green'
    elif 95 < mean_hue < 130:
        return 'blue'
    
    return 'unknown'


def _find_cell_size(edge_lengths: List[int]) -> int:
    """Find the smallest cell unit from edge lengths."""
    # Filter out small noise edges. 
    # Sidebar pieces are small (approx 27px cell size), but edges < 15 are likely noise.
    edges = [e for e in edge_lengths if e > 15]
    if not edges:
        return 1
    
    # Use simplest approach: the smallest valid edge is usually the cell size.
    # (e.g. for a 1x4 piece, edges are 1x and 4x. min is 1x).
    return int(round(min(edges)))


def detect_piece_shape(piece_img: np.ndarray) -> List[List[int]]:
    """
    Detect the shape of a piece as a 2D array.
    
    Analyzes the contour of colored pixels to determine cell positions.
    
    Args:
        piece_img: BGR image of the piece.
    
    Returns:
        2D list where 1 indicates a filled cell, 0 indicates empty.
        Example: [[1, 1], [1, 0]] for an L-shape.
    """
    hsv = cv2.cvtColor(piece_img, cv2.COLOR_BGR2HSV)
    mask = ((hsv[:, :, 1] > 100) & (hsv[:, :, 2] > 100)).astype(np.uint8) * 255
    
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return [[1]], (0, 0), 1  # Return default shape with offset and cell_size
    
    cnt = max(contours, key=cv2.contourArea)
    bx, by, bw, bh = cv2.boundingRect(cnt)
    
    # Approximate to polygon
    epsilon = 0.015 * cv2.arcLength(cnt, True)
    approx = cv2.approxPolyDP(cnt, epsilon, True)
    
    # Special case: 4 vertices AND roughly square aspect ratio = 2x2
    if len(approx) == 4 and 0.7 < bw / bh < 1.3:
        # Estimate cell size for 2x2
        cell_size = int(bw / 2)
        return [[1, 1], [1, 1]], (bx, by), cell_size
    
    # Calculate edge lengths from polygon vertices
    points = [tuple(p[0]) for p in approx]
    edge_lengths = []
    
    for j in range(len(points)):
        p1 = points[j]
        p2 = points[(j + 1) % len(points)]
        
        dx = abs(p2[0] - p1[0])
        dy = abs(p2[1] - p1[1])
        
        # Only consider horizontal/vertical edges
        if dx < 5:  # Vertical edge
            edge_lengths.append(int(dy))
        elif dy < 5:  # Horizontal edge
            edge_lengths.append(int(dx))
    
    cell_size = _find_cell_size(edge_lengths)
    
    # Determine grid dimensions
    cols = max(1, int(round(bw / cell_size)))
    rows = max(1, int(round(bh / cell_size)))
    
    # Build shape matrix by checking each cell
    shape = []
    for row in range(rows):
        row_data = []
        for col in range(cols):
            cy1 = by + int(row * cell_size)
            cy2 = by + int((row + 1) * cell_size)
            cx1 = bx + int(col * cell_size)
            cx2 = bx + int((col + 1) * cell_size)
            
            # Clamp to image bounds
            cy2 = min(cy2, mask.shape[0])
            cx2 = min(cx2, mask.shape[1])
            
            cell = mask[cy1:cy2, cx1:cx2]
            fill = np.sum(cell > 0) / cell.size if cell.size > 0 else 0
            # Higher threshold to avoid noise/shadows counting as cells
            row_data.append(1 if fill > 0.5 else 0)
        shape.append(row_data)
    
    return shape, (bx, by), cell_size


def detect_all_pieces(image_path: str) -> List[Dict[str, Any]]:
    """
    Detect all pieces with their colors and shapes.
    
    Args:
        image_path: Path to the screenshot image.
    
    Returns:
        List of dicts with 'color', 'shape', 'bbox', 'shape_offset', and 'cell_size' keys.
    """
    img = cv2.imread(str(image_path))
    if img is None:
        raise ValueError(f"Could not load image: {image_path}")
    
    piece_bboxes = detect_pieces(image_path)
    results = []
    
    for (x, y, w, h) in piece_bboxes:
        piece_img = img[y:y+h, x:x+w]
        
        color = detect_piece_color(piece_img)
        shape, offset, cell_size = detect_piece_shape(piece_img)
        
        results.append({
            'color': color,
            'shape': shape,
            'bbox': (x, y, w, h),
            'shape_offset': offset,
            'cell_size': cell_size
        })
    
    return results


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        path = sys.argv[1]
        print(f"Detecting pieces in: {path}")
        
        pieces = detect_all_pieces(path)
        for i, piece in enumerate(pieces):
            print(f"\nPiece {i+1}:")
            print(f"  Color: {piece['color']}")
            print(f"  Shape: {piece['shape']}")
