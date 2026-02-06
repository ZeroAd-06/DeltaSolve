
import subprocess
import shutil
import os
import sys

# Clean previous build
if os.path.exists("build"):
    shutil.rmtree("build")
if os.path.exists("dist"):
    shutil.rmtree("dist")

# PyInstaller Arguments
# --noconsole: Windowed mode (no terminal)
# --onefile: Single exe
# --add-data: Include assets
# --name: Name of executable
cmd = [
    sys.executable, "-m", "PyInstaller",
    "--noconsole",
    "--onefile",
    "--name=Deltasolve",
    "--add-data=assets;assets",
    "--icon=assets/icon.png",
    "--paths=src",
    "main.py"
]

print("Running PyInstaller...")
print("Command:", " ".join(cmd))

try:
    subprocess.check_call(cmd)
    print("\n-----------------------------------------------------------")
    print("Build complete successfully!")
    print(f"Executable is located at: {os.path.abspath('dist/Deltasolve.exe')}")
    print("-----------------------------------------------------------")
except subprocess.CalledProcessError as e:
    print(f"Build failed with error code {e.returncode}")
    sys.exit(e.returncode)
