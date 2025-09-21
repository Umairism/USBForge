"""
Logger Configuration - Centralized logging setup for USBForge
"""

import logging
import logging.handlers
import os
from pathlib import Path
from typing import Optional

try:
    import colorlog
    COLORLOG_AVAILABLE = True
except ImportError:
    COLORLOG_AVAILABLE = False


def setup_logging(level: int = logging.INFO, 
                 log_file: Optional[str] = None,
                 console_colors: bool = True) -> logging.Logger:
    """
    Setup logging configuration for USBForge
    
    Args:
        level: Logging level (DEBUG, INFO, WARNING, ERROR)
        log_file: Optional log file path (default: /var/log/usbforge.log)
        console_colors: Enable colored console output if available
    
    Returns:
        Configured logger instance
    """
    
    # Create main logger
    logger = logging.getLogger('usbforge')
    logger.setLevel(level)
    
    # Clear any existing handlers
    logger.handlers.clear()
    
    # Console handler with colors if available
    console_handler = logging.StreamHandler()
    console_handler.setLevel(level)
    
    if console_colors and COLORLOG_AVAILABLE:
        console_formatter = colorlog.ColoredFormatter(
            '%(log_color)s%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%H:%M:%S',
            log_colors={
                'DEBUG': 'cyan',
                'INFO': 'green',
                'WARNING': 'yellow',
                'ERROR': 'red',
                'CRITICAL': 'red,bg_white',
            }
        )
    else:
        console_formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%H:%M:%S'
        )
    
    console_handler.setFormatter(console_formatter)
    logger.addHandler(console_handler)
    
    # File handler
    if log_file is None:
        log_file = '/var/log/usbforge.log'
    
    # Create file formatter once
    file_formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    try:
        # Create log directory if it doesn't exist
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Use rotating file handler to prevent huge log files
        file_handler = logging.handlers.RotatingFileHandler(
            log_file,
            maxBytes=10 * 1024 * 1024,  # 10MB
            backupCount=5
        )
        file_handler.setLevel(logging.DEBUG)  # Always debug to file
        file_handler.setFormatter(file_formatter)
        logger.addHandler(file_handler)
        
        logger.info(f"Logging to file: {log_file}")
        
    except PermissionError:
        # Fallback to user log directory if /var/log is not writable
        fallback_log = Path.home() / '.local' / 'share' / 'usbforge' / 'usbforge.log'
        fallback_log.parent.mkdir(parents=True, exist_ok=True)
        
        file_handler = logging.handlers.RotatingFileHandler(
            str(fallback_log),
            maxBytes=10 * 1024 * 1024,
            backupCount=5
        )
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(file_formatter)
        logger.addHandler(file_handler)
        
        logger.warning(f"Could not write to {log_file}, using fallback: {fallback_log}")
        
    except Exception as e:
        logger.warning(f"Could not setup file logging: {e}")
    
    return logger


def get_logger(name: str) -> logging.Logger:
    """Get a child logger with the given name"""
    return logging.getLogger(f'usbforge.{name}')


class ProgressLogger:
    """Logger wrapper for progress reporting"""
    
    def __init__(self, logger: logging.Logger, total_steps: int = 100):
        self.logger = logger
        self.total_steps = total_steps
        self.current_step = 0
        
    def step(self, message: str, increment: int = 1):
        """Log a progress step with percentage"""
        self.current_step += increment
        percentage = min(100, (self.current_step / self.total_steps) * 100)
        self.logger.info(f"[{percentage:5.1f}%] {message}")
        
    def set_step(self, step: int, message: str):
        """Set absolute step number"""
        self.current_step = step
        percentage = min(100, (self.current_step / self.total_steps) * 100)
        self.logger.info(f"[{percentage:5.1f}%] {message}")
        
    def finish(self, message: str = "Operation completed"):
        """Mark progress as complete"""
        self.current_step = self.total_steps
        self.logger.info(f"[100.0%] {message}")


class SafetyLogger:
    """Special logger for safety-critical operations"""
    
    def __init__(self, logger: logging.Logger):
        self.logger = logger
        
    def safety_warning(self, message: str):
        """Log safety warning with special formatting"""
        self.logger.warning("⚠️  SAFETY WARNING ⚠️")
        self.logger.warning(message)
        self.logger.warning("⚠️" + "="*50 + "⚠️")
        
    def destructive_operation(self, operation: str, target: str):
        """Log destructive operation with clear warnings"""
        self.logger.critical("🚨 DESTRUCTIVE OPERATION 🚨")
        self.logger.critical(f"Operation: {operation}")
        self.logger.critical(f"Target: {target}")
        self.logger.critical("🚨" + "="*48 + "🚨")
        
    def operation_confirmed(self, user_input: str):
        """Log user confirmation of dangerous operation"""
        self.logger.info(f"User confirmed operation: {user_input}")
        
    def operation_cancelled(self, reason: str = "User cancelled"):
        """Log operation cancellation"""
        self.logger.info(f"Operation cancelled: {reason}")