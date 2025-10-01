#!/bin/bash
"""
Build and test script for HDF5 Reader
"""

echo "🔧 HDF5 Reader - Build and Test Script"
echo "======================================"

# Check Python version
echo "📋 Checking Python version..."
python3 --version

# Check if we're in a virtual environment
if [[ "$VIRTUAL_ENV" != "" ]]; then
    echo "✅ Virtual environment detected: $VIRTUAL_ENV"
else
    echo "⚠️  Not in a virtual environment"
fi

# Install dependencies first
echo "📦 Installing dependencies..."
pip install -e ".[dev]"

# Check if installation was successful
if command -v hdf5-reader &> /dev/null; then
    echo "✅ Package installed successfully!"
    echo "📍 Entry points available:"
    echo "   - hdf5-reader"
    echo "   - hdf5-viewer" 
    echo "   - hdf5-reader-gui"
else
    echo "❌ Package installation failed"
    exit 1
fi

# Test import
echo "🧪 Testing Python import..."
python -c "import hdf5_reader; print('✅ Package import successful')" || {
    echo "❌ Package import failed"
    exit 1
}

# Test direct module import
echo "🧪 Testing direct module import..."
python -c "import hdf5_reading; print('✅ Direct module import successful')" || {
    echo "❌ Direct module import failed"
    exit 1
}

# Check if PyQt5 is available
echo "🧪 Testing PyQt5 availability..."
python -c "from PyQt5.QtWidgets import QApplication; print('✅ PyQt5 available')" || {
    echo "❌ PyQt5 not available - GUI functionality may not work"
}

echo ""
echo "🎉 Build and test completed successfully!"
echo ""
echo "📚 Usage examples:"
echo "   hdf5-reader                    # Open with file dialog"
echo "   hdf5-reader /path/to/file.h5   # Open specific file"
echo "   python hdf5_reading.py         # Run original script"
echo "   ./hdf5-reader                  # Run standalone script"
echo ""
echo "🖥️  Desktop integration:"
echo "   ./install-desktop.sh          # Install desktop entry"