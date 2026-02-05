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
    
    Rules (in priority order):
    1. Minimum sum of Manhattan distances to all other cells
    2. Most neighbors (connected cells)
    3. L-corner (turn point, not on straight edge)
    4. Top-left preference
    
    Args:
        shape: 2D list where 1 = filled cell, 0 = empty
    
    Returns:
        (row, col) of anchor cell
    """
    rows = len(shape)
    cols = len(shape[0]) if rows > 0 else 0
    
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
    
    # Calculate scores for each cell
    candidates = []
    for r, c in cells:
        # 1. Sum of Manhattan distances (lower is better)
        dist_sum = sum(abs(r - r2) + abs(c - c2) for r2, c2 in cells)
        
        # 2. Count neighbors (higher is better -> use negative)
        neighbors = 0
        for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            nr, nc = r + dr, c + dc
            if 0 <= nr < rows and 0 <= nc < cols and shape[nr][nc] == 1:
                neighbors += 1
        
        # 3. L-corner preference (True is better -> use not)
        l_corner = is_l_corner(r, c, shape)
        
        # Sort key: min dist, max neighbors, prefer L-corner, top-left
        candidates.append((dist_sum, -neighbors, not l_corner, r, c))
    
    # Sort and return best candidate
    candidates.sort()
    
    return (candidates[0][3], candidates[0][4])


if __name__ == "__main__":
    # Test cases from plan.md
    test_cases = [
        ([[0, 1, 1], [1, 1, 0]], (0, 1)),           # XCO / OOX
        ([[0, 1, 0], [1, 1, 1], [0, 1, 0]], (1, 1)), # + shape
        ([[1, 1], [1, 0]], (0, 0)),                  # CO / OX
        ([[1, 1, 1], [0, 0, 1]], (0, 2)),            # OOC / XXO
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
