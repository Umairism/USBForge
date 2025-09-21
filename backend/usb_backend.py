"""
USB Backend - Core operations for creating bootable USB drives
"""

import os
import subprocess
import tempfile
import shutil
import logging
from pathlib import Path
from typing import Optional, List, Dict, Tuple
import json
import time

try:
    from .device_manager import DeviceManager, USBDevice
    from .logger_config import get_logger, ProgressLogger, SafetyLogger
except ImportError:
    # Fallback for direct execution
    import sys
    sys.path.append(os.path.dirname(__file__))
    from device_manager import DeviceManager, USBDevice
    from logger_config import get_logger, ProgressLogger, SafetyLogger


class USBBackendError(Exception):
    """Custom exception for USB backend operations"""
    pass


class USBBackend:
    """Core backend for USB operations"""
    
    def __init__(self, dry_run: bool = False, logger: Optional[logging.Logger] = None):
        self.dry_run = dry_run
        self.logger = logger or get_logger('backend')
        self.device_manager = DeviceManager(self.logger)
        self.progress_logger = ProgressLogger(self.logger, 100)
        self.safety_logger = SafetyLogger(self.logger)
        
        # Track temporary directories for cleanup
        self.temp_dirs = []
        
        # Required system tools
        self.required_tools = {
            'parted': 'parted',
            'sgdisk': 'sgdisk', 
            'mkfs.vfat': 'mkfs.vfat',
            'mkfs.ntfs': 'mkfs.ntfs',
            'mount': 'mount',
            'umount': 'umount',
            'rsync': 'rsync',
            'wimlib-imagex': 'wimlib-imagex',
            'grub-install': self._find_grub_install()
        }
    
    def _find_grub_install(self):
        """Find the correct grub-install command for this system"""
        # Try grub2-install first (Fedora/RHEL)
        if shutil.which('grub2-install'):
            return 'grub2-install'
        # Fall back to grub-install (Debian/Ubuntu)
        elif shutil.which('grub-install'):
            return 'grub-install'
        else:
            return 'grub-install'  # Will fail in check, but that's OK
        
    def __del__(self):
        """Cleanup temporary directories"""
        self.cleanup()
    
    def cleanup(self):
        """Clean up temporary directories"""
        for temp_dir in self.temp_dirs:
            try:
                if os.path.exists(temp_dir):
                    shutil.rmtree(temp_dir)
                    self.logger.debug(f"Cleaned up temp dir: {temp_dir}")
            except Exception as e:
                self.logger.warning(f"Could not clean up {temp_dir}: {e}")
        self.temp_dirs.clear()
    
    def check_system_requirements(self) -> Tuple[bool, List[str]]:
        """
        Check if all required system tools are available
        
        Returns:
            (all_found, missing_tools)
        """
        missing_tools = []
        
        for tool_name, tool_cmd in self.required_tools.items():
            if not shutil.which(tool_cmd):
                missing_tools.append(f"{tool_name} ({tool_cmd})")
        
        return len(missing_tools) == 0, missing_tools
    
    def run_command(self, cmd: List[str], check: bool = True, 
                   capture_output: bool = True, input_data: str = None) -> subprocess.CompletedProcess:
        """
        Run a system command with proper logging and dry-run support
        
        Args:
            cmd: Command and arguments as list
            check: Raise exception on non-zero exit code
            capture_output: Capture stdout/stderr
            input_data: Data to send to stdin
        
        Returns:
            CompletedProcess result
        """
        cmd_str = ' '.join(cmd)
        
        if self.dry_run:
            self.logger.info(f"DRY-RUN: Would execute: {cmd_str}")
            # Return mock success result (compatible with all Python versions)
            result = subprocess.CompletedProcess(cmd, 0)
            result.stdout = "" if capture_output else None
            result.stderr = "" if capture_output else None
            return result
        
        self.logger.debug(f"Executing: {cmd_str}")
        
        try:
            result = subprocess.run(
                cmd, 
                check=check, 
                capture_output=capture_output,
                text=True,
                input=input_data
            )
            
            if result.stdout:
                self.logger.debug(f"STDOUT: {result.stdout.strip()}")
            if result.stderr:
                self.logger.debug(f"STDERR: {result.stderr.strip()}")
                
            return result
            
        except subprocess.CalledProcessError as e:
            self.logger.error(f"Command failed: {cmd_str}")
            self.logger.error(f"Exit code: {e.returncode}")
            if e.stdout:
                self.logger.error(f"STDOUT: {e.stdout}")
            if e.stderr:
                self.logger.error(f"STDERR: {e.stderr}")
            raise USBBackendError(f"Command failed: {cmd_str}") from e
    
    def create_bootable_usb(self, iso_path: str, device: str, boot_mode: str = "uefi",
                           filesystem: str = "fat32", split_wim: bool = False,
                           no_wipe: bool = False) -> bool:
        """
        Main function to create bootable USB drive
        
        Args:
            iso_path: Path to ISO file
            device: Target device path (e.g. /dev/sdb)
            boot_mode: 'uefi', 'legacy', or 'uefi+legacy'
            filesystem: 'fat32' or 'ntfs'
            split_wim: Force WIM file splitting
            no_wipe: Skip device wiping (development only)
        
        Returns:
            True if successful, False otherwise
        """
        try:
            self.logger.info("=== USBForge USB Creation Starting ===")
            self.progress_logger = ProgressLogger(self.logger, 8)  # 8 main steps
            
            # Step 1: Validate inputs
            self.progress_logger.step("Validating inputs and checking requirements")
            self._validate_inputs(iso_path, device, boot_mode, filesystem)
            
            # Step 2: Safety checks
            self.progress_logger.step("Performing safety checks")
            self._safety_checks(device, no_wipe)
            
            # Step 3: Prepare device
            self.progress_logger.step("Preparing device (partitioning)")
            self._prepare_device(device, boot_mode, filesystem)
            
            # Step 4: Format filesystem
            self.progress_logger.step("Formatting filesystem")
            mount_point = self._format_and_mount(device, filesystem)
            
            try:
                # Step 5: Extract and analyze ISO
                self.progress_logger.step("Extracting ISO contents")
                iso_mount, iso_info = self._mount_iso(iso_path)
                
                try:
                    # Step 6: Copy files
                    self.progress_logger.step("Copying files to USB")
                    self._copy_files(iso_mount, mount_point, iso_info, split_wim, filesystem)
                    
                    # Step 7: Install bootloader
                    self.progress_logger.step("Installing bootloader")
                    self._install_bootloader(device, mount_point, boot_mode, iso_info)
                    
                finally:
                    # Always unmount ISO
                    self._unmount_iso(iso_mount)
                    
            finally:
                # Step 8: Finalize
                self.progress_logger.step("Syncing and unmounting")
                self._unmount_device(mount_point)
            
            self.progress_logger.finish("USB creation completed successfully!")
            return True
            
        except Exception as e:
            self.logger.error(f"USB creation failed: {e}")
            return False
        finally:
            self.cleanup()
    
    def _validate_inputs(self, iso_path: str, device: str, boot_mode: str, filesystem: str):
        """Validate all inputs"""
        # Check system requirements
        all_found, missing = self.check_system_requirements()
        if not all_found:
            raise USBBackendError(f"Missing required tools: {', '.join(missing)}")
        
        # Check ISO file
        if not os.path.exists(iso_path):
            raise USBBackendError(f"ISO file not found: {iso_path}")
        
        iso_size = os.path.getsize(iso_path)
        self.logger.info(f"ISO size: {iso_size / (1024**3):.2f} GB")
        
        # Check device
        if not os.path.exists(device):
            raise USBBackendError(f"Device not found: {device}")
        
        # Validate boot mode
        if boot_mode not in ['uefi', 'legacy', 'uefi+legacy']:
            raise USBBackendError(f"Invalid boot mode: {boot_mode}")
        
        # Validate filesystem
        if filesystem not in ['fat32', 'ntfs']:
            raise USBBackendError(f"Invalid filesystem: {filesystem}")
    
    def _safety_checks(self, device: str, no_wipe: bool):
        """Perform safety checks before proceeding"""
        # Check device safety
        is_safe, reason = self.device_manager.is_device_safe_to_use(device)
        if not is_safe:
            raise USBBackendError(f"Device safety check failed: {reason}")
        
        # Get device info
        device_info = self.device_manager.get_device_info(device)
        if device_info:
            self.logger.info(f"Target device: {device_info}")
            if device_info.is_mounted and not no_wipe:
                raise USBBackendError(f"Device {device} is mounted. Unmount first or use --no-wipe")
        
        # Log safety warnings
        if not no_wipe:
            self.safety_logger.destructive_operation("USB Creation", device)
    
    def _prepare_device(self, device: str, boot_mode: str, filesystem: str):
        """Prepare device with partition table"""
        # Unmount any mounted partitions
        self._unmount_device_partitions(device)
        
        # Create new partition table
        if boot_mode in ['uefi', 'uefi+legacy']:
            # GPT for UEFI
            self.run_command(['sgdisk', '--zap-all', device])
            
            if boot_mode == 'uefi+legacy':
                # Create both EFI and BIOS boot partitions
                self.run_command(['sgdisk', '--new=1:2048:+100M', '--typecode=1:ef00', device])  # EFI
                self.run_command(['sgdisk', '--new=2:0:+1M', '--typecode=2:ef02', device])      # BIOS boot
                self.run_command(['sgdisk', '--new=3:0:0', '--typecode=3:0700', device])        # Main data
            else:
                # UEFI only
                self.run_command(['sgdisk', '--new=1:2048:+100M', '--typecode=1:ef00', device])  # EFI
                self.run_command(['sgdisk', '--new=2:0:0', '--typecode=2:0700', device])         # Main data
        else:
            # MBR for legacy
            self.run_command(['parted', '-s', device, 'mklabel', 'msdos'])
            self.run_command(['parted', '-s', device, 'mkpart', 'primary', '1MiB', '100%'])
            self.run_command(['parted', '-s', device, 'set', '1', 'boot', 'on'])
        
        # Wait for kernel to recognize new partitions
        time.sleep(2)
        self.run_command(['partprobe', device])
        time.sleep(1)
    
    def _format_and_mount(self, device: str, filesystem: str) -> str:
        """Format and mount the main data partition"""
        # Determine partition to format
        if filesystem == 'fat32':
            if 'nvme' in device:
                main_partition = f"{device}p2" if 'gpt' else f"{device}p1"
            else:
                main_partition = f"{device}2" if 'gpt' else f"{device}1"
        else:
            main_partition = f"{device}2" if 'gpt' else f"{device}1"
        
        # Format partition
        if filesystem == 'fat32':
            self.run_command(['mkfs.vfat', '-F', '32', '-n', 'USBFORGE', main_partition])
        else:  # ntfs
            self.run_command(['mkfs.ntfs', '-f', '-L', 'USBFORGE', main_partition])
        
        # Create mount point
        mount_point = tempfile.mkdtemp(prefix='usbforge_mount_')
        self.temp_dirs.append(mount_point)
        
        # Mount partition
        self.run_command(['mount', main_partition, mount_point])
        
        self.logger.info(f"Mounted {main_partition} at {mount_point}")
        return mount_point
    
    def _mount_iso(self, iso_path: str) -> Tuple[str, Dict]:
        """Mount ISO and analyze contents"""
        # Create mount point
        iso_mount = tempfile.mkdtemp(prefix='usbforge_iso_')
        self.temp_dirs.append(iso_mount)
        
        # Mount ISO
        self.run_command(['mount', '-o', 'loop,ro', iso_path, iso_mount])
        
        # Analyze ISO contents
        iso_info = self._analyze_iso(iso_mount)
        
        self.logger.info(f"Mounted ISO at {iso_mount}")
        self.logger.info(f"ISO type: {iso_info.get('type', 'unknown')}")
        
        return iso_mount, iso_info
    
    def _analyze_iso(self, iso_mount: str) -> Dict:
        """Analyze ISO contents to determine type and requirements"""
        iso_info = {
            'type': 'unknown',
            'has_efi': False,
            'has_bios': False,
            'large_files': [],
            'wim_files': []
        }
        
        # Check for Windows ISO markers
        if os.path.exists(os.path.join(iso_mount, 'sources', 'boot.wim')):
            iso_info['type'] = 'windows'
            
            # Check for large WIM files
            sources_dir = os.path.join(iso_mount, 'sources')
            for file in os.listdir(sources_dir):
                if file.lower().endswith('.wim'):
                    wim_path = os.path.join(sources_dir, file)
                    wim_size = os.path.getsize(wim_path)
                    iso_info['wim_files'].append({
                        'name': file,
                        'path': wim_path,
                        'size': wim_size
                    })
                    
                    if wim_size > 4 * 1024**3:  # > 4GB
                        iso_info['large_files'].append(file)
        
        # Check for Linux ISO markers
        elif os.path.exists(os.path.join(iso_mount, 'casper')) or \
             os.path.exists(os.path.join(iso_mount, 'live')) or \
             os.path.exists(os.path.join(iso_mount, 'isolinux')):
            iso_info['type'] = 'linux'
        
        # Check for EFI support
        if os.path.exists(os.path.join(iso_mount, 'efi')) or \
           os.path.exists(os.path.join(iso_mount, 'EFI')):
            iso_info['has_efi'] = True
        
        # Check for BIOS support
        if os.path.exists(os.path.join(iso_mount, 'isolinux')) or \
           os.path.exists(os.path.join(iso_mount, 'syslinux')):
            iso_info['has_bios'] = True
        
        return iso_info
    
    def _copy_files(self, iso_mount: str, usb_mount: str, iso_info: Dict, 
                   split_wim: bool, filesystem: str):
        """Copy files from ISO to USB"""
        # Handle WIM file splitting for FAT32
        if filesystem == 'fat32' and (split_wim or iso_info['large_files']):
            self._copy_with_wim_split(iso_mount, usb_mount, iso_info)
        else:
            # Simple copy
            self.run_command(['rsync', '-av', '--progress', f"{iso_mount}/", usb_mount])
    
    def _copy_with_wim_split(self, iso_mount: str, usb_mount: str, iso_info: Dict):
        """Copy files with WIM splitting for FAT32 compatibility"""
        self.logger.info("Splitting large WIM files for FAT32 compatibility")
        
        # Copy everything except large WIM files first
        exclude_patterns = []
        for wim_file in iso_info['wim_files']:
            if wim_file['size'] > 4 * 1024**3:
                exclude_patterns.extend(['--exclude', wim_file['name']])
        
        rsync_cmd = ['rsync', '-av', '--progress'] + exclude_patterns + [f"{iso_mount}/", usb_mount]
        self.run_command(rsync_cmd)
        
        # Split large WIM files
        for wim_file in iso_info['wim_files']:
            if wim_file['size'] > 4 * 1024**3:
                self._split_wim_file(wim_file['path'], usb_mount, wim_file['name'])
    
    def _split_wim_file(self, wim_path: str, usb_mount: str, wim_name: str):
        """Split a WIM file using wimlib"""
        output_dir = os.path.join(usb_mount, 'sources')
        output_path = os.path.join(output_dir, wim_name)
        
        # Split WIM into 3.8GB chunks (safely under 4GB FAT32 limit)
        split_size = 3800  # MB
        
        self.run_command([
            'wimlib-imagex', 'split',
            wim_path, output_path,
            str(split_size)
        ])
        
        self.logger.info(f"Split {wim_name} into multiple parts")
    
    def _install_bootloader(self, device: str, mount_point: str, boot_mode: str, iso_info: Dict):
        """Install appropriate bootloader"""
        if boot_mode in ['uefi', 'uefi+legacy'] and iso_info['has_efi']:
            # EFI bootloader is already copied with the files
            self.logger.info("EFI bootloader installed (copied with files)")
        
        if boot_mode in ['legacy', 'uefi+legacy'] and iso_info['has_bios']:
            # Install GRUB for legacy boot
            try:
                grub_cmd = self.required_tools['grub-install']
                self.run_command([
                    grub_cmd, '--target=i386-pc',
                    '--boot-directory', os.path.join(mount_point, 'boot'),
                    device
                ])
                self.logger.info("Legacy GRUB bootloader installed")
            except USBBackendError:
                self.logger.warning("Could not install legacy bootloader (grub-install failed)")
    
    def _unmount_device_partitions(self, device: str):
        """Unmount all partitions of a device"""
        try:
            # Get list of mounted partitions for this device
            result = self.run_command(['mount'], capture_output=True, check=False)
            for line in result.stdout.split('\n'):
                if device in line:
                    parts = line.split()
                    if len(parts) >= 3:
                        mounted_device = parts[0]
                        mount_point = parts[2]
                        self.logger.info(f"Unmounting {mounted_device} from {mount_point}")
                        self.run_command(['umount', mounted_device], check=False)
        except Exception as e:
            self.logger.warning(f"Error unmounting device partitions: {e}")
    
    def _unmount_iso(self, iso_mount: str):
        """Unmount ISO"""
        try:
            self.run_command(['umount', iso_mount])
            self.logger.debug(f"Unmounted ISO from {iso_mount}")
        except Exception as e:
            self.logger.warning(f"Error unmounting ISO: {e}")
    
    def _unmount_device(self, mount_point: str):
        """Unmount device and sync"""
        try:
            # Sync to ensure all data is written
            self.run_command(['sync'])
            
            # Unmount
            self.run_command(['umount', mount_point])
            
            # Final sync
            self.run_command(['sync'])
            
            self.logger.info("Device unmounted and synced")
        except Exception as e:
            self.logger.error(f"Error unmounting device: {e}")
            raise