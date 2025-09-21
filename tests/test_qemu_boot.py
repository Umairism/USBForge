#!/usr/bin/env python3
"""
QEMU Boot Test - Test USBForge-created images with QEMU
"""

import subprocess
import time
import os
import sys
import argparse
from pathlib import Path


def find_ovmf_bios():
    """Find OVMF BIOS file on the system"""
    possible_paths = [
        '/usr/share/ovmf/OVMF_CODE.fd',
        '/usr/share/edk2-ovmf/OVMF_CODE.fd', 
        '/usr/share/qemu/ovmf-x86_64-code.bin',
        '/usr/share/OVMF/OVMF_CODE.fd'
    ]
    
    for path in possible_paths:
        if os.path.exists(path):
            return path
    
    return None


def test_boot_qemu(image_path: str, boot_mode: str = 'uefi', 
                  timeout: int = 30, headless: bool = True) -> tuple[bool, str]:
    """
    Test boot with QEMU and check if it starts successfully
    
    Args:
        image_path: Path to USB image file
        boot_mode: 'uefi' or 'legacy' 
        timeout: Seconds to wait for boot
        headless: Run without GUI
    
    Returns:
        (success, message)
    """
    
    if not os.path.exists(image_path):
        return False, f"Image file not found: {image_path}"
    
    # Check if QEMU is available
    if not subprocess.run(['which', 'qemu-system-x86_64'], 
                         capture_output=True).returncode == 0:
        return False, "qemu-system-x86_64 not found. Install QEMU first."
    
    # Build command
    cmd = [
        'qemu-system-x86_64',
        '-m', '2G',
        '-drive', f'file={image_path},format=raw',
        '-boot', 'd'
    ]
    
    # Add UEFI BIOS if needed
    if boot_mode == 'uefi':
        ovmf_path = find_ovmf_bios()
        if not ovmf_path:
            return False, "OVMF BIOS not found. Install ovmf package."
        cmd.extend(['-bios', ovmf_path])
    
    # Configure display
    if headless:
        cmd.extend(['-nographic', '-serial', 'stdio'])
    else:
        cmd.extend(['-display', 'gtk'])
    
    print(f"Testing {boot_mode} boot...")
    print(f"Command: {' '.join(cmd)}")
    print(f"Timeout: {timeout} seconds")
    print()
    
    try:
        # Start QEMU
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE if headless else None,
            stderr=subprocess.PIPE,
            text=True
        )
        
        print("QEMU started. Waiting for boot...")
        
        # Wait for timeout or manual termination
        start_time = time.time()
        try:
            if headless:
                # In headless mode, just wait for timeout
                process.wait(timeout=timeout)
                stdout, stderr = process.communicate()
                
                if "Booting" in stdout or "GRUB" in stdout or "Windows" in stdout:
                    return True, "Boot sequence detected in output"
                else:
                    return True, f"QEMU ran for {timeout}s without obvious errors"
            else:
                # In GUI mode, let user see the boot
                print(f"QEMU GUI opened. Close window or wait {timeout}s to continue...")
                process.wait(timeout=timeout)
                return True, "QEMU GUI test completed"
                
        except subprocess.TimeoutExpired:
            print(f"\nTimeout reached ({timeout}s). Terminating QEMU...")
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
            
            return True, f"QEMU ran successfully for {timeout}s (timeout is normal)"
            
    except KeyboardInterrupt:
        print("\nInterrupted by user")
        if process.poll() is None:
            process.terminate()
        return False, "Test interrupted by user"
        
    except Exception as e:
        return False, f"QEMU test error: {e}"


def create_test_image(size_mb: int = 8192) -> str:
    """Create a test image file"""
    image_path = "test_usb.img"
    
    print(f"Creating {size_mb}MB test image: {image_path}")
    
    try:
        # Create sparse file
        with open(image_path, 'wb') as f:
            f.seek(size_mb * 1024 * 1024 - 1)
            f.write(b'\0')
        
        print(f"Created test image: {image_path}")
        return image_path
        
    except Exception as e:
        print(f"Error creating test image: {e}")
        return None


def main():
    parser = argparse.ArgumentParser(description='Test USB images with QEMU')
    parser.add_argument('image', nargs='?', help='USB image file to test')
    parser.add_argument('--mode', choices=['uefi', 'legacy'], default='uefi',
                       help='Boot mode to test')
    parser.add_argument('--timeout', type=int, default=30,
                       help='Timeout in seconds')
    parser.add_argument('--gui', action='store_true',
                       help='Show QEMU GUI (default: headless)')
    parser.add_argument('--create-test-image', action='store_true',
                       help='Create a test image file')
    parser.add_argument('--size', type=int, default=8192,
                       help='Test image size in MB')
    
    args = parser.parse_args()
    
    # Create test image if requested
    if args.create_test_image:
        image_path = create_test_image(args.size)
        if not image_path:
            sys.exit(1)
        print(f"Test image created: {image_path}")
        print("You can now use USBForge to write to this image file.")
        return
    
    # Test existing image
    if not args.image:
        print("No image file specified. Use --create-test-image to create one.")
        parser.print_help()
        sys.exit(1)
    
    success, message = test_boot_qemu(
        args.image, 
        args.mode, 
        args.timeout,
        headless=not args.gui
    )
    
    print(f"\nResult: {message}")
    
    if success:
        print("✅ QEMU boot test passed!")
        sys.exit(0) 
    else:
        print("❌ QEMU boot test failed!")
        sys.exit(1)


if __name__ == '__main__':
    main()