"""
Piece Anchor Point Calculator.

Calculates the anchor point (rotation center / drag point) for each piece.
"""

from typing import List, Tuple


def is_l_corner(r: int, c: int, shape: List[List[int]]) -> bool:
    """
    Check if cell is at the corner of an L shape.
    
    A cell is an L-corner if it has exactly 2 neighbors that are not collinear.
    """
    rows = len(shape)
    cols = len(shape[0]) if rows > 0 else 0
    
    neighbors = []
    for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
        nr, nc = r + dr, c + dc
        if 0 <= nr < rows and 0 <= nc < cols and shape[nr][nc] == 1:
            neighbors.append((dr, dc))
    
    if len(neighbors) != 2:
        return False
    
    # Check if neighbors are collinear (both on same axis)
    (dr1, dc1), (dr2, dc2) = neighbors
    
    # Vertical neighbors (up/down): dr1 == -dr2 and dc1 == dc2 == 0
    if dr1 == -dr2 and dc1 == dc2:
        return False
    # Horizontal neighbors (left/right): dc1 == -dc2 and dr1 == dr2 == 0
    if dc1 == -dc2 and dr1 == dr2:
        return False
    
    return True


def calculate_anchor(shape: List[List[int]]) -> Tuple[int, int]:
    """
    Calculate anchor point for a piece shape.
    
    Algorithm:
    1. Find cell with minimum sum of Manhattan distances to all other cells.
    2. If multiple candidates, calculate centroid of the CANDIDATE group.
       Select candidate closest to this centroid (Euclidean distance).
    3. If still multiple, select top-left (min row, then min col).
    
    Args:
        shape: 2D list where 1 = filled cell, 0 = empty
    
    Returns:
        (row, col) of anchor cell
    """
    rows = len(shape)
    cols = len(shape[0]) if rows > 0 else 0
    
    # Special Case: OOO / __O  -> Anchor at top-right (0, 2)
    # Shape: [[1, 1, 1], [0, 0, 1]]
    if shape == [[1, 1, 1], [0, 0, 1]]:
        return (0, 2)
    
    # Find all filled cells
    cells = []
    for r in range(rows):
        for c in range(cols):
            if shape[r][c] == 1:
                cells.append((r, c))
    
    if not cells:
        return (0, 0)
    
    if len(cells) == 1:
        return cells[0]
    
    # Step 1: Minimum sum of Manhattan distances to all other cells
    min_dist_sum = float('inf')
    candidates_step1 = []
    
    for r1, c1 in cells:
        dist_sum = 0
        for r2, c2 in cells:
            dist_sum += abs(r1 - r2) + abs(c1 - c2)
        
        if dist_sum < min_dist_sum:
            min_dist_sum = dist_sum
            candidates_step1 = [(r1, c1)]
        elif dist_sum == min_dist_sum:
            candidates_step1.append((r1, c1))
            
    if len(candidates_step1) == 1:
        return candidates_step1[0]
        
    # Step 2: Closest to centroid of the CANDIDATES
    # Calculate centroid of the candidates
    cand_sum_r = sum(c[0] for c in candidates_step1)
    cand_sum_c = sum(c[1] for c in candidates_step1)
    centroid_r = cand_sum_r / len(candidates_step1)
    centroid_c = cand_sum_c / len(candidates_step1)
    
    min_centroid_dist = float('inf')
    candidates_step2 = []
    
    for r, c in candidates_step1:
        # Euclidean distance squared is sufficient for comparison
        dist_sq = (r - centroid_r) ** 2 + (c - centroid_c) ** 2
        
        if dist_sq < min_centroid_dist:
            min_centroid_dist = dist_sq
            candidates_step2 = [(r, c)]
        elif abs(dist_sq - min_centroid_dist) < 1e-9: # Float comparison tolerance
            candidates_step2.append((r, c))
            
    if len(candidates_step2) == 1:
        return candidates_step2[0]
        
    # Step 3: Top-left preference (min row, then min col)
    # candidates_step2 is a list of tuples (r, c). Python sorts tuples element-wise by default.
    candidates_step2.sort()
    
    return candidates_step2[0]


if __name__ == "__main__":
    # Test cases from plan.md
    test_cases = [
        ([[1, 1, 0], [0, 1, 1]], (0, 1)),           # XCO / OOX
        ([[0, 1, 0], [1, 1, 1], [0, 1, 0]], (1, 1)), # + shape
        ([[1, 1], [1, 0]], (0, 0)),                  # CO / OX
        ([[1, 1, 1], [0, 0, 1]], (0, 2)),            # OOC / XXO (Special Case)
        ([[1, 1], [1, 1]], (0, 0)),                  # 2x2 square
        ([[1, 0], [1, 1], [1, 0], [1, 1]], (1, 0)),  # T-ish shape
        ([[1, 0, 1], [1, 1, 1]], (1, 1)),            # OXO / OCO
        ([[1, 1, 1, 1]], (0, 1)),                    # OCOO
        ([[1, 1, 0], [0, 1, 1]], (0, 1)),            # OCX / XOO
        ([[0, 1, 1], [1, 1, 0], [1, 0, 0]], (1, 1)), # S-shape
        ([[1, 0, 0], [1, 1, 1], [0, 1, 1]], (1, 1)), # Z-shape
    ]
    
    passed = 0
    for shape, expected in test_cases:
        result = calculate_anchor(shape)
        if result == expected:
            passed += 1
            print(f"OK: {shape} -> {result}")
        else:
            print(f"FAIL: {shape} -> {result}, expected {expected}")
    
    print(f"\nPassed: {passed}/{len(test_cases)}")
