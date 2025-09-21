# USBForge Testing with QEMU

This document describes how to test USBForge-created USB drives using QEMU without needing physical hardware.

## Prerequisites

Install QEMU and OVMF (UEFI firmware):

```bash
# Ubuntu/Debian
sudo apt install qemu-system-x86 ovmf

# Fedora
sudo dnf install qemu-system-x86 edk2-ovmf

# Arch Linux  
sudo pacman -S qemu ovmf
```

## Testing Workflow

### 1. Create USB Image File

Instead of writing directly to a USB device, create an image file:

```bash
# Create a 8GB sparse image file
dd if=/dev/zero of=test_usb.img bs=1M count=0 seek=8192

# Use this image as the "device" with USBForge
sudo python cli/usbforge-cli.py --iso Windows11.iso --device /dev/loop0 --mode uefi --dry-run
```

### 2. Setup Loop Device (for testing)

```bash
# Create loop device pointing to image file
sudo losetup /dev/loop0 test_usb.img

# After testing, detach
sudo losetup -d /dev/loop0
```

### 3. Test Boot with QEMU

#### UEFI Boot Test
```bash
# Test UEFI boot
qemu-system-x86_64 \
    -m 2G \
    -bios /usr/share/ovmf/OVMF_CODE.fd \
    -drive file=test_usb.img,format=raw \
    -boot d
```

#### Legacy Boot Test  
```bash
# Test Legacy/BIOS boot
qemu-system-x86_64 \
    -m 2G \
    -drive file=test_usb.img,format=raw \
    -boot d
```

#### Advanced Testing Options
```bash
# Enable KVM acceleration (if available)
qemu-system-x86_64 \
    -m 2G \
    -enable-kvm \
    -bios /usr/share/ovmf/OVMF_CODE.fd \
    -drive file=test_usb.img,format=raw \
    -boot d \
    -netdev user,id=net0 \
    -device e1000,netdev=net0

# Test with VNC display (headless)
qemu-system-x86_64 \
    -m 2G \
    -bios /usr/share/ovmf/OVMF_CODE.fd \
    -drive file=test_usb.img,format=raw \
    -boot d \
    -vnc :1 \
    -daemonize
```

## Automated Testing Script

Create `tests/test_qemu_boot.py`:

```python
#!/usr/bin/env python3
import subprocess
import time
import os
import signal

def test_boot_qemu(image_path, boot_mode='uefi', timeout=60):
    """Test boot with QEMU and check if it starts successfully"""
    
    cmd = [
        'qemu-system-x86_64',
        '-m', '2G',
        '-drive', f'file={image_path},format=raw',
        '-boot', 'd',
        '-nographic',  # No GUI
        '-serial', 'stdio'
    ]
    
    if boot_mode == 'uefi':
        cmd.extend(['-bios', '/usr/share/ovmf/OVMF_CODE.fd'])
    
    print(f"Testing {boot_mode} boot with: {' '.join(cmd)}")
    
    try:
        process = subprocess.Popen(
            cmd, 
            stdout=subprocess.PIPE, 
            stderr=subprocess.PIPE,
            text=True
        )
        
        # Wait for boot or timeout
        start_time = time.time()
        while process.poll() is None:
            if time.time() - start_time > timeout:
                process.terminate()
                return False, "Boot timeout"
        
        # Check if QEMU started successfully
        stdout, stderr = process.communicate()
        
        if process.returncode == 0:
            return True, "Boot test completed"
        else:
            return False, f"QEMU failed: {stderr}"
            
    except Exception as e:
        return False, f"Test error: {e}"

if __name__ == '__main__':
    success, message = test_boot_qemu('test_usb.img', 'uefi')
    print(f"Result: {message}")
```

## Expected Results

### Successful Boot
- QEMU should start without errors
- You should see boot loader (GRUB or Windows Boot Manager)
- For Windows ISOs: Should reach Windows installer
- For Linux ISOs: Should reach live desktop or installer

### Common Issues
- **QEMU fails to start**: Check image file integrity
- **No bootloader found**: USB creation may have failed
- **Hangs at black screen**: Bootloader installed but not configured correctly
- **UEFI boot fails**: EFI partition missing or corrupt

## Integration with USBForge

Add QEMU testing to the main workflow:

```bash
# Create USB with QEMU test
python cli/usbforge-cli.py \
    --iso Ubuntu-22.04.iso \
    --device test_usb.img \  # Use image file instead of real device
    --mode uefi \
    --dry-run

# Test the result
python tests/test_qemu_boot.py test_usb.img uefi
```

This allows safe testing without risking real hardware or data.