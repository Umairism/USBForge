#!/bin/bash
# USBForge Development Setup Script

set -e  # Exit on any error

echo "🔧 USBForge Development Setup"
echo "============================="

# Check if we're on Linux
if [[ "$OSTYPE" != "linux-gnu"* ]]; then
    echo "❌ This script is designed for Linux systems only."
    exit 1
fi

# Check Python version
python_version=$(python3 --version 2>&1 | grep -oP '\d+\.\d+' | head -1)
required_version="3.8"

if [[ "$(printf '%s\n' "$required_version" "$python_version" | sort -V | head -n1)" != "$required_version" ]]; then
    echo "❌ Python 3.8+ required. Found: $python_version"
    exit 1
fi

echo "✅ Python $python_version found"

# Detect package manager and install system dependencies
install_system_deps() {
    echo "📦 Installing system dependencies..."
    
    if command -v apt &> /dev/null; then
        # Debian/Ubuntu
        echo "Detected apt package manager (Debian/Ubuntu)"
        sudo apt update
        sudo apt install -y \
            python3-venv python3-pip python3-dev \
            python3-pyqt5 python3-pyqt5.qtsvg \
            parted gdisk dosfstools ntfs-3g \
            wimlib-imagex rsync udisks2 \
            qemu-system-x86 ovmf \
            build-essential
            
    elif command -v dnf &> /dev/null; then
        # Fedora
        echo "Detected dnf package manager (Fedora)"
        sudo dnf install -y \
            python3-virtualenv python3-pip python3-devel \
            python3-qt5 python3-qt5-devel \
            parted gdisk dosfstools ntfs-3g \
            wimlib rsync udisks2 \
            qemu-system-x86 edk2-ovmf \
            gcc gcc-c++ make
            
    elif command -v zypper &> /dev/null; then
        # openSUSE
        echo "Detected zypper package manager (openSUSE)"
        sudo zypper install -y \
            python3-virtualenv python3-pip python3-devel \
            python3-qt5 python3-qt5-devel \
            parted gdisk dosfstools ntfs-3g \
            wimlib rsync udisks2 \
            qemu-x86 ovmf \
            gcc gcc-c++ make
            
    elif command -v pacman &> /dev/null; then
        # Arch Linux
        echo "Detected pacman package manager (Arch Linux)"
        sudo pacman -S --needed \
            python python-pip python-virtualenv \
            python-pyqt5 python-pyqt5-sip \
            parted gptfdisk dosfstools ntfs-3g \
            wimlib rsync udisks2 \
            qemu-system-x86 ovmf \
            base-devel
    else
        echo "⚠️  Unknown package manager. Please install dependencies manually:"
        echo "   - Python 3.8+ with pip and venv"
        echo "   - PyQt5 development packages"
        echo "   - parted, gdisk, dosfstools, ntfs-3g"
        echo "   - wimlib-imagex, rsync, udisks2"
        echo "   - qemu-system-x86, ovmf"
        echo "   - Build tools (gcc, make)"
        read -p "Continue anyway? (y/N): " -n 1 -r
        echo
        if [[ ! $REPLY =~ ^[Yy]$ ]]; then
            exit 1
        fi
    fi
}

# Create Python virtual environment
setup_python_env() {
    echo "🐍 Setting up Python virtual environment..."
    
    if [[ -d ".venv" ]]; then
        echo "Virtual environment already exists. Removing..."
        rm -rf .venv
    fi
    
    python3 -m venv .venv
    source .venv/bin/activate
    
    # Upgrade pip
    pip install --upgrade pip
    
    # Install Python dependencies
    echo "Installing Python packages..."
    pip install -r requirements.txt
    
    echo "✅ Python environment ready"
}

# Setup pre-commit hooks
setup_precommit() {
    echo "🪝 Setting up pre-commit hooks..."
    
    source .venv/bin/activate
    
    # Create .pre-commit-config.yaml if it doesn't exist
    if [[ ! -f ".pre-commit-config.yaml" ]]; then
        cat > .pre-commit-config.yaml << 'EOF'
repos:
  - repo: https://github.com/psf/black
    rev: 23.1.0
    hooks:
      - id: black
        language_version: python3
  
  - repo: https://github.com/charliermarsh/ruff-pre-commit
    rev: v0.0.254
    hooks:
      - id: ruff
        args: [--fix, --exit-non-zero-on-fix]
  
  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v4.4.0
    hooks:
      - id: trailing-whitespace
      - id: end-of-file-fixer
      - id: check-yaml
      - id: check-added-large-files
EOF
    fi
    
    pre-commit install
    echo "✅ Pre-commit hooks installed"
}

# Test the installation
test_installation() {
    echo "🧪 Testing installation..."
    
    source .venv/bin/activate
    
    # Test CLI
    echo "Testing CLI..."
    python cli/usbforge-cli.py --help > /dev/null
    echo "✅ CLI works"
    
    # Test imports
    echo "Testing Python imports..."
    python -c "
from backend.device_manager import DeviceManager
from backend.usb_backend import USBBackend
from backend.logger_config import setup_logging
print('✅ Backend imports work')
"
    
    # Test QEMU
    echo "Testing QEMU..."
    python tests/test_qemu_boot.py --create-test-image --size 100
    if [[ -f "test_usb.img" ]]; then
        rm test_usb.img
        echo "✅ QEMU test tools work"
    fi
    
    echo "✅ All tests passed!"
}

# Create desktop entry (optional)
create_desktop_entry() {
    echo "🖥️  Creating desktop entry..."
    
    desktop_file="$HOME/.local/share/applications/usbforge.desktop"
    mkdir -p "$(dirname "$desktop_file")"
    
    cat > "$desktop_file" << EOF
[Desktop Entry]
Name=USBForge
Comment=Create bootable USB drives
Exec=$PWD/.venv/bin/python $PWD/frontend/app.py
Icon=drive-removable-media
Terminal=false
Type=Application
Categories=System;Utility;
EOF
    
    echo "✅ Desktop entry created: $desktop_file"
}

# Main setup flow
main() {
    echo "Starting setup process..."
    echo
    
    # Install system dependencies
    install_system_deps
    echo
    
    # Setup Python environment  
    setup_python_env
    echo
    
    # Setup pre-commit
    setup_precommit
    echo
    
    # Test installation
    test_installation
    echo
    
    # Offer to create desktop entry
    read -p "Create desktop entry for GUI? (Y/n): " -n 1 -r
    if [[ $REPLY =~ ^[Nn]$ ]]; then
        echo
    else
        echo
        create_desktop_entry
    fi
    
    echo
    echo "🎉 USBForge development setup complete!"
    echo
    echo "Next steps:"
    echo "  1. Activate virtual environment: source .venv/bin/activate"
    echo "  2. Run CLI: python cli/usbforge-cli.py --help"
    echo "  3. Run GUI: python frontend/app.py"
    echo "  4. Test with QEMU: python tests/test_qemu_boot.py --create-test-image"
    echo
    echo "⚠️  IMPORTANT: The GUI needs to run as root for device access."
    echo "   For production, implement polkit authorization."
    echo
}

# Run main function
main "$@"