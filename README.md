# DeltaSolve

**DeltaSolve** 是一个针对 **《明日方舟：终末地》** (Arknights: Endfield) 中 **“源石电路模块”** (Source Circuit Module) 小游戏（常见于Delta型维修机器人）的智能自动化求解器。

它利用计算机视觉技术 (OpenCV) 从屏幕实时检测游戏状态，并使用高效的回溯算法寻找最优解，最后通过模拟鼠标操作自动完成拼图。

## 主要功能 (Key Features)

- **实时检测**: 自动通过 OCR 和形状分析识别游戏网格、预填方块、颜色需求以及底部的拼图碎片。
- **智能求解**: 内置高效回溯算法，支持处理碎片旋转和复杂的行列颜色数量约束。
- **自动执行**: 计算出方案后，自动控制鼠标拖拽并旋转碎片到正确位置。
- **悬浮界面**: 非侵入式的 PySide6 悬浮窗，仅在检测到游戏界面时显示，提供状态监控和一键求解功能。

## 环境要求 (Prerequisites)

- **Python 3.10+**
- **依赖库**:
    - `PySide6` (UI界面)
    - `opencv-python` (计算机视觉)
    - `pyautogui` (自动化控制)
    - `numpy` (数理计算/图像处理)
    - `pyyaml` (配置/调试)
    - `pillow` (图像处理)

## 安装与使用 (Installation & Usage)

1.  **安装依赖**:
    确保已安装 Python，然后在终端运行：
    ```bash
    pip install PySide6 opencv-python pyautogui numpy pyyaml pillow
    # 如果使用 uv 或 poetry 等虚拟环境管理工具，请同步您的环境。
    ```

2.  **运行程序**:
    ```bash
    python main.py
    ```

3.  **使用说明**:
    1.  启动《明日方舟：终末地》并进入“源石电路模块”小游戏界面。
    2.  运行 `main.py`。当检测到游戏界面时，屏幕上会出现一个状态悬浮窗。
    3.  点击悬浮窗上的 **“自动求解”** 按钮。
    4.  **注意**: 程序开始操作鼠标时，请**不要移动鼠标**，以免干扰自动化执行。

## 项目结构 (Project Structure)

- `src/`: 核心逻辑模块
    - `solver.py`: 拼图求解算法 (Backtracking)
    - `*_detector.py`: 视觉识别模块 (网格、需求、碎片检测)
    - `automation.py`: 鼠标自动化控制
    - `window_capture.py`: 屏幕截图工具
- `main.py`: 程序入口及悬浮窗 UI 逻辑

## 免责声明 (Disclaimer)

本工具仅供学习和教育目的使用，请合理使用。
