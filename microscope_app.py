"""
USB Digital Microscope Application
A professional scientific microscope viewer with capture, recording, and measurement tools.
Cross-platform: macOS and Windows
"""

import sys
import os
import cv2
import numpy as np
from datetime import datetime
from pathlib import Path
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QSlider, QComboBox, QGroupBox, QGridLayout,
    QFileDialog, QStatusBar, QFrame, QSpinBox, QCheckBox, QSplitter,
    QToolBar, QSizePolicy, QMessageBox
)
from PyQt6.QtCore import Qt, QTimer, QThread, pyqtSignal, QSize, QPoint
from PyQt6.QtGui import QImage, QPixmap, QPainter, QPen, QColor, QFont, QIcon, QAction


class CameraThread(QThread):
    """Thread for capturing camera frames without blocking the UI."""
    frame_ready = pyqtSignal(np.ndarray)
    error_occurred = pyqtSignal(str)

    def __init__(self, camera_index=0):
        super().__init__()
        self.camera_index = camera_index
        self.running = False
        self.cap = None

    def run(self):
        self.cap = cv2.VideoCapture(self.camera_index)
        if not self.cap.isOpened():
            self.error_occurred.emit("Failed to open camera. Please check connection.")
            return

        # Set camera properties for best quality
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)
        self.cap.set(cv2.CAP_PROP_FPS, 30)

        self.running = True
        while self.running:
            ret, frame = self.cap.read()
            if ret:
                self.frame_ready.emit(frame)
            else:
                self.msleep(10)

    def stop(self):
        self.running = False
        self.wait()
        if self.cap:
            self.cap.release()


class MeasurementOverlay:
    """Handles drawing measurement tools on the video feed."""

    def __init__(self):
        self.points = []
        self.measurements = []
        self.grid_enabled = False
        self.crosshair_enabled = True
        self.scale_factor = 1.0  # pixels per unit (configurable)
        self.unit = "px"

    def add_point(self, point):
        self.points.append(point)
        if len(self.points) == 2:
            self.measurements.append(tuple(self.points))
            self.points = []

    def clear_measurements(self):
        self.measurements = []
        self.points = []

    def calculate_distance(self, p1, p2):
        dx = p2[0] - p1[0]
        dy = p2[1] - p1[1]
        return np.sqrt(dx**2 + dy**2) / self.scale_factor


class VideoDisplay(QLabel):
    """Custom widget for displaying video with overlay support."""

    point_clicked = pyqtSignal(QPoint)

    def __init__(self):
        super().__init__()
        self.setMinimumSize(640, 480)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet("""
            QLabel {
                background-color: #0a0a0a;
                border: 2px solid #00ff88;
                border-radius: 8px;
            }
        """)
        self.measuring_mode = False

    def mousePressEvent(self, event):
        if self.measuring_mode and event.button() == Qt.MouseButton.LeftButton:
            self.point_clicked.emit(event.pos())
        super().mousePressEvent(event)


class MicroscopeApp(QMainWindow):
    """Main application window for the USB Digital Microscope."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("USB Digital Microscope - Scientific Edition")
        self.setMinimumSize(1200, 800)

        # State variables
        self.current_frame = None
        self.camera_thread = None
        self.video_writer = None
        self.is_recording = False
        self.zoom_level = 1.0
        self.brightness = 0
        self.contrast = 1.0
        self.measurement = MeasurementOverlay()

        # Output directory
        self.output_dir = Path.home() / "MicroscopeCaptures"
        self.output_dir.mkdir(exist_ok=True)

        self.init_ui()
        self.apply_scientific_theme()

    def init_ui(self):
        """Initialize the user interface."""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        # Main layout with splitter
        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(10)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Left panel - Video display
        video_panel = self.create_video_panel()
        splitter.addWidget(video_panel)

        # Right panel - Controls
        control_panel = self.create_control_panel()
        splitter.addWidget(control_panel)

        splitter.setSizes([800, 350])
        main_layout.addWidget(splitter)

        # Status bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Ready - Connect microscope and click 'Start Camera'")

        # Info labels in status bar
        self.fps_label = QLabel("FPS: --")
        self.resolution_label = QLabel("Resolution: --")
        self.zoom_label = QLabel("Zoom: 1.0x")
        self.status_bar.addPermanentWidget(self.fps_label)
        self.status_bar.addPermanentWidget(self.resolution_label)
        self.status_bar.addPermanentWidget(self.zoom_label)

        # FPS calculation
        self.frame_count = 0
        self.fps_timer = QTimer()
        self.fps_timer.timeout.connect(self.update_fps)
        self.fps_timer.start(1000)

    def create_video_panel(self):
        """Create the video display panel."""
        panel = QFrame()
        panel.setObjectName("videoPanel")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(5, 5, 5, 5)

        # Title
        title = QLabel("LIVE MICROSCOPE VIEW")
        title.setObjectName("panelTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        # Video display
        self.video_display = VideoDisplay()
        self.video_display.point_clicked.connect(self.on_video_clicked)
        layout.addWidget(self.video_display, 1)

        # Quick controls under video
        quick_controls = QHBoxLayout()

        self.btn_start = QPushButton("START CAMERA")
        self.btn_start.setObjectName("primaryButton")
        self.btn_start.clicked.connect(self.toggle_camera)
        quick_controls.addWidget(self.btn_start)

        self.btn_capture = QPushButton("CAPTURE")
        self.btn_capture.setObjectName("captureButton")
        self.btn_capture.clicked.connect(self.capture_image)
        self.btn_capture.setEnabled(False)
        quick_controls.addWidget(self.btn_capture)

        self.btn_record = QPushButton("RECORD")
        self.btn_record.setObjectName("recordButton")
        self.btn_record.clicked.connect(self.toggle_recording)
        self.btn_record.setEnabled(False)
        quick_controls.addWidget(self.btn_record)

        layout.addLayout(quick_controls)

        return panel

    def create_control_panel(self):
        """Create the control panel with all settings."""
        panel = QFrame()
        panel.setObjectName("controlPanel")
        panel.setMaximumWidth(400)

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(15)

        # Camera Selection
        camera_group = self.create_group_box("CAMERA SETTINGS")
        camera_layout = QGridLayout(camera_group)

        camera_layout.addWidget(QLabel("Camera:"), 0, 0)
        self.camera_combo = QComboBox()
        self.detect_cameras()
        camera_layout.addWidget(self.camera_combo, 0, 1)

        btn_refresh = QPushButton("Refresh")
        btn_refresh.clicked.connect(self.detect_cameras)
        camera_layout.addWidget(btn_refresh, 0, 2)

        layout.addWidget(camera_group)

        # Image Controls
        image_group = self.create_group_box("IMAGE ADJUSTMENTS")
        image_layout = QGridLayout(image_group)

        # Zoom
        image_layout.addWidget(QLabel("Zoom:"), 0, 0)
        self.zoom_slider = QSlider(Qt.Orientation.Horizontal)
        self.zoom_slider.setRange(10, 50)
        self.zoom_slider.setValue(10)
        self.zoom_slider.valueChanged.connect(self.update_zoom)
        image_layout.addWidget(self.zoom_slider, 0, 1)
        self.zoom_value_label = QLabel("1.0x")
        image_layout.addWidget(self.zoom_value_label, 0, 2)

        # Brightness
        image_layout.addWidget(QLabel("Brightness:"), 1, 0)
        self.brightness_slider = QSlider(Qt.Orientation.Horizontal)
        self.brightness_slider.setRange(-100, 100)
        self.brightness_slider.setValue(0)
        self.brightness_slider.valueChanged.connect(self.update_brightness)
        image_layout.addWidget(self.brightness_slider, 1, 1)
        self.brightness_value_label = QLabel("0")
        image_layout.addWidget(self.brightness_value_label, 1, 2)

        # Contrast
        image_layout.addWidget(QLabel("Contrast:"), 2, 0)
        self.contrast_slider = QSlider(Qt.Orientation.Horizontal)
        self.contrast_slider.setRange(10, 30)
        self.contrast_slider.setValue(10)
        self.contrast_slider.valueChanged.connect(self.update_contrast)
        image_layout.addWidget(self.contrast_slider, 2, 1)
        self.contrast_value_label = QLabel("1.0")
        image_layout.addWidget(self.contrast_value_label, 2, 2)

        btn_reset = QPushButton("Reset All")
        btn_reset.clicked.connect(self.reset_adjustments)
        image_layout.addWidget(btn_reset, 3, 0, 1, 3)

        layout.addWidget(image_group)

        # Measurement Tools
        measure_group = self.create_group_box("MEASUREMENT TOOLS")
        measure_layout = QGridLayout(measure_group)

        self.cb_crosshair = QCheckBox("Show Crosshair")
        self.cb_crosshair.setChecked(True)
        self.cb_crosshair.stateChanged.connect(self.toggle_crosshair)
        measure_layout.addWidget(self.cb_crosshair, 0, 0)

        self.cb_grid = QCheckBox("Show Grid")
        self.cb_grid.stateChanged.connect(self.toggle_grid)
        measure_layout.addWidget(self.cb_grid, 0, 1)

        self.btn_measure = QPushButton("Measure Distance")
        self.btn_measure.setCheckable(True)
        self.btn_measure.clicked.connect(self.toggle_measure_mode)
        measure_layout.addWidget(self.btn_measure, 1, 0)

        btn_clear_measure = QPushButton("Clear Measurements")
        btn_clear_measure.clicked.connect(self.clear_measurements)
        measure_layout.addWidget(btn_clear_measure, 1, 1)

        measure_layout.addWidget(QLabel("Scale (px/unit):"), 2, 0)
        self.scale_spin = QSpinBox()
        self.scale_spin.setRange(1, 1000)
        self.scale_spin.setValue(100)
        self.scale_spin.valueChanged.connect(self.update_scale)
        measure_layout.addWidget(self.scale_spin, 2, 1)

        layout.addWidget(measure_group)

        # Data Panel
        data_group = self.create_group_box("DATA PANEL")
        data_layout = QGridLayout(data_group)

        data_layout.addWidget(QLabel("Timestamp:"), 0, 0)
        self.timestamp_label = QLabel("--")
        self.timestamp_label.setObjectName("dataValue")
        data_layout.addWidget(self.timestamp_label, 0, 1)

        data_layout.addWidget(QLabel("Frame:"), 1, 0)
        self.frame_label = QLabel("--")
        self.frame_label.setObjectName("dataValue")
        data_layout.addWidget(self.frame_label, 1, 1)

        data_layout.addWidget(QLabel("Last Measurement:"), 2, 0)
        self.measurement_label = QLabel("--")
        self.measurement_label.setObjectName("dataValue")
        data_layout.addWidget(self.measurement_label, 2, 1)

        layout.addWidget(data_group)

        # Output Settings
        output_group = self.create_group_box("OUTPUT SETTINGS")
        output_layout = QGridLayout(output_group)

        output_layout.addWidget(QLabel("Save to:"), 0, 0)
        self.output_path_label = QLabel(str(self.output_dir))
        self.output_path_label.setWordWrap(True)
        self.output_path_label.setObjectName("pathLabel")
        output_layout.addWidget(self.output_path_label, 0, 1)

        btn_browse = QPushButton("Browse...")
        btn_browse.clicked.connect(self.select_output_dir)
        output_layout.addWidget(btn_browse, 1, 0, 1, 2)

        btn_open_folder = QPushButton("Open Captures Folder")
        btn_open_folder.clicked.connect(self.open_captures_folder)
        output_layout.addWidget(btn_open_folder, 2, 0, 1, 2)

        layout.addWidget(output_group)

        # Spacer
        layout.addStretch()

        return panel

    def create_group_box(self, title):
        """Create a styled group box."""
        group = QGroupBox(title)
        group.setObjectName("scientificGroup")
        return group

    def apply_scientific_theme(self):
        """Apply the scientific dark theme."""
        self.setStyleSheet("""
            QMainWindow {
                background-color: #1a1a2e;
            }

            QFrame#videoPanel, QFrame#controlPanel {
                background-color: #16213e;
                border: 1px solid #0f3460;
                border-radius: 10px;
            }

            QLabel#panelTitle {
                color: #00ff88;
                font-size: 14px;
                font-weight: bold;
                font-family: 'Consolas', 'Monaco', monospace;
                padding: 5px;
                letter-spacing: 2px;
            }

            QGroupBox#scientificGroup {
                color: #00ff88;
                font-weight: bold;
                font-size: 11px;
                border: 1px solid #0f3460;
                border-radius: 8px;
                margin-top: 12px;
                padding-top: 10px;
                background-color: #1a1a2e;
            }

            QGroupBox#scientificGroup::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
                color: #00ff88;
            }

            QLabel {
                color: #e0e0e0;
                font-size: 12px;
            }

            QLabel#dataValue {
                color: #00ff88;
                font-family: 'Consolas', 'Monaco', monospace;
                font-size: 11px;
            }

            QLabel#pathLabel {
                color: #888;
                font-size: 10px;
            }

            QPushButton {
                background-color: #0f3460;
                color: #e0e0e0;
                border: 1px solid #00ff88;
                border-radius: 5px;
                padding: 8px 15px;
                font-weight: bold;
                font-size: 11px;
            }

            QPushButton:hover {
                background-color: #1a4a7a;
                border-color: #00ffaa;
            }

            QPushButton:pressed {
                background-color: #00ff88;
                color: #1a1a2e;
            }

            QPushButton:disabled {
                background-color: #2a2a3e;
                border-color: #444;
                color: #666;
            }

            QPushButton#primaryButton {
                background-color: #00aa55;
                border-color: #00ff88;
                color: white;
            }

            QPushButton#primaryButton:hover {
                background-color: #00cc66;
            }

            QPushButton#captureButton {
                background-color: #0066cc;
                border-color: #00aaff;
            }

            QPushButton#captureButton:hover {
                background-color: #0088ff;
            }

            QPushButton#recordButton {
                background-color: #cc3333;
                border-color: #ff4444;
            }

            QPushButton#recordButton:hover {
                background-color: #ff4444;
            }

            QPushButton:checked {
                background-color: #00ff88;
                color: #1a1a2e;
            }

            QSlider::groove:horizontal {
                background: #0f3460;
                height: 6px;
                border-radius: 3px;
            }

            QSlider::handle:horizontal {
                background: #00ff88;
                width: 16px;
                height: 16px;
                margin: -5px 0;
                border-radius: 8px;
            }

            QSlider::handle:horizontal:hover {
                background: #00ffaa;
            }

            QComboBox {
                background-color: #0f3460;
                color: #e0e0e0;
                border: 1px solid #00ff88;
                border-radius: 5px;
                padding: 5px 10px;
                font-size: 11px;
            }

            QComboBox::drop-down {
                border: none;
                width: 20px;
            }

            QComboBox QAbstractItemView {
                background-color: #16213e;
                color: #e0e0e0;
                selection-background-color: #00ff88;
                selection-color: #1a1a2e;
            }

            QSpinBox {
                background-color: #0f3460;
                color: #e0e0e0;
                border: 1px solid #00ff88;
                border-radius: 5px;
                padding: 5px;
            }

            QCheckBox {
                color: #e0e0e0;
                spacing: 8px;
            }

            QCheckBox::indicator {
                width: 18px;
                height: 18px;
                border: 2px solid #00ff88;
                border-radius: 4px;
                background-color: #0f3460;
            }

            QCheckBox::indicator:checked {
                background-color: #00ff88;
            }

            QStatusBar {
                background-color: #0f3460;
                color: #00ff88;
                font-family: 'Consolas', 'Monaco', monospace;
                font-size: 11px;
            }

            QSplitter::handle {
                background-color: #0f3460;
                width: 2px;
            }
        """)

    def detect_cameras(self):
        """Detect available cameras."""
        self.camera_combo.clear()

        # Check first 5 camera indices
        for i in range(5):
            cap = cv2.VideoCapture(i)
            if cap.isOpened():
                ret, _ = cap.read()
                if ret:
                    self.camera_combo.addItem(f"Camera {i}", i)
                cap.release()

        if self.camera_combo.count() == 0:
            self.camera_combo.addItem("No cameras found", -1)
            if hasattr(self, 'status_bar'):
                self.status_bar.showMessage("No cameras detected. Please connect your microscope.")
        else:
            if hasattr(self, 'status_bar'):
                self.status_bar.showMessage(f"Found {self.camera_combo.count()} camera(s)")

    def toggle_camera(self):
        """Start or stop the camera."""
        if self.camera_thread is None or not self.camera_thread.isRunning():
            camera_index = self.camera_combo.currentData()
            if camera_index is None or camera_index < 0:
                self.status_bar.showMessage("No valid camera selected")
                return

            self.camera_thread = CameraThread(camera_index)
            self.camera_thread.frame_ready.connect(self.update_frame)
            self.camera_thread.error_occurred.connect(self.on_camera_error)
            self.camera_thread.start()

            self.btn_start.setText("STOP CAMERA")
            self.btn_start.setStyleSheet("background-color: #cc3333; border-color: #ff4444;")
            self.btn_capture.setEnabled(True)
            self.btn_record.setEnabled(True)
            self.status_bar.showMessage("Camera started")
        else:
            self.stop_camera()

    def stop_camera(self):
        """Stop the camera."""
        if self.is_recording:
            self.toggle_recording()

        if self.camera_thread:
            self.camera_thread.stop()
            self.camera_thread = None

        self.btn_start.setText("START CAMERA")
        self.btn_start.setStyleSheet("")
        self.btn_capture.setEnabled(False)
        self.btn_record.setEnabled(False)
        self.video_display.clear()
        self.video_display.setText("Camera Stopped")
        self.status_bar.showMessage("Camera stopped")

    def on_camera_error(self, error_msg):
        """Handle camera errors."""
        self.status_bar.showMessage(f"Error: {error_msg}")
        QMessageBox.warning(self, "Camera Error", error_msg)
        self.stop_camera()

    def update_frame(self, frame):
        """Update the video display with a new frame."""
        self.current_frame = frame.copy()
        self.frame_count += 1

        # Apply image adjustments
        processed = self.apply_adjustments(frame)

        # Apply zoom
        processed = self.apply_zoom(processed)

        # Draw overlays
        processed = self.draw_overlays(processed)

        # Convert to QImage and display
        height, width, channel = processed.shape
        bytes_per_line = 3 * width
        q_image = QImage(processed.data, width, height, bytes_per_line, QImage.Format.Format_RGB888)

        # Scale to fit display
        pixmap = QPixmap.fromImage(q_image)
        scaled = pixmap.scaled(
            self.video_display.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )
        self.video_display.setPixmap(scaled)

        # Update data panel
        self.timestamp_label.setText(datetime.now().strftime("%H:%M:%S.%f")[:-3])
        self.frame_label.setText(str(self.frame_count))

        # Update resolution label
        h, w = frame.shape[:2]
        self.resolution_label.setText(f"Resolution: {w}x{h}")

        # Record frame if recording
        if self.is_recording and self.video_writer:
            self.video_writer.write(cv2.cvtColor(frame, cv2.COLOR_RGB2BGR))

    def apply_adjustments(self, frame):
        """Apply brightness and contrast adjustments."""
        # Convert BGR to RGB
        frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

        # Apply brightness and contrast
        adjusted = cv2.convertScaleAbs(frame, alpha=self.contrast, beta=self.brightness)

        return adjusted

    def apply_zoom(self, frame):
        """Apply digital zoom to the frame."""
        if self.zoom_level == 1.0:
            return frame

        h, w = frame.shape[:2]

        # Calculate crop region
        new_w = int(w / self.zoom_level)
        new_h = int(h / self.zoom_level)

        x1 = (w - new_w) // 2
        y1 = (h - new_h) // 2

        # Crop and resize
        cropped = frame[y1:y1+new_h, x1:x1+new_w]
        zoomed = cv2.resize(cropped, (w, h), interpolation=cv2.INTER_LINEAR)

        return zoomed

    def draw_overlays(self, frame):
        """Draw measurement overlays on the frame."""
        h, w = frame.shape[:2]

        # Draw crosshair
        if self.measurement.crosshair_enabled:
            cx, cy = w // 2, h // 2
            color = (0, 255, 136)  # Green

            # Horizontal line
            cv2.line(frame, (0, cy), (w, cy), color, 1)
            # Vertical line
            cv2.line(frame, (cx, 0), (cx, h), color, 1)

            # Center circle
            cv2.circle(frame, (cx, cy), 20, color, 1)
            cv2.circle(frame, (cx, cy), 5, color, -1)

        # Draw grid
        if self.measurement.grid_enabled:
            color = (50, 100, 80)
            grid_size = 50

            for x in range(0, w, grid_size):
                cv2.line(frame, (x, 0), (x, h), color, 1)
            for y in range(0, h, grid_size):
                cv2.line(frame, (0, y), (w, y), color, 1)

        # Draw measurements
        for p1, p2 in self.measurement.measurements:
            cv2.line(frame, p1, p2, (255, 100, 100), 2)
            cv2.circle(frame, p1, 5, (255, 100, 100), -1)
            cv2.circle(frame, p2, 5, (255, 100, 100), -1)

            # Draw distance label
            dist = self.measurement.calculate_distance(p1, p2)
            mid_x = (p1[0] + p2[0]) // 2
            mid_y = (p1[1] + p2[1]) // 2
            label = f"{dist:.1f} {self.measurement.unit}"
            cv2.putText(frame, label, (mid_x + 10, mid_y - 10),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 100, 100), 2)

        # Draw pending point
        for point in self.measurement.points:
            cv2.circle(frame, point, 8, (255, 255, 0), 2)

        # Recording indicator
        if self.is_recording:
            cv2.circle(frame, (30, 30), 12, (255, 0, 0), -1)
            cv2.putText(frame, "REC", (50, 38), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 0, 0), 2)

        return frame

    def update_fps(self):
        """Update the FPS display."""
        self.fps_label.setText(f"FPS: {self.frame_count}")
        self.frame_count = 0

    def update_zoom(self, value):
        """Update zoom level."""
        self.zoom_level = value / 10.0
        self.zoom_value_label.setText(f"{self.zoom_level:.1f}x")
        self.zoom_label.setText(f"Zoom: {self.zoom_level:.1f}x")

    def update_brightness(self, value):
        """Update brightness."""
        self.brightness = value
        self.brightness_value_label.setText(str(value))

    def update_contrast(self, value):
        """Update contrast."""
        self.contrast = value / 10.0
        self.contrast_value_label.setText(f"{self.contrast:.1f}")

    def reset_adjustments(self):
        """Reset all image adjustments."""
        self.zoom_slider.setValue(10)
        self.brightness_slider.setValue(0)
        self.contrast_slider.setValue(10)

    def toggle_crosshair(self, state):
        """Toggle crosshair display."""
        self.measurement.crosshair_enabled = state == Qt.CheckState.Checked.value

    def toggle_grid(self, state):
        """Toggle grid display."""
        self.measurement.grid_enabled = state == Qt.CheckState.Checked.value

    def toggle_measure_mode(self, checked):
        """Toggle measurement mode."""
        self.video_display.measuring_mode = checked
        if checked:
            self.status_bar.showMessage("Measurement mode: Click two points to measure distance")
        else:
            self.status_bar.showMessage("Measurement mode disabled")
            self.measurement.points = []

    def on_video_clicked(self, pos):
        """Handle clicks on the video display for measurements."""
        if not self.video_display.measuring_mode:
            return

        # Convert display coordinates to frame coordinates
        pixmap = self.video_display.pixmap()
        if pixmap is None:
            return

        # Calculate offset for centered image
        label_w = self.video_display.width()
        label_h = self.video_display.height()
        pix_w = pixmap.width()
        pix_h = pixmap.height()

        offset_x = (label_w - pix_w) // 2
        offset_y = (label_h - pix_h) // 2

        # Adjust click position
        x = pos.x() - offset_x
        y = pos.y() - offset_y

        if 0 <= x < pix_w and 0 <= y < pix_h:
            # Scale to actual frame size
            if self.current_frame is not None:
                frame_h, frame_w = self.current_frame.shape[:2]
                scale_x = frame_w / pix_w
                scale_y = frame_h / pix_h

                frame_x = int(x * scale_x)
                frame_y = int(y * scale_y)

                self.measurement.add_point((frame_x, frame_y))

                if len(self.measurement.measurements) > 0:
                    last = self.measurement.measurements[-1]
                    dist = self.measurement.calculate_distance(last[0], last[1])
                    self.measurement_label.setText(f"{dist:.2f} {self.measurement.unit}")
                    self.status_bar.showMessage(f"Distance: {dist:.2f} {self.measurement.unit}")

    def clear_measurements(self):
        """Clear all measurements."""
        self.measurement.clear_measurements()
        self.measurement_label.setText("--")
        self.status_bar.showMessage("Measurements cleared")

    def update_scale(self, value):
        """Update the measurement scale."""
        self.measurement.scale_factor = value

    def capture_image(self):
        """Capture and save the current frame."""
        if self.current_frame is None:
            return

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = self.output_dir / f"capture_{timestamp}.png"

        # Apply adjustments before saving
        frame = self.apply_adjustments(self.current_frame)
        frame = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)

        cv2.imwrite(str(filename), frame)
        self.status_bar.showMessage(f"Image saved: {filename}")

    def toggle_recording(self):
        """Start or stop video recording."""
        if not self.is_recording:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = self.output_dir / f"video_{timestamp}.mp4"

            if self.current_frame is not None:
                h, w = self.current_frame.shape[:2]
                fourcc = cv2.VideoWriter_fourcc(*'mp4v')
                self.video_writer = cv2.VideoWriter(str(filename), fourcc, 30, (w, h))

                self.is_recording = True
                self.btn_record.setText("STOP RECORDING")
                self.btn_record.setStyleSheet("background-color: #00aa55; border-color: #00ff88;")
                self.status_bar.showMessage(f"Recording to: {filename}")
        else:
            self.is_recording = False
            if self.video_writer:
                self.video_writer.release()
                self.video_writer = None

            self.btn_record.setText("RECORD")
            self.btn_record.setStyleSheet("")
            self.status_bar.showMessage("Recording stopped")

    def select_output_dir(self):
        """Select output directory for captures."""
        dir_path = QFileDialog.getExistingDirectory(self, "Select Output Directory", str(self.output_dir))
        if dir_path:
            self.output_dir = Path(dir_path)
            self.output_path_label.setText(str(self.output_dir))

    def open_captures_folder(self):
        """Open the captures folder in the file manager."""
        import subprocess
        import platform

        if platform.system() == "Darwin":  # macOS
            subprocess.run(["open", str(self.output_dir)])
        elif platform.system() == "Windows":
            subprocess.run(["explorer", str(self.output_dir)])
        else:  # Linux
            subprocess.run(["xdg-open", str(self.output_dir)])

    def closeEvent(self, event):
        """Clean up when closing the application."""
        self.stop_camera()
        event.accept()


def main():
    """Main entry point."""
    app = QApplication(sys.argv)
    app.setStyle('Fusion')

    # Set application properties
    app.setApplicationName("USB Digital Microscope")
    app.setOrganizationName("Scientific Tools")

    window = MicroscopeApp()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
