"""
Puzzle Solver Module.

Uses backtracking to find valid placements for all puzzle pieces
that satisfy the grid's color requirements.
"""

from typing import List, Tuple, Dict, Optional, Any
from copy import deepcopy

from anchor_calculator import calculate_anchor


def rotate_shape_90(shape: List[List[int]]) -> List[List[int]]:
    """Rotate a shape 90 degrees clockwise."""
    rows = len(shape)
    cols = len(shape[0]) if rows > 0 else 0
    
    # New shape: cols x rows
    rotated = [[0] * rows for _ in range(cols)]
    for r in range(rows):
        for c in range(cols):
            rotated[c][rows - 1 - r] = shape[r][c]
    
    return rotated


def get_rotations_with_anchors(shape: List[List[int]], initial_anchor: Tuple[int, int]) -> List[Tuple[List[List[int]], int, Tuple[int, int]]]:
    """
    Get all unique rotations of a shape with rotation count and transformed anchor.
    
    Args:
        shape: Base shape
        initial_anchor: (r, c) anchor for the base shape
        
    Returns:
        List of tuples: (rotated_shape, rotation_count, rotated_anchor)
    """
    # List to store results: [(shape, count, anchor)]
    results = []
    
    current_shape = shape
    current_anchor = initial_anchor
    
    # Store unique shapes we've seen to avoid duplicates (e.g. for symmetric pieces)
    # However, if the ANCHOR is different but shape is same, is it a different piece?
    # Solver places the *anchor* at grid positions.
    # If shape is identical but anchor is different (e.g. symmetric shape, different handle),
    # it corresponds to a different placement logic relative to the mouse cursor.
    # BUT for the SOLVER, we just need to find A placement.
    # If shape is Symmetric, placing Anchor A at Grid G1 covers pixels P.
    # Placing Anchor B at Grid G2 might cover same pixels P.
    # So effectively, if we deduplicate by SHAPE only, we are fine for finding *a* solution,
    # assuming the solver iterates all grid positions for the anchor.
    #
    # Constraint: "Anchor points are decided at creation".
    # User implies we must use the transformed anchor.
    # Even if we deduplicate shapes, we must associate the correct transformed anchor with that rotation.
    
    # Rotation 0
    results.append((current_shape, 0, current_anchor))
    known_shapes = [current_shape]
    
    for rot in range(1, 4):
        # Calculate new anchor BEFORE overwriting current_shape's dims
        old_rows = len(current_shape)
        
        # Transform anchor: (r, c) -> (c, rows - 1 - r)
        next_anchor_r = current_anchor[1]
        next_anchor_c = old_rows - 1 - current_anchor[0]
        next_anchor = (next_anchor_r, next_anchor_c)
        
        # Rotate shape
        current_shape = rotate_shape_90(current_shape)
        current_anchor = next_anchor

        # Check uniqueness
        if current_shape not in known_shapes:
            known_shapes.append(current_shape)
            results.append((current_shape, rot, current_anchor))
            
    return results


def can_place(
    grid: List[List[Optional[str]]],
    shape: List[List[int]],
    anchor_r: int, anchor_c: int,
    anchor_offset: Tuple[int, int],
    color: str,
    prefilled: List[List[int]]
) -> bool:
    """
    Check if a shape can be placed at the given anchor position.
    
    Args:
        grid: Current grid state (None = empty, str = color)
        shape: Piece shape to place
        anchor_r, anchor_c: Grid position for anchor
        anchor_offset: (row, col) of anchor within shape
        color: Color of the piece
        prefilled: Prefilled block positions (1 = blocked)
    
    Returns:
        True if placement is valid.
    """
    rows = len(grid)
    cols = len(grid[0])
    shape_rows = len(shape)
    shape_cols = len(shape[0])
    
    anchor_off_r, anchor_off_c = anchor_offset
    
    # Calculate top-left of shape on grid
    start_r = anchor_r - anchor_off_r
    start_c = anchor_c - anchor_off_c
    
    for sr in range(shape_rows):
        for sc in range(shape_cols):
            if shape[sr][sc] == 1:
                gr = start_r + sr
                gc = start_c + sc
                
                # Check bounds
                if gr < 0 or gr >= rows or gc < 0 or gc >= cols:
                    return False
                
                # Check not prefilled
                if prefilled[gr][gc] == 1:
                    return False
                
                # Check not already occupied
                if grid[gr][gc] is not None:
                    return False
    
    return True


def place_piece(
    grid: List[List[Optional[str]]],
    shape: List[List[int]],
    anchor_r: int, anchor_c: int,
    anchor_offset: Tuple[int, int],
    color: str
) -> List[List[Optional[str]]]:
    """Place a piece on the grid (returns new grid)."""
    new_grid = deepcopy(grid)
    shape_rows = len(shape)
    shape_cols = len(shape[0])
    
    anchor_off_r, anchor_off_c = anchor_offset
    start_r = anchor_r - anchor_off_r
    start_c = anchor_c - anchor_off_c
    
    for sr in range(shape_rows):
        for sc in range(shape_cols):
            if shape[sr][sc] == 1:
                new_grid[start_r + sr][start_c + sc] = color
    
    return new_grid


def check_requirements(
    grid: List[List[Optional[str]]],
    requirements: Dict[str, Dict[str, List[int]]]
) -> bool:
    """
    Check if current grid satisfies all color requirements.
    
    Args:
        grid: Grid with placed pieces
        requirements: {color: {'row': [...], 'col': [...]}}
    
    Returns:
        True if all requirements are satisfied.
    """
    rows = len(grid)
    cols = len(grid[0])
    
    for color, reqs in requirements.items():
        row_reqs = reqs['row']
        col_reqs = reqs['col']
        
        # Check row requirements
        for r in range(rows):
            count = sum(1 for c in range(cols) if grid[r][c] == color)
            if count != row_reqs[r]:
                return False
        
        # Check column requirements
        for c in range(cols):
            count = sum(1 for r in range(rows) if grid[r][c] == color)
            if count != col_reqs[c]:
                return False
    
    return True


def solve(
    rows: int,
    cols: int,
    prefilled: List[List[int]],
    pieces: List[Dict[str, Any]],  # {'color': str, 'shape': [[...]]}
    requirements: Dict[str, Dict[str, List[int]]]
) -> Optional[List[Dict[str, Any]]]:
    """
    Solve the puzzle using backtracking.
    
    Args:
        rows, cols: Grid dimensions
        prefilled: 2D array of prefilled blocks
        pieces: List of pieces with color and shape
        requirements: Color requirements per row/col
    
    Returns:
        List of placements: [{'piece_idx': int, 'anchor': (r,c), 'rotation': int}]
        or None if no solution.
    """
    # Initialize empty grid
    grid = [[None for _ in range(cols)] for _ in range(rows)]
    
    # Prepare pieces with all rotations
    piece_rotations = []
    for i, piece in enumerate(pieces):
        shape = piece['shape']
        color = piece['color']
        # Calculate anchor ONCE for the base shape
        base_anchor = calculate_anchor(shape)
        
        # Get rotations with transformed anchors
        rotations = get_rotations_with_anchors(shape, base_anchor)
        
        piece_rotations.append({
            'idx': i,
            'color': color,
            'rotations': rotations  # [(shape, rot_count, anchor), ...]
        })
    
    placements = []
    
    def backtrack(piece_idx: int, current_grid: List[List[Optional[str]]]) -> bool:
        if piece_idx == len(piece_rotations):
            # All pieces placed, check requirements
            return check_requirements(current_grid, requirements)
        
        piece = piece_rotations[piece_idx]
        color = piece['color']
        
        # Try each rotation
        for rotated_shape, rot_count, anchor_offset in piece['rotations']:
            # Use the pre-calculated transformed anchor
            # anchor_offset = calculate_anchor(rotated_shape) # REMOVED: incorrect re-calculation
            
            # Try each grid position
            for r in range(rows):
                for c in range(cols):
                    if can_place(current_grid, rotated_shape, r, c, 
                                anchor_offset, color, prefilled):
                        # Place piece
                        new_grid = place_piece(current_grid, rotated_shape,
                                              r, c, anchor_offset, color)
                        
                        placements.append({
                            'piece_idx': piece['idx'],
                            'anchor': (r, c),
                            'rotation': rot_count
                        })
                        
                        if backtrack(piece_idx + 1, new_grid):
                            return True
                        
                        placements.pop()
        
        return False
    
    if backtrack(0, grid):
        return placements
    return None


if __name__ == "__main__":
    # Test with simple case: 3x3 grid, 1 L-shaped piece
    result = solve(
        rows=3,
        cols=3,
        prefilled=[[1, 0, 1], [0, 0, 0], [1, 0, 1]],
        pieces=[{'color': 'green', 'shape': [[1, 1], [0, 1]]}],
        requirements={
            'green': {
                'row': [0, 2, 1],
                'col': [0, 2, 1]
            }
        }
    )
    
    if result:
        print("Solution found:")
        for p in result:
            print(f"  Piece {p['piece_idx']}: anchor={p['anchor']}, rotation={p['rotation']}")
    else:
        print("No solution found")
