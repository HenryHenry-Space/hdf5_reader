#!/usr/bin/env python3
"""
Setup script for HDF5 Reader
"""
from setuptools import setup, find_packages
import os

# Read the contents of README file
this_directory = os.path.abspath(os.path.dirname(__file__))

# Get version from the main module
version = "1.0.0"

setup(
    name="hdf5-reader",
    version=version,
    author="Henry",
    description="HDF5 Viewer with expandable tree and dataset preview",
    long_description="""
    HDF5 Viewer with expandable tree and dataset preview
    - Left: expandable tree of groups/datasets (click to load)
    - Right top: dataset preview (2D table; slicers for >2D; paging for large arrays)
    - Right bottom: metadata (shape, dtype) and attributes table
    
    Features drag & drop support for .h5/.hdf5 files.
    """,
    long_description_content_type="text/plain",
    url="https://github.com/your-username/hdf5-reader",  # Update with your repo
    packages=find_packages(),
    py_modules=["hdf5_reading"],
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Science/Research",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.7",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Topic :: Scientific/Engineering",
        "Topic :: Software Development :: Libraries :: Python Modules",
    ],
    python_requires=">=3.7",
    install_requires=[
        "PyQt5>=5.12.0",
        "h5py>=3.0.0",
        "numpy>=1.19.0",
    ],
    extras_require={
        "dev": [
            "pytest>=6.0",
            "black",
            "flake8",
        ],
    },
    entry_points={
        "console_scripts": [
            "hdf5-reader=hdf5_reading:main",
            "hdf5-viewer=hdf5_reading:main",
        ],
        "gui_scripts": [
            "hdf5-reader-gui=hdf5_reading:main",
        ],
    },
    keywords="hdf5 viewer data science numpy h5py",
    project_urls={
        "Bug Reports": "https://github.com/your-username/hdf5-reader/issues",
        "Source": "https://github.com/your-username/hdf5-reader",
    },
    include_package_data=True,
    zip_safe=False,
)