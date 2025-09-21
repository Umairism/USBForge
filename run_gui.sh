#!/bin/bash
# USBForge Launcher Script - Handles permissions and provides clear instructions

echo "🔧 USBForge - Bootable USB Creator"
echo "=================================="
echo

# Check if running as root
if [[ $EUID -eq 0 ]]; then
    echo "✅ Running as root - full functionality available"
    echo "⚠️  WARNING: Running GUI as root can be dangerous"
    echo "   Consider using dry-run mode for testing"
    echo
    cd "$(dirname "$0")"
    python3 frontend/app.py "$@"
else
    echo "🔍 Running as regular user"
    echo
    echo "Available options:"
    echo "1. 📋 DRY-RUN mode (recommended for testing)"
    echo "   - Safe device detection and validation"
    echo "   - Shows what would be done without making changes"
    echo "   - No root privileges required"
    echo
    echo "2. 🔧 FULL mode (requires root for actual USB creation)"
    echo "   - Real USB device modification"
    echo "   - Requires root privileges: sudo ./run_gui.sh"
    echo
    
    read -p "Continue with dry-run mode? (Y/n): " -n 1 -r
    echo
    
    if [[ $REPLY =~ ^[Nn]$ ]]; then
        echo "To run with full privileges:"
        echo "  sudo $0"
        exit 0
    fi
    
    echo "🧪 Starting USBForge in DRY-RUN mode..."
    echo "   (Enable 'Dry run' checkbox in GUI for safe testing)"
    echo
    cd "$(dirname "$0")"
    python3 frontend/app.py "$@"
fi