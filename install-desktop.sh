#!/bin/bash
"""
Installation script for HDF5 Reader desktop integration
"""

# Get the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Update the desktop file with the correct path
sed "s|/home/henry/Data/tools/hdf5_reading|${SCRIPT_DIR}|g" "${SCRIPT_DIR}/hdf5-reader.desktop" > "${SCRIPT_DIR}/hdf5-reader-local.desktop"

# Copy to local applications directory
mkdir -p ~/.local/share/applications
cp "${SCRIPT_DIR}/hdf5-reader-local.desktop" ~/.local/share/applications/

# Update desktop database
if command -v update-desktop-database &> /dev/null; then
    update-desktop-database ~/.local/share/applications/
fi

echo "HDF5 Reader desktop entry installed!"
echo "You can now find 'HDF5 Reader' in your applications menu."
echo "You can also associate .h5 and .hdf5 files with this application."