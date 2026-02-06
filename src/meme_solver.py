"""
Meme Solver Worker Module.
"""
import time
import random
import yaml
import os
from copy import deepcopy
from typing import List, Dict, Any, Optional

from PySide6.QtCore import QObject, Signal, QUrl
# We will use QSoundEffect or similar for audio in the main thread ideally, 
# but for now let's emit signals for audio to keep the worker clean.

from solver import solve, can_place, place_piece
from automation import drag_and_rotate
from anchor_calculator import calculate_anchor
from reset_handler import ResetHandler
from window_capture import capture_screen
from piece_detector import detect_pieces
from piece_shape_detector import detect_all_pieces
from grid_detector import detect_grid
from block_detector import detect_prefilled_blocks
from block_detector import detect_prefilled_blocks
from color_requirement_detector import detect_color_requirements



class MemeSolverWorker(QObject):
    """
    Worker for Meme Mode.
    Intentionally fails and retries with increasing intelligence.
    """
    finished = Signal(bool, str)
    progress_update = Signal(str)
    
    # Meme specific signals
    meme_phrase_update = Signal(str)  # Update the philosophy text
    meme_attempt_update = Signal(int) # Update attempt counter
    request_audio_fail = Signal()     # Request main thread to play fail sound
    request_overlay_fail = Signal(tuple)   # Request main thread to show fail overlay at (x,y,w,h)
    
    def __init__(self, assets_dir, debug_mode=False):
        super().__init__()
        self.assets_dir = assets_dir
        self.debug_mode = debug_mode
        self.phrases_config = self._load_phrases()
        self.reset_handler = ResetHandler()
        self.max_random_attempts = 325
        
    def _load_phrases(self):
        path = os.path.join(self.assets_dir, "meme", "phrases.yaml")
        try:
            with open(path, "r", encoding="utf-8") as f:
                return yaml.safe_load(f)
        except Exception as e:
            print(f"Failed to load phrases: {e}")
            return {"default_phrase": "...", "phrases": []}
            
    def _get_phrase(self, attempt_count):
        phrases = self.phrases_config.get("phrases", [])
        for p in phrases:
            cond = p.get("condition", {})
            min_val = cond.get("min", -1)
            max_val = cond.get("max", float('inf'))
            if min_val <= attempt_count <= max_val:
                return p.get("output", "")
        return self.phrases_config.get("default_phrase", "")

    def run(self):
        try:
            # 1. Capture and Analysis (Standard)
            self.progress_update.emit("正在截图...")
            img_path = "temp_solve.png"
            capture_screen(img_path)
            
            grid_info = detect_grid(img_path)
            if not grid_info:
                self.finished.emit(False, "未找到网格")
                return
                
            prefilled = detect_prefilled_blocks(img_path, grid_info)
            requirements = detect_color_requirements(img_path, grid_info)
            pieces = detect_all_pieces(img_path)
            
            # Map requirements
            solver_requirements = {}
            for color, reqs in requirements.items():
                solver_requirements[color] = {
                    'row': reqs['request_per_row'],
                    'col': reqs['request_per_col']
                }
                
            self.progress_update.emit("正在计算完美解法...")
            
            # Get ONE perfect solution to guide us
            perfect_solution = solve(grid_info.rows, grid_info.cols, prefilled, pieces, solver_requirements)
            
            if not perfect_solution:
                self.finished.emit(False, "无解")
                return
                
            # Initialize Meme State
            attempt_count = 1
            # Weights for each piece index. Key: piece_idx, Value: float probability (0.0 to 1.0)
            # Init at 0.0
            weights = {i: 0.0 for i in range(len(pieces))}
            
            grid_cell_size = grid_info.cell_size
            grid_origin_x = grid_info.bbox[0]
            grid_origin_y = grid_info.bbox[1]
            grid_bbox = grid_info.bbox  # (x, y, w, h)

            while True:
                # Update UI
                self.meme_attempt_update.emit(attempt_count)
                phrase = self._get_phrase(attempt_count)
                self.meme_phrase_update.emit(phrase)
                
                # Check if we should stop being stupid
                use_perfect = (attempt_count >= self.max_random_attempts)
                
                self.progress_update.emit(f"正在尝试第 {attempt_count} 次...")
                
                # Current simulation grid
                sim_grid = [[None for _ in range(grid_info.cols)] for _ in range(grid_info.rows)]
                for r in range(grid_info.rows):
                    for c in range(grid_info.cols):
                        if prefilled[r][c] == 1:
                            pass # Prefilled handled in can_place by checking prefilled array
                
                # We need to fill prefilled in sim_grid? can_place checks 'prefilled' arg separately.
                # But place_piece updates grid.
                # Let's keep sim_grid as just the color strings.
                
                current_failure = False
                failure_piece_idx = -1
                
                # We interpret the perfect solution as a sequence of steps.
                # perfect_solution is List[Dict] usually sorted by... actually backtrack order.
                # The 'pieces' list index is constant.
                # We should iterate through pieces in the order the SOLVER placed them?
                # The solver returns a list of placements. We can iterate that list.
                
                for step_idx, sol_step in enumerate(perfect_solution):
                    piece_idx = sol_step['piece_idx']
                    # The corresponding piece object
                    piece_data = pieces[piece_idx]
                    
                    # Decide placement
                    chosen_anchor = None
                    chosen_rotation = 0
                    chosen_shape = None # The rotated shape
                    r_anchor_offset = None
                    
                    # PRE-CALCULATE PERFECT MOVE VALIDITY
                    # We need to know if the perfect move is valid in the CURRENT sim_grid
                    bs_shape = piece_data['shape']
                    perf_rotation = sol_step['rotation']
                    perf_shape = bs_shape
                    # Rotate
                    from solver import rotate_shape_90, can_place # Ensure imported
                    for _ in range(perf_rotation):
                        perf_shape = rotate_shape_90(perf_shape)
                    
                    perf_anchor = sol_step['anchor']
                    perf_anchor_offset = calculate_anchor(perf_shape)
                    
                    perf_valid = can_place(sim_grid, perf_shape, perf_anchor[0], perf_anchor[1], 
                                         perf_anchor_offset, piece_data['color'], prefilled)
                    
                    # Probability check
                    current_weight = weights.get(piece_idx, 0.0)
                    is_correct_choice = False
                    
                    # "如果当前的局面里正确位置会和之前的方块重叠，不给正确位置加权"
                    # Meaning: if perf_valid is False, we act as if weight is 0 (force random)
                    if (use_perfect or random.random() < current_weight) and perf_valid:
                        is_correct_choice = True
                    
                    if is_correct_choice:
                        chosen_anchor = perf_anchor
                        chosen_rotation = perf_rotation
                        chosen_shape = perf_shape
                        r_anchor_offset = perf_anchor_offset
                        
                        # Update sim_grid
                        sim_grid = place_piece(sim_grid, chosen_shape, chosen_anchor[0], chosen_anchor[1], 
                                   r_anchor_offset, piece_data['color'])
                    else:
                        # RANDOM CHOICE
                        # 1. Find all valid placements for this piece on current sim_grid
                        valid_moves = []
                        
                        base_shape = piece_data['shape']
                        base_anchor_offset = calculate_anchor(base_shape)
                        
                        # We need to generate all rotations and positions
                        # This duplicates solver logic but restricted to current Grid state
                        from solver import get_rotations_with_anchors
                        rots = get_rotations_with_anchors(base_shape, base_anchor_offset)
                        
                        for r_shape, r_count, r_anchor in rots:
                            for r in range(grid_info.rows):
                                for c in range(grid_info.cols):
                                    if can_place(sim_grid, r_shape, r, c, r_anchor, piece_data['color'], prefilled):
                                        valid_moves.append({
                                            'anchor': (r, c),
                                            'rotation': r_count,
                                            'shape': r_shape,
                                            'anchor_offset': r_anchor
                                        })
                        
                        if not valid_moves:
                            print(f"Piece {piece_idx} has NO valid moves!")
                            current_failure = True
                            failure_piece_idx = piece_idx # Itself failed
                            break # Fail attempt
                        
                        # Pick random
                        move = random.choice(valid_moves)
                        chosen_anchor = move['anchor']
                        chosen_rotation = move['rotation']
                        chosen_shape = move['shape']
                        r_anchor_offset = move['anchor_offset']
                        
                        # Place it
                        sim_grid = place_piece(sim_grid, chosen_shape, chosen_anchor[0], chosen_anchor[1], 
                                   r_anchor_offset, piece_data['color'])
                        
                        # NEW: Check if this placement causes any row/col to exceed requirements
                        # "如果这样导致了任何地方的方块个数超过对应的要求个数...那么这次尝试失败"
                        exceeds = False
                        color = piece_data['color']
                        
                        if color in solver_requirements:
                            req_row = solver_requirements[color]['row']
                            req_col = solver_requirements[color]['col']
                            
                            # Check rows
                            for r in range(grid_info.rows):
                                count = sum(1 for c in range(grid_info.cols) if sim_grid[r][c] == color)
                                if count > req_row[r]:
                                    exceeds = True
                                    break
                            
                            if not exceeds:
                                # Check cols
                                # ... existing col check logic ...
                                for c in range(grid_info.cols):
                                    count = sum(1 for r in range(grid_info.rows) if sim_grid[r][c] == color)
                                    if count > req_col[c]:
                                        exceeds = True
                                        break
                        else:
                            # 'unknown' or unlisted color -> ignore requirement checks
                            pass
                        
                        if exceeds:
                            print(f"Placement of {piece_idx} exceeded requirements for {color}!")
                            current_failure = True
                            failure_piece_idx = piece_idx
                            
                            # Execute the move visually so user sees the mistake
                            # (Code below executes move)
                        
                        else:
                            # Only check next block if we haven't already failed
                            # CHECK NEXT BLOCK
                            # If there is a next block
                            if step_idx + 1 < len(perfect_solution):
                                next_sol_step = perfect_solution[step_idx + 1]
                                next_piece_idx = next_sol_step['piece_idx']
                                next_piece = pieces[next_piece_idx]
                                
                                # Check if next piece has ANY valid move
                                has_any_move = False
                                
                                nb_shape = next_piece['shape']
                                nb_anchor = calculate_anchor(nb_shape)
                                from solver import get_rotations_with_anchors
                                nb_rots = get_rotations_with_anchors(nb_shape, nb_anchor)
                                
                                for nr_shape, nr_count, nr_anchor in nb_rots:
                                    for nr in range(grid_info.rows):
                                        for nc in range(grid_info.cols):
                                            if can_place(sim_grid, nr_shape, nr, nc, nr_anchor, next_piece['color'], prefilled):
                                                has_any_move = True
                                                break
                                        if has_any_move: break
                                    if has_any_move: break
                                
                                if not has_any_move:
                                    print(f"Placement of {piece_idx} blocked {next_piece_idx}!")
                                    current_failure = True
                                    failure_piece_idx = piece_idx # piece_idx caused the block
                                    # Execute this move anyway? yes
                    
                    # EXECUTE MOVE
                    if chosen_anchor is None:
                         # Should not happen unless valid_moves empty
                         pass
                    else:
                         # Calculate screen coordinates
                         px, py, pw, ph = piece_data['bbox']
                         offset_x, offset_y = piece_data['shape_offset']
                         piece_cell_size = piece_data['cell_size']
                         
                         # Src
                         orig_ar, orig_ac = calculate_anchor(piece_data['shape'])
                         src_x = px + offset_x + (orig_ac + 0.5) * piece_cell_size
                         src_y = py + offset_y + (orig_ar + 0.5) * piece_cell_size
                         
                         # Dst
                         dst_x = grid_origin_x + (chosen_anchor[1] + 0.5) * grid_cell_size
                         dst_y = grid_origin_y + (chosen_anchor[0] + 0.5) * grid_cell_size
                         
                         # Check if this is a "Success" move (no failure detected)
                         # In meme mode, if we reach here, we are about to execute a move.
                         # If we are not failing, we might be winning?
                         # Actually meme mode loops until failure or completion.
                         # A "Success" is when we finish the loop without failure.
                         # But here we are executing piece by piece.
                         # If this is the LAST piece of the solution, we might be winning.
                         
                         is_last_piece = (step_idx == len(perfect_solution) - 1)
                         should_prevent = (self.debug_mode and is_last_piece and not current_failure)
                         
                         drag_and_rotate(src_x, src_y, dst_x, dst_y, chosen_rotation, prevent_drop=should_prevent)
                         time.sleep(0.1)

                    if current_failure:
                        break
                        
                # End of Attempt Loop
                if current_failure:
                    # Handle Failure
                    self.progress_update.emit(f"正在尝试第 {attempt_count} 次......失败")
                    
                    # Increase weight
                    if failure_piece_idx != -1:
                        weights[failure_piece_idx] = min(1.0, weights[failure_piece_idx] + 0.1)
                        print(f"Increased weight for piece {failure_piece_idx} to {weights[failure_piece_idx]}")
                    
                    # Effects
                    self.request_overlay_fail.emit(grid_bbox)
                    self.request_audio_fail.emit()
                    
                    # Reset
                    self.progress_update.emit("正在重置...")
                    if not self.reset_handler.perform_reset():
                        self.finished.emit(False, "重置失败，无法继续")
                        return
                        
                    attempt_count += 1
                else:
                    # Success!
                    self.finished.emit(True, "完成")
                    return

        except Exception as e:
            import traceback
            traceback.print_exc()
            self.finished.emit(False, f"Error: {e}")

