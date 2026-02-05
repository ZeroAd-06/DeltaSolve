import sys
import time
import threading
import pyautogui # type: ignore
from pathlib import Path
from PySide6.QtWidgets import QApplication, QWidget, QPushButton, QVBoxLayout, QLabel, QCheckBox, QHBoxLayout
from PySide6.QtCore import Qt, QTimer, Signal, QObject
from PySide6.QtGui import QFont, QColor, QPalette

# Improve high-DPI display
# Improve high-DPI display
try:
    import os
    # Disable Qt High DPI scaling to match screen coordinates 1:1
    os.environ["QT_ENABLE_HIGHDPI_SCALING"] = "0"
    os.environ["QT_AUTO_SCREEN_SCALE_FACTOR"] = "0"
    
    from ctypes import windll
    # Set to DPI_UNAWARE (0) to let Windows handle scaling if needed, 
    # to avoid coordinate mismatch between PySide6 and PyAutoGUI
    windll.shcore.SetProcessDpiAwareness(0) 
except ImportError:
    pass

# Import our modules
sys.path.insert(0, str(Path(__file__).parent / 'src'))
from ocr_detector import detect_game_text
from grid_detector import detect_grid
from block_detector import detect_prefilled_blocks
from color_requirement_detector import detect_color_requirements
from piece_detector import detect_pieces
from piece_shape_detector import detect_all_pieces
from anchor_calculator import calculate_anchor
from solver import solve
from window_capture import capture_screen
from automation import drag_and_rotate, click_at
import ctypes

def get_foreground_process_name():
    """Get the process name of the current foreground window."""
    try:
        hwnd = windll.user32.GetForegroundWindow()
        if not hwnd: return None
        
        pid = ctypes.c_ulong()
        windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        
        # PROCESS_QUERY_INFORMATION (0x0400) | PROCESS_VM_READ (0x0010)
        process = windll.kernel32.OpenProcess(0x0400 | 0x0010, False, pid)
        if not process: return None
        
        buf = ctypes.create_unicode_buffer(512)
        # GetModuleBaseNameW (nSize is in characters)
        if windll.psapi.GetModuleBaseNameW(process, 0, buf, len(buf)):
            name = buf.value
        else:
            name = None
            
        windll.kernel32.CloseHandle(process)
        return name
    except Exception:
        return None

class SolverWorker(QObject):
    """Worker for running solver logic in background"""
    finished = Signal(bool, str)
    progress_update = Signal(str)

    def run(self):
        try:
            self.progress_update.emit("正在截图...")
            img_path = "temp_solve.png"
            capture_screen(img_path)

            self.progress_update.emit("正在分析...")
            grid_info = detect_grid(img_path)
            if not grid_info:
                self.finished.emit(False, "未找到网格")
                return

            # Extract info
            prefilled = detect_prefilled_blocks(img_path, grid_info)
            requirements = detect_color_requirements(img_path, grid_info)
            pieces = detect_all_pieces(img_path)

            # Map requirements for solver
            # After fixing color_requirement_detector, it now returns:
            # 'request_per_row': requirements for each row (from left indicators)
            # 'request_per_col': requirements for each column (from above indicators)
            # Solver expects: requirements[color] = {'row': [...], 'col': [...]}
            solver_requirements = {}
            for color, reqs in requirements.items():
                solver_requirements[color] = {
                    'row': reqs['request_per_row'],  # No swap needed anymore
                    'col': reqs['request_per_col']
                }

            self.progress_update.emit("正在求解...")
            solutions = solve(grid_info.rows, grid_info.cols, prefilled, pieces, solver_requirements)
            
            if not solutions:
                # Dump debug data
                debug_data = {
                    'rows': grid_info.rows,
                    'cols': grid_info.cols,
                    'prefilled_blocks': prefilled,
                    'requirements': requirements,
                    'pieces': pieces,
                    'grid_bbox': grid_info.bbox
                }
                import yaml
                with open("debug_solve.yaml", "w") as f:
                    yaml.dump(debug_data, f)
                    
                self.finished.emit(False, "未找到解法 (数据已保存)")
                return

            self.progress_update.emit("正在执行...")
            
            # Execute
            grid_cell_size = grid_info.cell_size
            grid_x = grid_info.bbox[0]
            grid_y = grid_info.bbox[1]

            for step in solutions:
                piece_idx = step['piece_idx']
                anchor_r, anchor_c = step['anchor'] # Grid coordinates (0..rows-1, 0..cols-1)
                rotation = step['rotation']
                
                piece_data = pieces[piece_idx]
                px, py, pw, ph = piece_data['bbox']
                shape = piece_data['shape']
                offset_x, offset_y = piece_data['shape_offset']
                piece_cell_size = piece_data['cell_size']
                
                # Calculate anchor offset inside the piece (r, c)
                
                # 1. Calculate anchor of ORIGINAL shape
                orig_ar, orig_ac = calculate_anchor(shape)
                
                # 2. Pixel position of this anchor on screen (Source)
                # Use piece's own cell size for accurate pickup
                src_x = px + offset_x + (orig_ac + 0.5) * piece_cell_size
                src_y = py + offset_y + (orig_ar + 0.5) * piece_cell_size
                
                # 3. Target position on grid (Destination)
                # Use GRID's cell size for placement
                dst_x = grid_x + (anchor_c + 0.5) * grid_cell_size
                dst_y = grid_y + (anchor_r + 0.5) * grid_cell_size
                
                # 4. Perform Drag
                drag_and_rotate(src_x, src_y, dst_x, dst_y, rotation)
                time.sleep(0.1)

            self.finished.emit(True, "完成")
            
        except Exception as e:
            import traceback
            traceback.print_exc()
            self.finished.emit(False, f"错误: {str(e)}")

class OverlayWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        
        self.last_game_detect_time = 0
        self.is_solving = False
        self.auto_solve_active = False # Checkbox state
        self.first_show = True

        self.init_ui()
        
        # Worker
        self.worker = SolverWorker()
        self.worker.progress_update.connect(self.update_status)
        self.worker.finished.connect(self.on_solve_finished)
        
        # Monitor timer (background screenshot)
        self.monitor_timer = QTimer(self)
        self.monitor_timer.timeout.connect(self.monitor_loop)
        self.monitor_timer.start(500) # 0.5s interval for faster response

    def init_ui(self):
        # Styles
        self.setStyleSheet("""
            QWidget#container {
                background-color: rgba(114, 112, 109, 200); /* #72706d */
                border-radius: 0px;
                border: 1px solid rgba(255, 255, 255, 50);
            }
            QLabel {
                color: white;
                font-family: "Microsoft YaHei";
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton {
                background-color: #4CAF50;
                color: white;
                border: none;
                border-radius: 4px;
                padding: 4px;
                font-size: 13px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
            QCheckBox {
                color: #ddd;
                font-size: 12px;
            }
        """)

        # Main Layout
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        
        self.container = QWidget()
        self.container.setObjectName("container")
        self.main_layout.addWidget(self.container)
        
        self.layout = QVBoxLayout(self.container)
        self.layout.setContentsMargins(2, 2, 2, 2)
        self.layout.setSpacing(2)

        # UI Elements
        self.status = QLabel("检测中小游戏...")
        self.status.setAlignment(Qt.AlignCenter)
        self.status.hide() # Hidden by default, shown when solving
        self.layout.addWidget(self.status)
        
        # Button + Checkbox Layout
        self.btn_layout = QHBoxLayout()
        
        self.btn_solve = QPushButton("自动求解")
        self.btn_solve.setCursor(Qt.PointingHandCursor)
        self.btn_solve.clicked.connect(self.start_cleanup_countdown)
        self.btn_layout.addWidget(self.btn_solve)
        
        self.cb_auto = QCheckBox("自动")
        self.cb_auto.setToolTip("下次自动激活")
        self.cb_auto.stateChanged.connect(self.on_cb_auto_changed)
        self.btn_layout.addWidget(self.cb_auto)
        
        self.layout.addLayout(self.btn_layout)
        
        self.cancel_label = QLabel("点击以取消") # Shown during countdown
        self.cancel_label.setAlignment(Qt.AlignCenter)
        self.cancel_label.setStyleSheet("color: #aaa; font-size: 12px;")
        self.cancel_label.hide()
        self.layout.addWidget(self.cancel_label)

    def on_cb_auto_changed(self, state):
        self.auto_solve_active = (state == Qt.Checked)

    def update_position(self):
        screen = QApplication.primaryScreen().geometry()
        w, h = screen.width(), screen.height()
        
        # Scaling unit: min(w/16, h/9)
        unit = min(w/16, h/9)
        
        # Config from Plan
        # Right margin: unit * 2.65
        # Top margin: unit * 0.7
        # Width: unit * 2.183
        # Height: unit * 0.3583
        
        win_w = int(unit * 2.183)
        win_h = int(unit * 0.3583)
        
        x = w - int(unit * 2.65)
        y = int(unit * 0.7)
        
        self.setGeometry(x, y, win_w, win_h)
        self.setFixedSize(win_w, win_h)

    def monitor_loop(self):
        if self.is_solving:
            return

        # Check Focus
        fg_process = get_foreground_process_name()
        # Only active if Game or Logic (Python/IDE) is focused
        allowed_apps = ["Enfield.exe", "python.exe", "pycharm64.exe"]
        
        # If we can get the process name, and it is NOT in our allowed list, hide/pause
        if fg_process and fg_process not in allowed_apps:
            if not self.isHidden():
                self.hide()
            return

        # Capture and Detect
        img_path = "monitor.png"
        capture_screen(img_path)
        
        has_game = detect_game_text(img_path)
        
        if has_game:
            self.last_game_detect_time = time.time()
            if self.isHidden():
                self.show()
                self.update_position()
                # self.status.setText("发现小游戏") # Removed as requested
                self.status.hide() 
                self.btn_solve.show()
                self.cb_auto.show()
                
                if self.auto_solve_active:
                    self.start_cleanup_countdown()
        else:
            # Hide if not seen for 10 seconds
            if time.time() - self.last_game_detect_time > 10 and not self.isHidden():
                self.hide()

    def start_cleanup_countdown(self):
        if self.is_solving: return
        
        self.is_solving = True
        
        # Clear layout for solving state
        self.btn_solve.hide()
        self.cb_auto.hide()
        
        self.status.show() 
        self.cancel_label.show()
        
        self.countdown_val = 1
        self.status.setText(f"{self.countdown_val}秒后求解")
        
        self.countdown_timer = QTimer(self)
        self.countdown_timer.timeout.connect(self.countdown_tick)
        self.countdown_timer.start(1000)
        
    def countdown_tick(self):
        self.countdown_val -= 1
        if self.countdown_val > 0:
            self.status.setText(f"{self.countdown_val}秒后求解")
        else:
            self.countdown_timer.stop()
            self.cancel_label.hide()
            self.start_solving()

    def start_solving(self):
        self.status.setText("求解中...")
        thread = threading.Thread(target=self.worker.run)
        thread.daemon = True
        thread.start()

    def update_status(self, text):
        self.status.setText(text)

    def on_solve_finished(self, success, msg):
        self.status.setText(msg)
        if success:
            # Step 12: Finish
            QTimer.singleShot(2000, self.finish_sequence)
        else:
            self.is_solving = False
            self.status.hide()
            self.btn_solve.show()
            self.cb_auto.show()

    def finish_sequence(self):
        # Click center
        screen = QApplication.primaryScreen().geometry()
        cx, cy = screen.width() // 2, screen.height() // 2
        click_at(cx, cy)
        
        self.hide()
        self.is_solving = False
        self.btn_solve.show()
        self.cb_auto.show()
        self.status.setText("检测中小游戏...")
        self.status.hide()
        
        # Pause monitoring for 1 seconds
        self.monitor_timer.stop()
        QTimer.singleShot(1000, self.resume_monitoring)

    def resume_monitoring(self):
        self.monitor_timer.start(500)

    def mousePressEvent(self, event):
        # Allow clicking to cancel during countdown (optional)
        if self.is_solving and self.countdown_val > 0:
            self.countdown_timer.stop()
            self.is_solving = False
            self.btn_solve.show()
            self.cb_auto.show()
            self.cancel_label.hide()
            self.status.hide()
            # self.status.setText("已取消")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = OverlayWindow()
    # Don't show initially, wait for monitor loop
    # But for debugging, show it
    # window.show()
    # window.update_position()
    
    sys.exit(app.exec())
