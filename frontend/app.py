#!/usr/bin/env python3
"""
USBForge GUI - PyQt5 interface for creating bootable USB drives
"""

import sys
import os
import logging
from pathlib import Path
from typing import List, Optional

# Add parent directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

try:
    from PyQt5.QtWidgets import (
        QApplication, QMainWindow, QVBoxLayout, QHBoxLayout, QWidget,
        QLabel, QPushButton, QComboBox, QProgressBar, QTextEdit,
        QFileDialog, QMessageBox, QGroupBox, QRadioButton, QCheckBox,
        QListWidget, QListWidgetItem, QSplitter
    )
    from PyQt5.QtCore import Qt, QThread, pyqtSignal, QTimer
    from PyQt5.QtGui import QIcon, QFont, QPixmap
    PYQT5_AVAILABLE = True
except ImportError:
    print("PyQt5 not available. Install with: pip install PyQt5")
    PYQT5_AVAILABLE = False
    sys.exit(1)

try:
    from backend.device_manager import DeviceManager, USBDevice
    from backend.logger_config import setup_logging, get_logger, ProgressLogger
    from backend.usb_backend import USBBackend, USBBackendError
    BACKEND_AVAILABLE = True
except ImportError:
    print("Backend modules not found. Running in mock mode.")
    DeviceManager = None
    USBDevice = None
    USBBackend = None
    USBBackendError = None
    setup_logging = None
    get_logger = None
    ProgressLogger = None
    BACKEND_AVAILABLE = False


class USBCreationWorker(QThread):
    """Worker thread for USB creation to avoid blocking the GUI"""
    
    progress_update = pyqtSignal(int, str)  # progress percentage, message
    operation_complete = pyqtSignal(bool, str)  # success, message
    log_message = pyqtSignal(str, int)  # message, level (logging.INFO, etc.)
    
    def __init__(self, iso_path: str, device_path: str, boot_mode: str, 
                 filesystem: str, split_wim: bool, dry_run: bool):
        super().__init__()
        self.iso_path = iso_path
        self.device_path = device_path
        self.boot_mode = boot_mode
        self.filesystem = filesystem
        self.split_wim = split_wim
        self.dry_run = dry_run
        self.logger = get_logger('worker') if get_logger else logging.getLogger()
        
    def run(self):
        """Run the USB creation operation"""
        try:
            if BACKEND_AVAILABLE and USBBackend:
                # Use real backend
                self.real_usb_creation()
            else:
                # Fallback to mock
                self.mock_usb_creation()
        except Exception as e:
            self.operation_complete.emit(False, f"Error: {str(e)}")
    
    def real_usb_creation(self):
        """Real USB creation using backend"""
        try:
            # Create backend instance
            backend = USBBackend(dry_run=self.dry_run, logger=self.logger)
            
            # Set up progress callback
            original_progress_logger = backend.progress_logger
            
            class GUIProgressLogger:
                def __init__(self, worker, total_steps=8):
                    self.worker = worker
                    self.total_steps = total_steps
                    self.current_step = 0
                
                def step(self, message: str, increment: int = 1):
                    self.current_step += increment
                    percentage = min(100, int((self.current_step / self.total_steps) * 100))
                    self.worker.progress_update.emit(percentage, message)
                    self.worker.log_message.emit(f"Step {self.current_step}: {message}", logging.INFO)
                
                def finish(self, message: str = "Operation completed"):
                    self.current_step = self.total_steps
                    self.worker.progress_update.emit(100, message)
                    self.worker.log_message.emit(message, logging.INFO)
            
            # Replace progress logger
            backend.progress_logger = GUIProgressLogger(self)
            
            # Run the actual USB creation
            success = backend.create_bootable_usb(
                iso_path=self.iso_path,
                device=self.device_path,
                boot_mode=self.boot_mode,
                filesystem=self.filesystem,
                split_wim=self.split_wim,
                no_wipe=False
            )
            
            if success:
                if self.dry_run:
                    self.operation_complete.emit(True, "Dry run completed successfully!")
                else:
                    self.operation_complete.emit(True, "USB creation completed successfully!")
            else:
                self.operation_complete.emit(False, "USB creation failed!")
                
        except USBBackendError as e:
            self.operation_complete.emit(False, f"Backend error: {str(e)}")
        except Exception as e:
            self.operation_complete.emit(False, f"Unexpected error: {str(e)}")
    
    def mock_usb_creation(self):
        """Mock USB creation process"""
        steps = [
            "Validating ISO file",
            "Checking device safety",
            "Creating partition table",
            "Formatting filesystem",
            "Mounting device",
            "Copying files",
            "Installing bootloader",
            "Syncing and unmounting"
        ]
        
        for i, step in enumerate(steps):
            if self.isInterruptionRequested():
                self.operation_complete.emit(False, "Operation cancelled by user")
                return
                
            progress = int((i + 1) / len(steps) * 100)
            self.progress_update.emit(progress, step)
            self.log_message.emit(f"Step {i+1}: {step}", logging.INFO)
            
            # Simulate work
            self.msleep(1000)  # 1 second per step
        
        if self.dry_run:
            self.operation_complete.emit(True, "Dry run completed successfully!")
        else:
            self.operation_complete.emit(True, "USB creation completed successfully!")


class DeviceListWidget(QListWidget):
    """Custom list widget for USB devices"""
    
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(150)
        
    def add_device(self, device):
        """Add a device to the list"""
        item = QListWidgetItem()
        
        # Create display text
        text = f"{device.display_name}\n"
        text += f"  Size: {device.size_human}\n"
        text += f"  Path: {device.device_path}\n"
        
        if device.is_mounted:
            text += f"  Status: MOUNTED ({', '.join(device.mount_points)})"
            item.setForeground(Qt.red)
        else:
            text += "  Status: Available"
            item.setForeground(Qt.black)
        
        item.setText(text)
        item.setData(Qt.UserRole, device)
        self.addItem(item)
    
    def get_selected_device(self):
        """Get the currently selected device"""
        current_item = self.currentItem()
        if current_item:
            return current_item.data(Qt.UserRole)
        return None


class USBForgeMainWindow(QMainWindow):
    """Main application window"""
    
    def __init__(self):
        super().__init__()
        self.logger = get_logger('gui') if get_logger else logging.getLogger()
        self.device_manager = DeviceManager(self.logger) if DeviceManager else None
        self.worker_thread = None
        
        self.init_ui()
        self.refresh_devices()
        
        # Auto-refresh devices every 5 seconds
        self.refresh_timer = QTimer()
        self.refresh_timer.timeout.connect(self.refresh_devices)
        self.refresh_timer.start(5000)
    
    def init_ui(self):
        """Initialize the user interface"""
        self.setWindowTitle("USBForge - Bootable USB Creator")
        self.setGeometry(100, 100, 800, 600)
        
        # Central widget
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # Main layout
        main_layout = QVBoxLayout(central_widget)
        
        # Title
        title_label = QLabel("USBForge - Create Bootable USB Drives")
        title_font = QFont()
        title_font.setPointSize(16)
        title_font.setBold(True)
        title_label.setFont(title_font)
        title_label.setAlignment(Qt.AlignCenter)
        main_layout.addWidget(title_label)
        
        # Create splitter for main content
        splitter = QSplitter(Qt.Vertical)
        main_layout.addWidget(splitter)
        
        # Top section - Configuration
        config_widget = self.create_config_section()
        splitter.addWidget(config_widget)
        
        # Bottom section - Progress and logs
        output_widget = self.create_output_section()
        splitter.addWidget(output_widget)
        
        # Set splitter proportions
        splitter.setSizes([400, 200])
        
        # Status bar
        self.statusBar().showMessage("Ready")
        
    def create_config_section(self) -> QWidget:
        """Create the configuration section"""
        widget = QWidget()
        layout = QHBoxLayout(widget)
        
        # Left side - ISO and settings
        left_layout = QVBoxLayout()
        
        # ISO selection
        iso_group = QGroupBox("ISO File")
        iso_layout = QVBoxLayout(iso_group)
        
        self.iso_path_label = QLabel("No ISO selected")
        self.iso_path_label.setWordWrap(True)
        iso_layout.addWidget(self.iso_path_label)
        
        self.browse_iso_btn = QPushButton("Browse for ISO...")
        self.browse_iso_btn.clicked.connect(self.browse_iso)
        iso_layout.addWidget(self.browse_iso_btn)
        
        left_layout.addWidget(iso_group)
        
        # Boot mode selection
        mode_group = QGroupBox("Boot Mode")
        mode_layout = QVBoxLayout(mode_group)
        
        self.uefi_radio = QRadioButton("UEFI")
        self.uefi_radio.setChecked(True)
        mode_layout.addWidget(self.uefi_radio)
        
        self.legacy_radio = QRadioButton("Legacy (BIOS)")
        mode_layout.addWidget(self.legacy_radio)
        
        self.hybrid_radio = QRadioButton("UEFI + Legacy")
        mode_layout.addWidget(self.hybrid_radio)
        
        left_layout.addWidget(mode_group)
        
        # Filesystem selection
        fs_group = QGroupBox("Filesystem")
        fs_layout = QVBoxLayout(fs_group)
        
        self.fs_combo = QComboBox()
        self.fs_combo.addItems(["FAT32", "NTFS"])
        fs_layout.addWidget(self.fs_combo)
        
        self.split_wim_check = QCheckBox("Split WIM files for FAT32 compatibility")
        fs_layout.addWidget(self.split_wim_check)
        
        left_layout.addWidget(fs_group)
        
        # Options
        options_group = QGroupBox("Options")
        options_layout = QVBoxLayout(options_group)
        
        self.dry_run_check = QCheckBox("Dry run (don't make changes)")
        self.dry_run_check.setChecked(True)
        options_layout.addWidget(self.dry_run_check)
        
        left_layout.addWidget(options_group)
        
        layout.addLayout(left_layout)
        
        # Right side - Device selection
        right_layout = QVBoxLayout()
        
        # Device list
        device_group = QGroupBox("USB Devices")
        device_layout = QVBoxLayout(device_group)
        
        self.device_list = DeviceListWidget()
        device_layout.addWidget(self.device_list)
        
        device_buttons_layout = QHBoxLayout()
        
        self.refresh_devices_btn = QPushButton("Refresh")
        self.refresh_devices_btn.clicked.connect(self.refresh_devices)
        device_buttons_layout.addWidget(self.refresh_devices_btn)
        
        device_buttons_layout.addStretch()
        device_layout.addLayout(device_buttons_layout)
        
        right_layout.addWidget(device_group)
        
        # Action buttons
        action_layout = QHBoxLayout()
        
        self.create_usb_btn = QPushButton("Create USB")
        self.create_usb_btn.setStyleSheet("QPushButton { background-color: #4CAF50; color: white; font-weight: bold; }")
        self.create_usb_btn.clicked.connect(self.create_usb)
        action_layout.addWidget(self.create_usb_btn)
        
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.clicked.connect(self.cancel_operation)
        action_layout.addWidget(self.cancel_btn)
        
        right_layout.addLayout(action_layout)
        
        layout.addLayout(right_layout)
        
        return widget
    
    def create_output_section(self) -> QWidget:
        """Create the output section with progress and logs"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)
        
        self.progress_label = QLabel("")
        self.progress_label.setVisible(False)
        layout.addWidget(self.progress_label)
        
        # Log output
        log_group = QGroupBox("Log Output")
        log_layout = QVBoxLayout(log_group)
        
        self.log_text = QTextEdit()
        self.log_text.setMinimumHeight(150)
        self.log_text.setReadOnly(True)
        self.log_text.setFont(QFont("Courier", 9))
        log_layout.addWidget(self.log_text)
        
        layout.addWidget(log_group)
        
        return widget
    
    def browse_iso(self):
        """Open file dialog to select ISO"""
        file_path, _ = QFileDialog.getOpenFileName(
            self, 
            "Select ISO File", 
            "", 
            "ISO Files (*.iso);;IMG Files (*.img);;All Files (*)"
        )
        
        if file_path:
            self.iso_path_label.setText(file_path)
            self.log_message(f"Selected ISO: {file_path}")
    
    def refresh_devices(self):
        """Refresh the list of USB devices"""
        if not self.device_manager:
            self.log_message("Device manager not available (mock mode)")
            return
            
        try:
            # Remember currently selected device
            selected_device_path = None
            selected_device = self.device_list.get_selected_device()
            if selected_device:
                selected_device_path = selected_device.device_path
            
            self.device_list.clear()
            devices = self.device_manager.get_usb_devices(include_mounted=True)
            
            if not devices:
                item = QListWidgetItem("No USB devices found")
                item.setForeground(Qt.gray)
                self.device_list.addItem(item)
            else:
                for device in devices:
                    self.device_list.add_device(device)
                
                # Restore selection if the device is still present
                if selected_device_path:
                    for i in range(self.device_list.count()):
                        item = self.device_list.item(i)
                        if item and item.data(Qt.UserRole):
                            device = item.data(Qt.UserRole)
                            if hasattr(device, 'device_path') and device.device_path == selected_device_path:
                                self.device_list.setCurrentItem(item)
                                break
            
            self.log_message(f"Found {len(devices)} USB devices")
            
        except Exception as e:
            self.log_message(f"Error refreshing devices: {e}", logging.ERROR)
    
    def create_usb(self):
        """Start USB creation process"""
        # Validate inputs
        if self.iso_path_label.text() == "No ISO selected":
            QMessageBox.warning(self, "Warning", "Please select an ISO file first.")
            return
        
        selected_device = self.device_list.get_selected_device()
        if not selected_device:
            QMessageBox.warning(self, "Warning", "Please select a USB device.")
            return
        
        if selected_device.is_mounted:
            reply = QMessageBox.question(
                self, "Warning", 
                f"Device {selected_device.device_path} is currently mounted.\n"
                "This operation may fail. Continue anyway?",
                QMessageBox.Yes | QMessageBox.No
            )
            if reply != QMessageBox.Yes:
                return
        
        # Check if running as root for real operations
        dry_run = self.dry_run_check.isChecked()
        if not dry_run and os.geteuid() != 0:
            reply = QMessageBox.critical(
                self, "Root Permission Required",
                f"⚠️ ROOT PERMISSION REQUIRED ⚠️\n\n"
                f"Real USB creation requires root privileges.\n\n"
                f"Options:\n"
                f"1. Enable 'Dry run' mode to test safely\n"
                f"2. Run USBForge with: sudo python3 frontend/app.py\n\n"
                f"Would you like to enable dry-run mode instead?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.Yes
            )
            if reply == QMessageBox.Yes:
                self.dry_run_check.setChecked(True)
                dry_run = True
            else:
                return
        
        # Safety confirmation for real operations
        if not dry_run:
            reply = QMessageBox.warning(
                self, "DESTRUCTIVE OPERATION",
                f"⚠️ WARNING ⚠️\n\n"
                f"This will COMPLETELY ERASE:\n"
                f"{selected_device.display_name}\n"
                f"({selected_device.device_path})\n\n"
                f"ALL DATA will be PERMANENTLY LOST!\n\n"
                f"Are you absolutely sure?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No
            )
            if reply != QMessageBox.Yes:
                return
        
        # Get settings
        boot_mode = "uefi"
        if self.legacy_radio.isChecked():
            boot_mode = "legacy"
        elif self.hybrid_radio.isChecked():
            boot_mode = "uefi+legacy"
        
        filesystem = self.fs_combo.currentText().lower()
        split_wim = self.split_wim_check.isChecked()
        dry_run = self.dry_run_check.isChecked()
        
        # Start worker thread
        self.worker_thread = USBCreationWorker(
            self.iso_path_label.text(),
            selected_device.device_path,
            boot_mode,
            filesystem,
            split_wim,
            dry_run
        )
        
        self.worker_thread.progress_update.connect(self.update_progress)
        self.worker_thread.operation_complete.connect(self.operation_complete)
        self.worker_thread.log_message.connect(self.log_message)
        
        # Update UI for operation in progress
        self.create_usb_btn.setEnabled(False)
        self.cancel_btn.setEnabled(True)
        self.progress_bar.setVisible(True)
        self.progress_label.setVisible(True)
        self.progress_bar.setValue(0)
        
        # Stop device refresh during operation to avoid interference
        self.refresh_timer.stop()
        
        self.log_message("Starting USB creation...")
        self.worker_thread.start()
    
    def cancel_operation(self):
        """Cancel the current operation"""
        if self.worker_thread and self.worker_thread.isRunning():
            self.worker_thread.requestInterruption()
            self.log_message("Cancelling operation...")
    
    def update_progress(self, percentage: int, message: str):
        """Update progress bar and message"""
        self.progress_bar.setValue(percentage)
        self.progress_label.setText(message)
        self.statusBar().showMessage(f"{percentage}% - {message}")
    
    def operation_complete(self, success: bool, message: str):
        """Handle operation completion"""
        # Reset UI
        self.create_usb_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)
        self.progress_bar.setVisible(False)
        self.progress_label.setVisible(False)
        
        # Restart device refresh timer
        self.refresh_timer.start(5000)
        
        if success:
            self.statusBar().showMessage("Operation completed successfully")
            QMessageBox.information(self, "Success", message)
            self.log_message(f"SUCCESS: {message}")
        else:
            self.statusBar().showMessage("Operation failed")
            QMessageBox.critical(self, "Error", message)
            self.log_message(f"ERROR: {message}", logging.ERROR)
        
        # Force refresh devices after operation
        self.refresh_devices()
        
        # Clean up worker thread
        if self.worker_thread:
            self.worker_thread.deleteLater()
            self.worker_thread = None
    
    def log_message(self, message: str, level: int = logging.INFO):
        """Add message to log output"""
        level_names = {
            logging.DEBUG: "DEBUG",
            logging.INFO: "INFO",
            logging.WARNING: "WARN",
            logging.ERROR: "ERROR",
            logging.CRITICAL: "CRIT"
        }
        
        level_name = level_names.get(level, "INFO")
        timestamp = __import__('datetime').datetime.now().strftime("%H:%M:%S")
        formatted_message = f"[{timestamp}] {level_name}: {message}"
        
        self.log_text.append(formatted_message)
        
        # Auto-scroll to bottom
        cursor = self.log_text.textCursor()
        cursor.movePosition(cursor.End)
        self.log_text.setTextCursor(cursor)
        
        # Also log to logger if available
        if self.logger:
            self.logger.log(level, message)


def main():
    """Main application entry point"""
    app = QApplication(sys.argv)
    
    # Setup logging
    if setup_logging:
        logger = setup_logging(logging.INFO)
        logger.info("USBForge GUI starting...")
    
    # Check if running as root (warn user)
    if os.geteuid() == 0:
        reply = QMessageBox.warning(
            None, "Running as Root",
            "⚠️ WARNING ⚠️\n\n"
            "You are running USBForge as root!\n"
            "This is potentially dangerous.\n\n"
            "For safety, consider running the GUI as a regular user\n"
            "and using polkit for privileged operations.\n\n"
            "Continue anyway?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        if reply != QMessageBox.Yes:
            sys.exit(0)
    
    # Create and show main window
    window = USBForgeMainWindow()
    window.show()
    
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()