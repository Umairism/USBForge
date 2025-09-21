"""
USBForge Backend Package

Core functionality for creating bootable USB drives on Linux systems.
"""

from .device_manager import DeviceManager, USBDevice
from .logger_config import setup_logging, get_logger, ProgressLogger, SafetyLogger
from .usb_backend import USBBackend, USBBackendError

__all__ = [
    'DeviceManager',
    'USBDevice', 
    'USBBackend',
    'USBBackendError',
    'setup_logging',
    'get_logger',
    'ProgressLogger',
    'SafetyLogger'
]

__version__ = '0.1.0'