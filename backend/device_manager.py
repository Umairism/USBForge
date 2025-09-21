"""
Device Manager - Safe USB device detection and enumeration
"""

import os
import json
import logging
import stat
from typing import List, Dict, Optional
from pathlib import Path

try:
    import pyudev
    PYUDEV_AVAILABLE = True
except ImportError:
    PYUDEV_AVAILABLE = False
    print("Warning: pyudev not available. Install with: pip install pyudev")

try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False
    print("Warning: psutil not available. Install with: pip install psutil")


class USBDevice:
    """Represents a USB storage device"""
    
    def __init__(self, device_path: str, model: str = "", size_bytes: int = 0, 
                 vendor: str = "", serial: str = "", is_removable: bool = True):
        self.device_path = device_path
        self.model = model.strip()
        self.size_bytes = size_bytes
        self.vendor = vendor.strip()
        self.serial = serial.strip()
        self.is_removable = is_removable
        self.is_mounted = False
        self.mount_points = []
        
    @property
    def size_human(self) -> str:
        """Human readable size (e.g. '8.0 GB')"""
        if self.size_bytes == 0:
            return "Unknown size"
        
        units = ['B', 'KB', 'MB', 'GB', 'TB']
        size = float(self.size_bytes)
        unit_index = 0
        
        while size >= 1024 and unit_index < len(units) - 1:
            size /= 1024
            unit_index += 1
        
        return f"{size:.1f} {units[unit_index]}"
    
    @property
    def display_name(self) -> str:
        """User-friendly display name"""
        parts = []
        if self.vendor:
            parts.append(self.vendor)
        if self.model:
            parts.append(self.model)
        if not parts:
            parts.append("Unknown Device")
        
        return " ".join(parts)
    
    def __str__(self) -> str:
        return f"{self.display_name} ({self.size_human}) - {self.device_path}"
    
    def to_dict(self) -> Dict:
        """Convert to dictionary for JSON serialization"""
        return {
            'device_path': self.device_path,
            'model': self.model,
            'size_bytes': self.size_bytes,
            'size_human': self.size_human,
            'vendor': self.vendor,
            'serial': self.serial,
            'is_removable': self.is_removable,
            'is_mounted': self.is_mounted,
            'mount_points': self.mount_points,
            'display_name': self.display_name
        }


class DeviceManager:
    """Manages USB device detection and safety checks"""
    
    def __init__(self, logger: Optional[logging.Logger] = None):
        self.logger = logger or logging.getLogger(__name__)
        
    def get_usb_devices(self, include_mounted: bool = False) -> List[USBDevice]:
        """
        Get list of USB storage devices
        
        Args:
            include_mounted: Whether to include mounted devices (default: False for safety)
        
        Returns:
            List of USBDevice objects
        """
        devices = []
        
        # Try pyudev first (most reliable)
        if PYUDEV_AVAILABLE:
            devices = self._get_devices_pyudev()
        
        # Fallback to parsing /sys manually
        if not devices:
            devices = self._get_devices_sys()
        
        # Filter out mounted devices if requested
        if not include_mounted:
            devices = [d for d in devices if not d.is_mounted]
        
        # Update mount information
        for device in devices:
            self._update_mount_info(device)
        
        self.logger.info(f"Found {len(devices)} USB storage devices")
        return devices
    
    def _get_devices_pyudev(self) -> List[USBDevice]:
        """Get devices using pyudev (preferred method)"""
        devices = []
        
        try:
            context = pyudev.Context()
            
            # Find all block devices
            for device in context.list_devices(subsystem='block', DEVTYPE='disk'):
                # Check if it's a USB device
                if self._is_usb_device(device):
                    usb_dev = self._create_device_from_pyudev(device)
                    if usb_dev:
                        devices.append(usb_dev)
                        
        except Exception as e:
            self.logger.error(f"Error using pyudev: {e}")
            
        return devices
    
    def _get_devices_sys(self) -> List[USBDevice]:
        """Fallback method using /sys filesystem"""
        devices = []
        
        try:
            # Look for block devices in /sys/block/
            for device_name in os.listdir('/sys/block'):
                if device_name.startswith(('sd', 'nvme', 'mmcblk')):
                    device_path = f"/dev/{device_name}"
                    sys_path = f"/sys/block/{device_name}"
                    
                    # Check if removable
                    removable_path = os.path.join(sys_path, 'removable')
                    if os.path.exists(removable_path):
                        with open(removable_path, 'r') as f:
                            is_removable = f.read().strip() == '1'
                        
                        if is_removable:
                            usb_dev = self._create_device_from_sys(device_path, sys_path)
                            if usb_dev:
                                devices.append(usb_dev)
                                
        except Exception as e:
            self.logger.error(f"Error parsing /sys: {e}")
            
        return devices
    
    def _is_usb_device(self, device) -> bool:
        """Check if pyudev device is USB"""
        try:
            # Walk up the device tree to find USB subsystem
            parent = device.parent
            while parent:
                if parent.subsystem == 'usb':
                    return True
                parent = parent.parent
            return False
        except:
            return False
    
    def _create_device_from_pyudev(self, device) -> Optional[USBDevice]:
        """Create USBDevice from pyudev device"""
        try:
            device_path = device.device_node
            if not device_path:
                return None
                
            # Get device properties
            model = device.get('ID_MODEL', '')
            vendor = device.get('ID_VENDOR', '')
            serial = device.get('ID_SERIAL_SHORT', '')
            
            # Get size
            size_bytes = 0
            size_path = os.path.join(device.sys_path, 'size')
            if os.path.exists(size_path):
                with open(size_path, 'r') as f:
                    # Size is in 512-byte sectors
                    sectors = int(f.read().strip())
                    size_bytes = sectors * 512
            
            return USBDevice(
                device_path=device_path,
                model=model.replace('_', ' '),
                vendor=vendor.replace('_', ' '),
                serial=serial,
                size_bytes=size_bytes,
                is_removable=True
            )
            
        except Exception as e:
            self.logger.error(f"Error creating device from pyudev: {e}")
            return None
    
    def _create_device_from_sys(self, device_path: str, sys_path: str) -> Optional[USBDevice]:
        """Create USBDevice from /sys filesystem"""
        try:
            # Get size
            size_bytes = 0
            size_path = os.path.join(sys_path, 'size')
            if os.path.exists(size_path):
                with open(size_path, 'r') as f:
                    sectors = int(f.read().strip())
                    size_bytes = sectors * 512
            
            # Try to get model/vendor info
            model = ""
            vendor = ""
            
            # Look for device info in parent directories
            device_dir = sys_path
            while device_dir != '/sys':
                model_path = os.path.join(device_dir, 'device', 'model')
                vendor_path = os.path.join(device_dir, 'device', 'vendor')
                
                if os.path.exists(model_path):
                    with open(model_path, 'r') as f:
                        model = f.read().strip()
                
                if os.path.exists(vendor_path):
                    with open(vendor_path, 'r') as f:
                        vendor = f.read().strip()
                
                if model or vendor:
                    break
                    
                device_dir = os.path.dirname(device_dir)
            
            return USBDevice(
                device_path=device_path,
                model=model,
                vendor=vendor,
                size_bytes=size_bytes,
                is_removable=True
            )
            
        except Exception as e:
            self.logger.error(f"Error creating device from sys: {e}")
            return None
    
    def _update_mount_info(self, device: USBDevice):
        """Update mount information for device"""
        try:
            device.mount_points = []
            device.is_mounted = False
            
            # Check /proc/mounts
            with open('/proc/mounts', 'r') as f:
                for line in f:
                    parts = line.split()
                    if len(parts) >= 2:
                        mount_device = parts[0]
                        mount_point = parts[1]
                        
                        # Check if this mount belongs to our device
                        if mount_device.startswith(device.device_path):
                            device.mount_points.append(mount_point)
                            device.is_mounted = True
                            
        except Exception as e:
            self.logger.warning(f"Could not check mount info for {device.device_path}: {e}")
    
    def is_device_safe_to_use(self, device_path: str) -> tuple[bool, str]:
        """
        Check if device is safe to use (not system disk, not mounted, etc.)
        
        Returns:
            (is_safe, reason)
        """
        
        # Check if device exists
        if not os.path.exists(device_path):
            return False, f"Device {device_path} does not exist"
        
        # Check if it's a block device
        try:
            device_stat = os.stat(device_path)
            if not stat.S_ISBLK(device_stat.st_mode):
                return False, f"{device_path} is not a block device"
        except OSError:
            return False, f"Cannot access {device_path}"
        
        # Check if it's mounted
        try:
            with open('/proc/mounts', 'r') as f:
                mounts = f.read()
                if device_path in mounts:
                    return False, f"Device {device_path} is currently mounted"
        except:
            pass
        
        # Check if it's the system disk (basic check)
        if device_path in ['/dev/sda', '/dev/nvme0n1']:
            return False, f"Device {device_path} appears to be system disk (unsafe)"
        
        # Check size - reject very small devices (< 100MB) and very large (> 2TB)
        try:
            device_name = os.path.basename(device_path)
            size_path = f"/sys/block/{device_name}/size"
            if os.path.exists(size_path):
                with open(size_path, 'r') as f:
                    sectors = int(f.read().strip())
                    size_bytes = sectors * 512
                    
                    if size_bytes < 100 * 1024 * 1024:  # 100MB
                        return False, "Device too small (< 100MB)"
                    
                    if size_bytes > 2 * 1024 * 1024 * 1024 * 1024:  # 2TB
                        return False, "Device too large (> 2TB, might be system disk)"
        except:
            pass
        
        return True, "Device appears safe to use"
    
    def get_device_info(self, device_path: str) -> Optional[USBDevice]:
        """Get detailed information about a specific device"""
        devices = self.get_usb_devices(include_mounted=True)
        
        for device in devices:
            if device.device_path == device_path:
                return device
        
        return None