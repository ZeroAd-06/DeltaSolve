"""
Puzzle Piece Detection Module for the mini-game.

Detects puzzle pieces on the right side of the screen by finding the
45-degree corner lines (#404040) that mark each piece's bounding box.
"""

import cv2
import numpy as np
from pathlib import Path
from typing import List, Tuple


def detect_pieces(image_path: str) -> List[Tuple[int, int, int, int]]:
    """
    Detect puzzle piece bounding boxes.
    
    Each piece is marked by 4 diagonal corner lines (#404040) that form
    a square frame around it.
    
    Args:
        image_path: Path to the screenshot image.
    
    Returns:
        List of piece bounding boxes as (x, y, width, height) tuples.
    """
    img = cv2.imread(str(image_path))
    if img is None:
        raise ValueError(f"Could not load image: {image_path}")
    
    h, w = img.shape[:2]
    
    # Piece frame size formula
    base_unit = min(w / 16, h / 9)
    piece_frame_size = base_unit * 0.925
    
    # Detect #404040 colored pixels (corner line markers)
    target = np.array([64, 64, 64])  # BGR for #404040
    tolerance = 5
    diff = np.abs(img.astype(np.int16) - target)
    mask = (
        (diff[:, :, 0] <= tolerance) & 
        (diff[:, :, 1] <= tolerance) & 
        (diff[:, :, 2] <= tolerance)
    ).astype(np.uint8) * 255
    
    # Find contours of line segments
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    # Scale thresholds based on resolution (base is 2560x1600)
    scale = base_unit / 160  # 160 is base_unit at 2560x1600
    min_area = 15 * (scale ** 2)  # Scale with area
    min_dim = max(3, int(5 * scale))  # Scale with length
    
    # Filter for diagonal lines in the right region (where pieces are)
    lines = []
    for cnt in contours:
        area = cv2.contourArea(cnt)
        x, y, cw, ch = cv2.boundingRect(cnt)
        
        # Diagonal lines are roughly square and have some area
        if area > min_area and cw > min_dim and ch > min_dim and 0.5 < cw / ch < 2.0:
            cx = x + cw / 2
            cy = y + ch / 2
            # Only consider lines in the right portion of screen
            if cx > w * 0.6:
                lines.append((cx, cy))
    
    # Group lines into piece frames
    # Each piece has 4 corners forming a square frame
    pieces = []
    used = set()
    
    # Sort by Y then X for consistent ordering
    lines_sorted = sorted(lines, key=lambda p: (p[1], p[0]))
    
    for i, (x1, y1) in enumerate(lines_sorted):
        if i in used:
            continue
        
        # Find other lines that could be corners of the same piece
        candidates = []
        for j, (x2, y2) in enumerate(lines_sorted):
            if j == i or j in used:
                continue
            
            dx = abs(x2 - x1)
            dy = abs(y2 - y1)
            
            # Must be within piece_frame_size distance
            if dx < piece_frame_size * 1.1 and dy < piece_frame_size * 1.1:
                candidates.append((j, x2, y2))
        
        if len(candidates) >= 3:
            # Form a group with this line and 3 candidates
            group_indices = [i] + [c[0] for c in candidates[:3]]
            group_points = [(x1, y1)] + [(c[1], c[2]) for c in candidates[:3]]
            
            xs = [p[0] for p in group_points]
            ys = [p[1] for p in group_points]
            
            frame_w = max(xs) - min(xs)
            frame_h = max(ys) - min(ys)
            
            # Verify frame size matches expected piece size
            if 0.7 * piece_frame_size < frame_w < 1.3 * piece_frame_size:
                if 0.7 * piece_frame_size < frame_h < 1.3 * piece_frame_size:
                    for idx in group_indices:
                        used.add(idx)
                    
                    # Bounding box (x, y, width, height)
                    bbox = (
                        int(min(xs)),
                        int(min(ys)),
                        int(max(xs) - min(xs)),
                        int(max(ys) - min(ys))
                    )
                    pieces.append(bbox)
    
    # Sort pieces by position (top to bottom, left to right)
    pieces.sort(key=lambda p: (p[1], p[0]))
    
    return pieces


def crop_pieces(
    image_path: str,
    output_dir: str = None
) -> List[np.ndarray]:
    """
    Detect and crop puzzle pieces from the screenshot.
    
    Args:
        image_path: Path to the screenshot image.
        output_dir: Optional directory to save cropped piece images.
    
    Returns:
        List of cropped piece images as numpy arrays.
    """
    img = cv2.imread(str(image_path))
    if img is None:
        raise ValueError(f"Could not load image: {image_path}")
    
    pieces = detect_pieces(image_path)
    cropped = []
    
    for i, (x, y, w, h) in enumerate(pieces):
        piece_img = img[y:y+h, x:x+w]
        cropped.append(piece_img)
        
        if output_dir:
            out_path = Path(output_dir) / f"piece_{i}.png"
            cv2.imwrite(str(out_path), piece_img)
    
    return cropped


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        path = sys.argv[1]
        print(f"Detecting pieces in: {path}")
        
        pieces = detect_pieces(path)
        print(f"Found {len(pieces)} pieces:")
        for i, bbox in enumerate(pieces):
            print(f"  Piece {i+1}: {bbox}")
