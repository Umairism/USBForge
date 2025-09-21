#!/usr/bin/env python3
"""
USBForge CLI - Command-line interface for creating bootable USB drives
Similar to Rufus but for Linux systems
"""

import os
import sys
import logging
import click
from pathlib import Path
from typing import Optional

# Add parent directory to path to import backend modules
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

try:
    from backend.device_manager import DeviceManager
    from backend.usb_backend import USBBackend
    from backend.logger_config import setup_logging
except ImportError:
    # Fallback for development - modules don't exist yet
    print("Backend modules not found. Running in mock mode.")
    DeviceManager = None
    USBBackend = None
    setup_logging = None


@click.command()
@click.option('--iso', required=True, type=click.Path(exists=True), 
              help='Path to ISO file to write to USB')
@click.option('--device', required=True, 
              help='Target USB device (e.g. /dev/sdb)')
@click.option('--mode', type=click.Choice(['uefi', 'legacy', 'uefi+legacy']), 
              default='uefi', help='Boot mode for USB creation')
@click.option('--fs', '--filesystem', type=click.Choice(['fat32', 'ntfs']), 
              default='fat32', help='Filesystem for USB drive')
@click.option('--split-wim', is_flag=True, 
              help='Force WIM file splitting for large Windows ISOs')
@click.option('--dry-run', is_flag=True, 
              help='Show what would be done without making changes')
@click.option('--no-wipe', is_flag=True, 
              help='Skip wiping device (development only)')
@click.option('--verbose', '-v', is_flag=True, 
              help='Enable verbose logging')
@click.option('--force', is_flag=True, 
              help='Skip confirmation prompts (dangerous!)')
def main(iso: str, device: str, mode: str, fs: str, split_wim: bool, 
         dry_run: bool, no_wipe: bool, verbose: bool, force: bool):
    """
    USBForge - Create bootable USB drives from ISO files
    
    This tool creates bootable USB drives similar to Rufus but for Linux.
    Always run with --dry-run first to verify your settings.
    
    Example:
        usbforge-cli.py --iso Windows11.iso --device /dev/sdb --mode uefi --dry-run
    """
    
    # Setup logging
    log_level = logging.DEBUG if verbose else logging.INFO
    if setup_logging:
        logger = setup_logging(log_level)
    else:
        logging.basicConfig(level=log_level)
        logger = logging.getLogger(__name__)
    
    logger.info("USBForge CLI starting...")
    logger.info(f"ISO: {iso}")
    logger.info(f"Device: {device}")
    logger.info(f"Mode: {mode}")
    logger.info(f"Filesystem: {fs}")
    logger.info(f"Dry run: {dry_run}")
    
    # Validate inputs
    if not validate_inputs(iso, device, logger):
        sys.exit(1)
    
    # Safety checks
    if not dry_run and not force:
        if not confirm_destructive_operation(device, logger):
            logger.info("Operation cancelled by user")
            sys.exit(0)
    
    try:
        # Initialize backend (mock if not available)
        if USBBackend:
            backend = USBBackend(dry_run=dry_run, logger=logger)
        else:
            logger.warning("Running in mock mode - backend not implemented yet")
            mock_operation(iso, device, mode, fs, split_wim, dry_run, logger)
            return
        
        # Perform the USB creation
        success = backend.create_bootable_usb(
            iso_path=iso,
            device=device,
            boot_mode=mode,
            filesystem=fs,
            split_wim=split_wim,
            no_wipe=no_wipe
        )
        
        if success:
            logger.info("✅ USB creation completed successfully!")
            if not dry_run:
                logger.info("USB drive is ready to use.")
        else:
            logger.error("❌ USB creation failed!")
            sys.exit(1)
            
    except KeyboardInterrupt:
        logger.info("Operation cancelled by user (Ctrl+C)")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        if verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


def validate_inputs(iso: str, device: str, logger) -> bool:
    """Validate user inputs before proceeding"""
    
    # Check ISO file
    iso_path = Path(iso)
    if not iso_path.exists():
        logger.error(f"ISO file not found: {iso}")
        return False
    
    if not iso_path.suffix.lower() in ['.iso', '.img']:
        logger.warning(f"File doesn't appear to be an ISO: {iso}")
        if not click.confirm("Continue anyway?"):
            return False
    
    # Check device path
    if not device.startswith('/dev/'):
        logger.error(f"Device path should start with /dev/: {device}")
        return False
    
    if not os.path.exists(device):
        logger.error(f"Device not found: {device}")
        return False
    
    # Check if device is mounted
    try:
        with open('/proc/mounts', 'r') as f:
            mounts = f.read()
            if device in mounts:
                logger.warning(f"Device {device} appears to be mounted!")
                logger.warning("Please unmount before proceeding.")
                return False
    except Exception as e:
        logger.warning(f"Could not check mount status: {e}")
    
    return True


def confirm_destructive_operation(device: str, logger) -> bool:
    """Double confirmation for destructive operations"""
    
    logger.warning("⚠️  DESTRUCTIVE OPERATION WARNING ⚠️")
    logger.warning(f"This will COMPLETELY ERASE device: {device}")
    logger.warning("ALL DATA on this device will be PERMANENTLY LOST!")
    
    if not click.confirm(f"Are you ABSOLUTELY SURE you want to erase {device}?"):
        return False
    
    logger.warning("Last chance to cancel!")
    if not click.confirm("Type 'yes' to confirm data destruction", default=False):
        return False
    
    return True


def mock_operation(iso: str, device: str, mode: str, fs: str, split_wim: bool, dry_run: bool, logger):
    """Mock operation when backend is not available"""
    
    logger.info("🔧 MOCK MODE - Backend not implemented yet")
    logger.info("This is what would happen:")
    logger.info(f"  1. Detect device info for {device}")
    logger.info(f"  2. Create {mode} partition table")
    logger.info(f"  3. Format with {fs} filesystem")
    logger.info(f"  4. Copy ISO contents from {iso}")
    
    if split_wim:
        logger.info("  5. Split WIM files for FAT32 compatibility")
    
    logger.info(f"  6. Install {mode} bootloader")
    logger.info("  7. Sync and unmount")
    
    if dry_run:
        logger.info("✅ Dry run completed - no changes made")
    else:
        logger.info("✅ Mock operation completed")


if __name__ == '__main__':
    main()