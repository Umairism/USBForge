#!/usr/bin/env python3
"""
Test script to verify USBForge backend functionality
"""

import os
import sys
import tempfile

# Add parent directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from backend.usb_backend import USBBackend, USBBackendError
from backend.device_manager import DeviceManager
from backend.logger_config import setup_logging
import logging

def test_backend():
    print("🧪 Testing USBForge Backend")
    print("=" * 30)
    
    # Setup logging
    logger = setup_logging(logging.INFO)
    
    # Test 1: Create backend instance
    print("1. Creating USBBackend instance...")
    try:
        backend = USBBackend(dry_run=True, logger=logger)
        print("✅ USBBackend created successfully")
    except Exception as e:
        print(f"❌ Failed to create USBBackend: {e}")
        return False
    
    # Test 2: Check system requirements
    print("\n2. Checking system requirements...")
    try:
        all_found, missing = backend.check_system_requirements()
        if all_found:
            print("✅ All required tools found")
        else:
            print(f"⚠️  Missing tools: {', '.join(missing)}")
    except Exception as e:
        print(f"❌ Error checking requirements: {e}")
    
    # Test 3: Test device manager
    print("\n3. Testing device detection...")
    try:
        device_manager = DeviceManager(logger)
        devices = device_manager.get_usb_devices(include_mounted=True)
        print(f"✅ Found {len(devices)} USB devices")
        for device in devices:
            print(f"   - {device}")
    except Exception as e:
        print(f"❌ Error detecting devices: {e}")
    
    # Test 4: Test dry-run USB creation (mock)
    print("\n4. Testing dry-run USB creation...")
    
    # Create a temporary "ISO" file for testing
    with tempfile.NamedTemporaryFile(suffix='.iso', delete=False) as temp_iso:
        temp_iso.write(b"Mock ISO content for testing")
        temp_iso_path = temp_iso.name
    
    try:
        # Create a temporary image file as "device"
        with tempfile.NamedTemporaryFile(suffix='.img', delete=False) as temp_device:
            # Create 100MB sparse file
            temp_device.seek(100 * 1024 * 1024 - 1)
            temp_device.write(b'\0')
            temp_device_path = temp_device.name
        
        print(f"   Using mock ISO: {temp_iso_path}")
        print(f"   Using mock device: {temp_device_path}")
        
        # This should work in dry-run mode even without root
        success = backend.create_bootable_usb(
            iso_path=temp_iso_path,
            device=temp_device_path,
            boot_mode="uefi",
            filesystem="fat32",
            split_wim=False,
            no_wipe=True
        )
        
        if success:
            print("✅ Dry-run USB creation completed successfully!")
        else:
            print("❌ Dry-run USB creation failed")
            
    except Exception as e:
        print(f"❌ Error during dry-run: {e}")
    finally:
        # Clean up temp files
        try:
            os.unlink(temp_iso_path)
            os.unlink(temp_device_path)
        except:
            pass
    
    print("\n🎉 Backend test completed!")
    return True

if __name__ == '__main__':
    test_backend()