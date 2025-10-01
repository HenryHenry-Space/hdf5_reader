"""
HDF5 Reader Package

A PyQt5-based HDF5 file viewer with expandable tree and dataset preview.
"""

__version__ = "1.0.0"
__author__ = "Henry"
__email__ = "your-email@example.com"

from .viewer import HDF5Viewer, main

__all__ = ["HDF5Viewer", "main"]