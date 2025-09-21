#!/usr/bin/env python3
"""
USBForge Setup Script
"""

from setuptools import setup, find_packages
from pathlib import Path

# Read README
this_directory = Path(__file__).parent
long_description = (this_directory / "Readme.md").read_text()

setup(
    name="usbforge",
    version="0.1.0",
    description="Rufus-style USB bootable drive creator for Linux",
    long_description=long_description,
    long_description_content_type="text/markdown",
    author="USBForge Team",
    author_email="contact@usbforge.dev",
    url="https://github.com/your-username/usbforge",
    packages=find_packages(),
    classifiers=[
        "Development Status :: 3 - Alpha",
        "Intended Audience :: System Administrators",
        "License :: OSI Approved :: MIT License",
        "Operating System :: POSIX :: Linux",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Topic :: System :: Systems Administration",
        "Topic :: Utilities",
    ],
    python_requires=">=3.8",
    install_requires=[
        "PyQt5>=5.15.0",
        "pyudev>=0.24.0",
        "psutil>=5.9.0",
        "click>=8.1.0",
        "colorlog>=6.7.0",
    ],
    extras_require={
        "dev": [
            "pytest>=7.2.0",
            "pytest-qt>=4.2.0",
            "black>=22.10.0",
            "ruff>=0.0.245",
            "pre-commit>=2.20.0",
        ],
    },
    entry_points={
        "console_scripts": [
            "usbforge=frontend.app:main",
            "usbforge-cli=cli.usbforge-cli:main",
        ],
    },
    include_package_data=True,
    zip_safe=False,
)