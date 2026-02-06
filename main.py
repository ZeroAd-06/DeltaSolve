import sys
import time
import threading
import pyautogui # type: ignore
from pathlib import Path
from PySide6.QtWidgets import QApplication, QWidget, QPushButton, QVBoxLayout, QLabel, QCheckBox, QHBoxLayout, QGraphicsOpacityEffect, QSystemTrayIcon, QMenu
from PySide6.QtCore import Qt, QTimer, Signal, QObject, QUrl, QPropertyAnimation, QEasingCurve
from PySide6.QtGui import QFont, QColor, QPalette, QPixmap, QIcon, QAction, QDesktopServices
from PySide6.QtMultimedia import QSoundEffect
import random
import os
import pygame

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
from meme_solver import MemeSolverWorker
import ctypes




def get_resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller """
    try:
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    except AttributeError:
        base_path = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_path, relative_path)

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
    
    def __init__(self, debug_mode=False):
        super().__init__()
        self.debug_mode = debug_mode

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
                is_last_step = (step == solutions[-1])
                should_prevent = (self.debug_mode and is_last_step)
                
                drag_and_rotate(src_x, src_y, dst_x, dst_y, rotation, prevent_drop=should_prevent)
                time.sleep(0.1)

            self.finished.emit(True, "完成")
            
        except Exception as e:
            import traceback
            traceback.print_exc()
            self.finished.emit(False, f"错误: {str(e)}")

from PySide6.QtCore import QParallelAnimationGroup, QSequentialAnimationGroup, QRect

class MemeEffectWindow(QWidget):
    """Window for displaying meme failure effects with impact."""
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_TransparentForMouseEvents) # Click through
        
        # Ghost label for shockwave effect
        self.ghost_label = QLabel(self)
        self.ghost_label.setScaledContents(True)
        self.ghost_label.setStyleSheet("background: transparent;")
        
        # Main label
        self.label = QLabel(self)
        self.label.setScaledContents(True)
        self.label.setStyleSheet("background: transparent;")
        
        # Effects
        self.opacity_effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self.opacity_effect)
        
        self.ghost_opacity = QGraphicsOpacityEffect(self.ghost_label)
        self.ghost_label.setGraphicsEffect(self.ghost_opacity)

    def show_effect(self, rect_tuple, image_path):
        x, y, w, h = rect_tuple
        
        # Load pixmap
        pixmap = QPixmap(str(image_path))
        self.label.setPixmap(pixmap)
        self.ghost_label.setPixmap(pixmap)
        
        # Set initial state
        self.setGeometry(x - int(w*0.5), y - int(h*0.5), w * 2, h * 2) # Larger canvas for expansion
        
        # Center the content initially matches the target rect (relative to canvas)
        # Canvas is at (x-w/2, y-h/2). Top-left is (w/2, h/2) relative?
        # Let's simplify: Set window exactly at x,y,w,h first.
        # But we need to expand OUTSIDE bounds.
        # So we set window larger.
        margin = 100
        self.setGeometry(x - margin, y - margin, w + margin*2, h + margin*2)
        
        base_rect = QRect(margin, margin, w, h)
        self.label.setGeometry(base_rect)
        self.ghost_label.setGeometry(base_rect)
        
        self.opacity_effect.setOpacity(1.0)
        self.ghost_opacity.setOpacity(0.5)
        self.show()
        
        # Animation Group
        self.group = QParallelAnimationGroup()
        
        # 1. Main Impact (Pop: 1.0 -> 1.1 -> 1.0)
        # Using Geometry animation on label
        anim_pop = QSequentialAnimationGroup()
        
        pop_out = QPropertyAnimation(self.label, b"geometry")
        pop_out.setDuration(50)
        pop_out.setStartValue(base_rect)
        pop_out.setEndValue(base_rect.adjusted(-10, -10, 10, 10)) # Expand 10px
        pop_out.setEasingCurve(QEasingCurve.OutQuad)
        
        pop_in = QPropertyAnimation(self.label, b"geometry")
        pop_in.setDuration(100)
        pop_in.setStartValue(base_rect.adjusted(-10, -10, 10, 10))
        pop_in.setEndValue(base_rect)
        pop_in.setEasingCurve(QEasingCurve.OutBounce)
        
        anim_pop.addAnimation(pop_out)
        anim_pop.addAnimation(pop_in)
        
        # 2. Ghost Shockwave (Expand significantly and fade)
        anim_ghost = QParallelAnimationGroup()
        
        ghost_geo = QPropertyAnimation(self.ghost_label, b"geometry")
        ghost_geo.setDuration(200)
        ghost_geo.setStartValue(base_rect)
        ghost_geo.setEndValue(base_rect.adjusted(-100, -100, 100, 100)) # Expand 100px
        ghost_geo.setEasingCurve(QEasingCurve.OutExpo)
        
        ghost_fade = QPropertyAnimation(self.ghost_opacity, b"opacity")
        ghost_fade.setDuration(200)
        ghost_fade.setStartValue(0.6)
        ghost_fade.setEndValue(0.0)
        
        anim_ghost.addAnimation(ghost_geo)
        anim_ghost.addAnimation(ghost_fade)
        
        # 3. Main Fade Out (Delayed)
        anim_fade = QSequentialAnimationGroup()
        anim_fade.addPause(500) # Keep visible for 0.5s total (including pop)
        
        fade_out = QPropertyAnimation(self.opacity_effect, b"opacity")
        fade_out.setDuration(300)
        fade_out.setStartValue(1.0)
        fade_out.setEndValue(0.0)
        
        anim_fade.addAnimation(fade_out)
        
        self.group.addAnimation(anim_pop)
        self.group.addAnimation(anim_ghost)
        self.group.addAnimation(anim_fade)
        
        self.group.start()
        
        # Hide after finish (Total time approx 1000ms)
        QTimer.singleShot(1100, self.hide)


class OverlayWindow(QWidget):
    def __init__(self, meme_mode=False, debug_mode=False):
        super().__init__()
        self.meme_mode = meme_mode
        self.debug_mode = debug_mode
        self.setWindowFlags(Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        
        self.last_game_detect_time = 0
        self.is_solving = False
        self.auto_solve_active = False # Checkbox state
        self.first_show = True

        # Audio (Meme Mode)
        self.bgm_effect = None
        self.sfx_effect = None
        self.effect_window = None
        
        if self.meme_mode:
            self.init_audio()
            self.effect_window = MemeEffectWindow()

        self.init_ui()
        
        # Worker
        if self.meme_mode:
            assets_dir = get_resource_path('assets')
            self.worker = MemeSolverWorker(assets_dir, debug_mode=self.debug_mode)
            self.worker.meme_attempt_update.connect(self.on_meme_attempt)
            self.worker.meme_phrase_update.connect(self.on_meme_phrase)
            self.worker.request_audio_fail.connect(self.play_fail_sound)
            self.worker.request_overlay_fail.connect(self.show_fail_overlay)
        else:
            self.worker = SolverWorker(debug_mode=self.debug_mode)
            
        self.worker.progress_update.connect(self.update_status)
        self.worker.finished.connect(self.on_solve_finished)
        
        # Monitor timer (background screenshot)
        self.monitor_timer = QTimer(self)
        self.monitor_timer.timeout.connect(self.monitor_loop)
        self.monitor_timer.start(500) # 0.5s interval for faster response

    def init_audio(self):
        try:
            pygame.mixer.init()
            # Init BGM
            bgm_path = get_resource_path(os.path.join('assets', 'meme', 'bgm.mp3'))
            self.bgm_sound = pygame.mixer.Sound(bgm_path)
            self.bgm_sound.set_volume(0.5)

            # Init SFX
            sfx_path = get_resource_path(os.path.join('assets', 'meme', 'fail.mp3'))
            self.sfx_sound = pygame.mixer.Sound(sfx_path)
            self.sfx_sound.set_volume(1.0)
            
        except Exception as e:
            print(f"Audio Init Error: {e}")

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
        
        # Removed fail_image_label from here as it's now in MemeEffectWindow
        
        self.container = QWidget()
        self.container.setObjectName("container")
        self.main_layout.addWidget(self.container)
        
        self.layout = QVBoxLayout(self.container)
        self.layout.setContentsMargins(5, 5, 5, 5) # Slightly more padding
        self.layout.setSpacing(2)

        # UI Elements
        self.status = QLabel("检测中小游戏...")
        self.status.setAlignment(Qt.AlignCenter)
        self.status.setWordWrap(True)
        self.status.hide() # Hidden by default, shown when solving
        
        if self.meme_mode:
            font = QFont("Microsoft YaHei", 12, QFont.Bold)
            self.status.setFont(font)
            self.status.setAlignment(Qt.AlignLeft | Qt.AlignTop)
            
        self.layout.addWidget(self.status)
        
        # Meme Phrase
        if self.meme_mode:
            self.phrase_label = QLabel("")
            self.phrase_label.setStyleSheet("color: #ccc; font-size: 12px; font-weight: normal;")
            self.phrase_label.setAlignment(Qt.AlignLeft | Qt.AlignTop)
            self.phrase_label.setWordWrap(True)
            self.phrase_label.hide()
            self.layout.addWidget(self.phrase_label)
        
        # Button + Checkbox Layout
        self.btn_layout = QHBoxLayout()
        
        btn_text = "开始尝试" if self.meme_mode else "自动求解"
        self.btn_solve = QPushButton(btn_text)
        self.btn_solve.setCursor(Qt.PointingHandCursor)
        self.btn_solve.clicked.connect(self.start_cleanup_countdown)
        self.btn_layout.addWidget(self.btn_solve)
        
        if not self.meme_mode:
            self.cb_auto = QCheckBox("自动")
            self.cb_auto.setToolTip("下次自动激活")
            self.cb_auto.stateChanged.connect(self.on_cb_auto_changed)
            self.btn_layout.addWidget(self.cb_auto)
        else:
            self.cb_auto = None
        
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
                if self.meme_mode:
                    self.phrase_label.hide()
                self.btn_solve.show()
                if self.cb_auto: self.cb_auto.show()
                
                if self.auto_solve_active and not self.meme_mode:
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
        if self.cb_auto: self.cb_auto.hide()
        
        self.status.show() 
        if self.meme_mode:
            self.phrase_label.show()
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

    def stop_solving(self):
        if not self.is_solving: return
        self.is_solving = False
        self.status.setText("已停止")
        if self.meme_mode and self.bgm_sound:
            self.bgm_sound.stop()
            
        # Ideally we should terminate thread or set flag
        # For this simple app, we might rely on forceful exit or logic check
        # But allow restart?
        self.btn_solve.setText("自动求解" if not self.meme_mode else "开始尝试")
        # To truly stop worker loop (especially meme loop), need a flag
        # We didn't implement 'stop' flag in worker.
        # But this stops UI state.

    def start_solving(self):
        self.status.setText("求解中...")
        
        if self.meme_mode and self.bgm_sound:
            self.bgm_sound.play(loops=-1)
            
        thread = threading.Thread(target=self.worker.run)
        thread.daemon = True
        thread.start()

    def update_status(self, text):
        self.status.setText(text)
        
    def on_meme_attempt(self, count):
        self.status.setText(f"正在尝试第{count}次...")
        
    def on_meme_phrase(self, text):
        self.phrase_label.setText(text)
        
    def play_fail_sound(self):
        if self.meme_mode and self.sfx_sound:
            self.sfx_sound.play()

    def show_fail_overlay(self, item_rect):
        # Pick random image
        try:
            meme_dir = Path(get_resource_path(os.path.join('assets', 'meme', 'failures')))
            images = list(meme_dir.glob("*")) # all files
            if images:
                img_path = random.choice(images)
                if self.effect_window:
                    self.effect_window.show_effect(item_rect, img_path)
        except Exception as e:
            print(f"Overlay Error: {e}")

    def on_solve_finished(self, success, msg):
        if self.meme_mode and self.bgm_sound:
            self.bgm_sound.stop()
            
        self.status.setText(msg)
        if success:
            # Step 12: Finish
            QTimer.singleShot(2000, self.finish_sequence)
        else:
            # Just reset state here if it failed finally
            # But Meme Mode usually keeps going until success or huge failure
            self.is_solving = False
            self.status.hide()
            if self.meme_mode: self.phrase_label.hide()
            self.btn_solve.show()
            if self.cb_auto: self.cb_auto.show()

    def finish_sequence(self):
        # Click center
        screen = QApplication.primaryScreen().geometry()
        cx, cy = screen.width() // 2, screen.height() // 2
        click_at(cx, cy)
        
        self.hide()
        self.is_solving = False
        self.btn_solve.show()
        if self.cb_auto: self.cb_auto.show()
        self.status.setText("检测中小游戏...")
        self.status.hide()
        if self.meme_mode: self.phrase_label.hide()
        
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
            if self.cb_auto: self.cb_auto.show()
            self.cancel_label.hide()
            self.status.hide()
            if self.meme_mode: self.phrase_label.hide()

if __name__ == "__main__":
    import signal
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    
    meme_mode = "-meme" in sys.argv
    debug_mode = "-debug" in sys.argv
    app = QApplication(sys.argv)
    
    # System Tray Icon
    app.setQuitOnLastWindowClosed(False) # Keep running when window hidden
    
    icon_path = get_resource_path(os.path.join('assets', 'icon.png'))
    if not os.path.exists(icon_path):
        # Fallback if icon not found
        print(f"Icon not found at {icon_path}")
        # Try to find any png in assets
        pass

    tray_icon = QSystemTrayIcon(QIcon(icon_path), app)
    tray_icon.setToolTip("DeltaSolve")
    
    # Menu
    menu = QMenu()
    
    # Label Action (disabled)
    ver_action = QAction("DeltaSolve v0.1.0", menu)
    ver_action.setEnabled(False)
    menu.addAction(ver_action)
    
    # Link Action
    link_action = QAction("by Z_06", menu)
    link_action.triggered.connect(lambda: QDesktopServices.openUrl(QUrl("https://github.com/ZeroAd-06/DeltaSolve")))
    menu.addAction(link_action)
    
    menu.addSeparator()
    
    # Quit Action
    quit_action = QAction("退出", menu)
    quit_action.triggered.connect(app.quit)
    menu.addAction(quit_action)
    
    tray_icon.setContextMenu(menu)
    tray_icon.show()
    
    window = OverlayWindow(meme_mode=meme_mode, debug_mode=debug_mode)
    
    # Optional: Click tray icon to show/hide
    def on_tray_activated(reason):
        if reason == QSystemTrayIcon.Trigger:
            if window.isHidden():
                window.show()
                window.update_position()
                window.activateWindow()
            else:
                window.hide()
    
    tray_icon.activated.connect(on_tray_activated)

    sys.exit(app.exec())
