# USB Digital Microscope

A beautiful, cross-platform desktop application for USB digital microscopes. Built with Python and PyQt6, featuring a professional scientific UI with real-time image processing, measurement tools, and capture capabilities.

![USB Digital Microscope App](Screenshot%202026-01-04%20at%2015.17.57.png)

## Features

| Feature | Description |
|---------|-------------|
| **Live View** | Real-time camera feed with smooth 30 FPS performance |
| **Photo Capture** | Save high-quality PNG images with one click |
| **Video Recording** | Record MP4 videos of your microscope sessions |
| **Digital Zoom** | 1x to 5x zoom with smooth scaling |
| **Brightness/Contrast** | Real-time image adjustments |
| **Crosshair Overlay** | Center crosshair for precision alignment |
| **Grid Overlay** | Reference grid for measurements |
| **Measurement Tool** | Click two points to measure distances |
| **Scientific UI** | Professional dark theme with data panels |

## Requirements

- Python 3.8+
- USB Digital Microscope (tested with Genesys Logic USB2.0 Digital Camera)
- macOS or Windows

## Installation

1. Clone this repository:
```bash
git clone https://github.com/yourusername/usb-digital-microscope.git
cd usb-digital-microscope
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Run the application:
```bash
python microscope_app.py
```

## Usage

1. Connect your USB digital microscope
2. Launch the application
3. Select your camera from the dropdown (click "Refresh" if needed)
4. Click **"START CAMERA"** to begin live view
5. Use the controls to adjust zoom, brightness, and contrast
6. Click **"CAPTURE"** to save images or **"RECORD"** for video

### Measurement Tool

1. Enable "Measure Distance" mode
2. Click two points on the live view
3. Distance is calculated and displayed
4. Adjust "Scale (px/unit)" to calibrate measurements

## Building Standalone Executable

Create a standalone application that runs without Python installed:

```bash
pip install pyinstaller
python build_app.py
```

The executable will be created in the `dist/` folder.

## Camera Permissions (macOS)

On macOS, you'll need to grant camera access:
1. Go to **System Preferences → Privacy & Security → Camera**
2. Enable access for **Python** or **Terminal**

## Project Structure

```
usb-digital-microscope/
├── microscope_app.py    # Main application
├── build_app.py         # Build script for executables
├── requirements.txt     # Python dependencies
└── README.md           # This file
```

## License

MIT License - feel free to use and modify for your projects.

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.
