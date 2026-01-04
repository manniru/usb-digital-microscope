#!/usr/bin/env python3
"""
Build script for USB Digital Microscope Application
Creates standalone executables for macOS and Windows
"""

import subprocess
import sys
import platform
import shutil
from pathlib import Path


def build_app():
    """Build the application using PyInstaller."""

    app_name = "USB Digital Microscope"
    script_name = "microscope_app.py"

    # Base PyInstaller command
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--name", app_name,
        "--onefile",
        "--windowed",
        "--clean",
        "--noconfirm",
    ]

    # Platform-specific options
    if platform.system() == "Darwin":  # macOS
        cmd.extend([
            "--osx-bundle-identifier", "com.scientific.microscope",
            "--target-architecture", "universal2",
        ])
    elif platform.system() == "Windows":
        cmd.extend([
            "--icon", "icon.ico",  # Add icon if available
        ])

    # Hidden imports for PyQt6 and OpenCV
    hidden_imports = [
        "PyQt6.QtCore",
        "PyQt6.QtGui",
        "PyQt6.QtWidgets",
        "cv2",
        "numpy",
    ]

    for imp in hidden_imports:
        cmd.extend(["--hidden-import", imp])

    # Add the main script
    cmd.append(script_name)

    print(f"Building {app_name} for {platform.system()}...")
    print(f"Command: {' '.join(cmd)}")

    # Run PyInstaller
    result = subprocess.run(cmd)

    if result.returncode == 0:
        print(f"\n{'='*50}")
        print(f"Build successful!")
        print(f"{'='*50}")

        dist_path = Path("dist")
        if platform.system() == "Darwin":
            app_path = dist_path / f"{app_name}.app"
            if app_path.exists():
                print(f"Application bundle: {app_path}")
        else:
            exe_path = dist_path / f"{app_name}.exe"
            if exe_path.exists():
                print(f"Executable: {exe_path}")

        print(f"\nYou can find the built application in the 'dist' folder.")
    else:
        print(f"\nBuild failed with return code: {result.returncode}")
        sys.exit(1)


def clean_build():
    """Clean build artifacts."""
    dirs_to_remove = ["build", "dist", "__pycache__"]
    files_to_remove = list(Path(".").glob("*.spec"))

    for d in dirs_to_remove:
        path = Path(d)
        if path.exists():
            shutil.rmtree(path)
            print(f"Removed: {path}")

    for f in files_to_remove:
        f.unlink()
        print(f"Removed: {f}")

    print("Clean complete.")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "clean":
        clean_build()
    else:
        build_app()
