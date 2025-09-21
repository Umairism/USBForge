# USBForge - Quick Start Guide

## 🎉 Congratulations! USBForge is Ready!

You've successfully built **USBForge**, a Rufus-style USB bootable drive creator for Linux. Here's what you've created:

## 📁 Project Structure
```
usbforge/
├── 📄 Readme.md              # Main project documentation
├── 📄 requirements.txt       # Python dependencies  
├── 📄 setup.py              # Python package setup
├── 🔧 setup_dev.sh          # Development setup script
├── 
├── 🖥️  frontend/
│   └── app.py               # PyQt5 GUI application
├── 
├── ⚙️  backend/
│   ├── __init__.py          # Package init
│   ├── device_manager.py    # USB device detection & safety
│   ├── usb_backend.py       # Core USB creation operations  
│   └── logger_config.py     # Centralized logging
├── 
├── 💻 cli/
│   └── usbforge-cli.py      # Command-line interface
├── 
├── 🧪 tests/
│   └── test_qemu_boot.py    # QEMU testing tools
└── 
└── 📚 docs/
    └── qemu_testing.md      # Testing documentation
```

## 🚀 How to Use

### Option 1: Quick Setup (Automatic)
```bash
# Run the setup script (installs dependencies)
./setup_dev.sh
```

### Option 2: Manual Setup
```bash
# Create virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install Python dependencies
pip install -r requirements.txt

# Install system packages (example for Ubuntu/Debian):
sudo apt install python3-pyqt5 parted gdisk dosfstools ntfs-3g wimlib-imagex rsync qemu-system-x86 ovmf
```

### Running USBForge

#### 🖥️ GUI Version
```bash
# Activate environment
source .venv/bin/activate

# Run GUI (needs root for device access)
sudo python frontend/app.py
```

#### 💻 CLI Version  
```bash
# Show help
python cli/usbforge-cli.py --help

# Dry run example (safe)
python cli/usbforge-cli.py --iso Windows11.iso --device /dev/sdb --mode uefi --dry-run

# Real run (DANGEROUS - will erase device!)
sudo python cli/usbforge-cli.py --iso Windows11.iso --device /dev/sdb --mode uefi
```

## 🧪 Testing with QEMU

```bash
# Create test image
python tests/test_qemu_boot.py --create-test-image

# Use image as target device  
python cli/usbforge-cli.py --iso Ubuntu.iso --device test_usb.img --mode uefi --dry-run

# Test boot with QEMU
python tests/test_qemu_boot.py test_usb.img --mode uefi --gui
```

## ✨ Key Features Implemented

### ✅ **Safety First**
- ⚠️ **Dry-run mode** - Test without making changes
- 🔒 **Device safety checks** - Prevents system disk damage  
- 📋 **Double confirmations** - Multiple prompts for destructive operations
- 📝 **Comprehensive logging** - Track all operations

### ✅ **Device Management**
- 🔍 **Auto-detection** - Finds USB devices using pyudev
- 📊 **Device info** - Size, model, vendor, mount status
- 🚫 **Mount detection** - Warns about mounted devices

### ✅ **Boot Modes**
- 🆕 **UEFI** - Modern systems 
- 🏛️ **Legacy/BIOS** - Older systems
- 🔄 **Hybrid** - Both UEFI + Legacy support

### ✅ **Filesystem Support**
- 💾 **FAT32** - Universal compatibility
- 📁 **NTFS** - Large file support
- ✂️ **WIM splitting** - Handles >4GB Windows files on FAT32

### ✅ **User Interfaces**
- 🖱️ **PyQt5 GUI** - User-friendly graphical interface
- ⌨️ **CLI** - Scriptable command-line interface
- 📊 **Progress tracking** - Real-time operation status

### ✅ **Testing Infrastructure**
- 🖥️ **QEMU integration** - Test without real hardware
- 🔧 **Mock mode** - Safe development testing
- 📋 **Automated testing** - Verify bootable images

## ⚠️ Important Safety Notes

1. **Always use `--dry-run` first** to verify settings
2. **Double-check device paths** - Wrong device = data loss
3. **Run as root only when needed** - GUI/CLI need root for device access
4. **Backup important data** before using any device
5. **Test with QEMU first** before trying real hardware

## 🔄 Next Steps (Future Development)

- [ ] **Polkit integration** - Run GUI as regular user
- [ ] **AppImage packaging** - Single-file distribution
- [ ] **Multi-ISO support** - Ventoy-like functionality  
- [ ] **Persistent storage** - For Linux live USBs
- [ ] **Auto-update** - Keep software current
- [ ] **More Linux distros** - Broader compatibility testing

## 📞 Support

- 📖 **Documentation**: Check `docs/` folder
- 🐛 **Issues**: Use GitHub issues (when published)
- 💬 **Discussions**: Community support forum
- 📧 **Contact**: Project maintainers

---

## 🎯 Summary

You now have a **fully functional Rufus alternative for Linux** with:

- ✅ Safe USB device detection
- ✅ Multiple boot modes (UEFI/Legacy) 
- ✅ GUI and CLI interfaces
- ✅ QEMU testing capability
- ✅ Windows ISO support with WIM splitting
- ✅ Comprehensive safety features
- ✅ Professional logging and error handling

**USBForge is ready for development and testing!** 🎉

Remember to always test safely with `--dry-run` and QEMU before using real devices.