# DeltaSolve (Endfield Circuit Solver / 终末地电路模块求解器)

一个为《明日方舟：终末地》设计的自动化工具，专门用于解决“源石电路模块”拼图。基于计算机视觉实时检测游戏状态，并自动执行最优解。

## 特性

- **智能求解算法**:
  - 内置高效回溯算法，能够在毫秒级计算出复杂拼图的解决方案。
  - 支持处理旋转、多颜色约束及连通性检查。
- **实时识别**: 使用 OCR 和图像匹配技术，实时检测游戏内的网格、预填方块和待选碎片。
- **自动化操作**: 计算完成后，自动接管鼠标进行拖拽和旋转操作，解放双手。
- **用户友好**:
  - 非侵入式 PySide6 悬浮窗，仅在检测到游戏时激活。
  - 一键启动/暂停，实时状态反馈。

## 快速开始

1.  **下载**: 前往 [Releases 页面](https://github.com/ZeroAd-06/DeltaSolve/releases) 下载最新的发行版文件。
2.  **运行**: 直接运行 `DeltaSolve.exe`。
3.  **开始使用**:
    - 启动《明日方舟：终末地》并进入“源石电路模块”界面。
    - 程序会自动识别游戏窗口并显示悬浮窗。
    - 点击悬浮窗上的 **“自动求解”** 开始运行。
    - 程序将自动扫描盘面、计算路径并执行操作。

## 赤石模式

本项目参加了[籽岷](https://space.bilibili.com/686127)和[魔法zc目录](https://space.bilibili.com/13164144)的[终末地赤石科技大赛](https://www.bilibili.com/video/BV17E6qBTEyp/)。

要体验它的赤石模式的话，只需要使用`-meme`参数运行，或者使用发行版中附带的快捷方式即可。体验穷举的快乐吧！

## 从源码运行

1.  克隆本仓库:
    ```bash
    git clone https://github.com/ZeroAd-06/DeltaSolve.git
    ```
2.  安装依赖:
    ```bash
    # 安装 uv (如果尚未安装)
    pip install uv

    # 同步项目依赖
    uv sync
    ```
3.  运行主程序:
    ```bash
    uv run main.py
    ```

## 打包构建

本项目包含 PyInstaller 配置，您可以自行打包为可执行文件：

```bash
pyinstaller Deltasolve.spec
```

打包完成后，可执行文件位于 `dist/` 目录下。

## 注意

*   **鼠标干扰**: 程序执行自动化操作时，请**不要移动鼠标**，以免导致拖拽失败。
*   **分辨率支持**: 目前适配主流分辨率。如果遇到识别不准，请确保游戏窗口未被遮挡，或者发 issue 给我。

## 许可证 & 致谢

本项目使用 MIT 许可证，但是 assets/meme 文件夹内的文件可能不属于本项目，不适用许可证，请注意。

感谢 **[Google Material Symbols](https://fonts.google.com/icons)**: 本项目使用的图标资源。在 `Apache License 2.0` 下使用。
---
