#!/usr/bin/env python3
"""
HDF5 Viewer with expandable tree and dataset preview
- Left: expandable tree of groups/datasets (click to load)
- Right top: dataset preview (2D table; slicers for >2D; paging for large arrays)
- Right bottom: metadata (shape, dtype) and attributes table

Run:
  python hdf5_viewer.py /path/to/file.hdf5
or just:
  python hdf5_viewer.py
then use File ▸ Open.

Requires: PyQt5, h5py, numpy
  pip install PyQt5 h5py numpy

Drag & drop: You can drag a .h5/.hdf5 file onto the window to open it.
"""
from __future__ import annotations
import sys
import os
from typing import Optional, Tuple, List

import numpy as np
import h5py

from PyQt5.QtCore import (
    Qt, QAbstractTableModel, QModelIndex, QVariant, QSize
)
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QFileDialog, QTreeWidget, QTreeWidgetItem, QWidget,
    QVBoxLayout, QHBoxLayout, QLabel, QSplitter, QTableView, QTableWidget,
    QTableWidgetItem, QGroupBox, QFormLayout, QAction, QSpinBox, QPushButton,
    QAbstractItemView, QLineEdit, QMessageBox
)


# ----------------------------- Table Model ----------------------------------
class NumpyTableModel(QAbstractTableModel):
    """A minimalist table model for showing a 2D numpy array or list-like.
    Supports large arrays by reading a provided window (slice).
    """
    def __init__(self, array: np.ndarray):
        super().__init__()
        if array.ndim == 0:
            array = array.reshape((1, 1))
        elif array.ndim == 1:
            array = array.reshape((array.shape[0], 1))
        elif array.ndim > 2:
            raise ValueError("NumpyTableModel expects a 1D/2D array slice")
        self._array = array

    # Required Qt model methods
    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else int(self._array.shape[0])

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else int(self._array.shape[1])

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole):
        if not index.isValid():
            return QVariant()
        if role == Qt.DisplayRole:
            try:
                val = self._array[index.row(), index.column()]
                # Render bytes as UTF-8 if possible
                if isinstance(val, (bytes, np.bytes_)):
                    try:
                        return val.decode('utf-8')
                    except Exception:
                        return repr(val)
                if isinstance(val, np.ndarray):
                    return str(val)
                return str(val)
            except Exception as e:
                return f"<err: {e}>"
        return QVariant()

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.DisplayRole):
        if role != Qt.DisplayRole:
            return QVariant()
        if orientation == Qt.Horizontal:
            return str(section)
        return str(section)


# -------------------------- Utility functions -------------------------------

def human_shape(shape: Tuple[int, ...]) -> str:
    return "×".join(str(s) for s in shape)


def is_dataset(obj) -> bool:
    return isinstance(obj, h5py.Dataset)


def is_group(obj) -> bool:
    return isinstance(obj, h5py.Group) and not isinstance(obj, h5py.File)


# ------------------------------- Main UI ------------------------------------
class HDF5Viewer(QMainWindow):
    PAGE_ROWS = 200  # rows per page in preview
    PAGE_COLS = 50   # cols per page in preview

    def __init__(self, path: Optional[str] = None):
        super().__init__()
        self.setAcceptDrops(True)
        self.setWindowTitle("HDF5 Viewer")
        self.resize(1200, 800)

        # State
        self.h5: Optional[h5py.File] = None
        self.current_path: Optional[str] = None

        # Menus
        open_act = QAction("Open…", self)
        open_act.triggered.connect(self.open_file_dialog)
        close_act = QAction("Close file", self)
        close_act.triggered.connect(self.close_file)
        quit_act = QAction("Quit", self)
        quit_act.triggered.connect(self.close)
        self.menuBar().addMenu("File").addActions([open_act, close_act, quit_act])

        # Left: Tree
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Name", "Type", "Shape / Dtype"])
        self.tree.itemSelectionChanged.connect(self.on_tree_selection)
        self.tree.setAlternatingRowColors(True)
        self.tree.setUniformRowHeights(True)

        # Right: dataset preview and meta
        right = QWidget()
        rlayout = QVBoxLayout(right)

        # Controls for slicing/paging
        ctrl_box = QGroupBox("View controls")
        ctrl_layout = QHBoxLayout(ctrl_box)
        self.index_edit = QLineEdit()
        self.index_edit.setPlaceholderText("Advanced index for >2D, e.g. 0, :, : or :, 5, :")
        self.apply_index_btn = QPushButton("Apply index")
        self.apply_index_btn.clicked.connect(self.apply_index)
        ctrl_layout.addWidget(QLabel("Index:"))
        ctrl_layout.addWidget(self.index_edit, 1)
        ctrl_layout.addWidget(self.apply_index_btn)

        # Paging controls
        self.row_offset = QSpinBox(); self.row_offset.setMaximum(10**9)
        self.col_offset = QSpinBox(); self.col_offset.setMaximum(10**9)
        self.row_offset.valueChanged.connect(self.refresh_preview)
        self.col_offset.valueChanged.connect(self.refresh_preview)
        ctrl_layout.addWidget(QLabel("Row offset"))
        ctrl_layout.addWidget(self.row_offset)
        ctrl_layout.addWidget(QLabel("Col offset"))
        ctrl_layout.addWidget(self.col_offset)

        rlayout.addWidget(ctrl_box)

        # Table view for data
        self.table = QTableView()
        self.table.setSelectionBehavior(QAbstractItemView.SelectItems)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.horizontalHeader().setStretchLastSection(True)
        rlayout.addWidget(self.table, 1)

        # Meta + attributes
        meta_box = QGroupBox("Dataset / Group info")
        meta_layout = QFormLayout(meta_box)
        self.path_label = QLabel("—")
        self.type_label = QLabel("—")
        self.shape_label = QLabel("—")
        self.dtype_label = QLabel("—")
        meta_layout.addRow("Path", self.path_label)
        meta_layout.addRow("Type", self.type_label)
        meta_layout.addRow("Shape", self.shape_label)
        meta_layout.addRow("Dtype", self.dtype_label)

        self.attr_table = QTableWidget(0, 2)
        self.attr_table.setHorizontalHeaderLabels(["Attribute", "Value"])
        self.attr_table.horizontalHeader().setStretchLastSection(True)
        self.attr_table.setAlternatingRowColors(True)

        rlayout.addWidget(meta_box)
        rlayout.addWidget(QLabel("Attributes"))
        rlayout.addWidget(self.attr_table, 1)

        # Splitter
        splitter = QSplitter()
        splitter.addWidget(self.tree)
        splitter.addWidget(right)
        splitter.setSizes([350, 850])
        self.setCentralWidget(splitter)

        # If a path was provided, open it
        if path:
            self.load_file(path)

    # --------------------------- Drag & Drop ---------------------------------
    def dragEnterEvent(self, event):
        md = event.mimeData()
        if md.hasUrls():
            for url in md.urls():
                if url.isLocalFile() and url.toLocalFile().lower().endswith((".h5", ".hdf5")):
                    event.acceptProposedAction()
                    return
        event.ignore()

    def dropEvent(self, event):
        md = event.mimeData()
        paths = []
        if md.hasUrls():
            for url in md.urls():
                if url.isLocalFile():
                    p = url.toLocalFile()
                    if p.lower().endswith((".h5", ".hdf5")):
                        paths.append(p)
        if paths:
            try:
                self.load_file(paths[0])
            except Exception as e:
                QMessageBox.critical(self, "Open failed", str(e))
            event.acceptProposedAction()
        else:
            event.ignore()

    # ----------------------------- File I/O ---------------------------------
    def open_file_dialog(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open HDF5 file", os.getcwd(),
                                              "HDF5 files (*.h5 *.hdf5);;All files (*.*)")
        if path:
            self.load_file(path)

    def close_file(self):
        self.tree.clear()
        self.table.setModel(None)
        self.attr_table.setRowCount(0)
        self.path_label.setText("—"); self.type_label.setText("—")
        self.shape_label.setText("—"); self.dtype_label.setText("—")
        if self.h5 is not None:
            try:
                self.h5.close()
            except Exception:
                pass
            self.h5 = None
        self.setWindowTitle("HDF5 Viewer")

    def load_file(self, path: str):
        try:
            self.close_file()
            self.h5 = h5py.File(path, 'r')
        except Exception as e:
            QMessageBox.critical(self, "Open failed", f"Could not open file:\n{e}")
            return

        self.setWindowTitle(f"HDF5 Viewer — {os.path.basename(path)}")
        self.populate_tree()

    # ------------------------------ Tree ------------------------------------
    def populate_tree(self):
        assert self.h5 is not None
        self.tree.clear()

        def add_item(name: str, obj):
            # name is full path without leading '/'; display basename
            display = "/" if name == "" else name.split('/')[-1]
            node_type = "Dataset" if is_dataset(obj) else "Group"
            if is_dataset(obj):
                shape = human_shape(obj.shape)
                dt = str(obj.dtype)
                extra = f"{shape} / {dt}"
            else:
                extra = ""
            item = QTreeWidgetItem([display, node_type, extra])
            item.setData(0, Qt.UserRole, "/" + name)
            if name == "":
                self.tree.addTopLevelItem(item)
            else:
                # ensure parent exists: we'll add children in-order using visititems
                parent_path = "/" + "/".join(name.split('/')[:-1]) if '/' in name else "/"
                parent_item = self.find_item_by_path(parent_path)
                if parent_item is not None:
                    parent_item.addChild(item)
                else:
                    self.tree.addTopLevelItem(item)

        # Create root explicitly
        root_item = QTreeWidgetItem(["/", "File", ""])
        root_item.setData(0, Qt.UserRole, "/")
        self.tree.addTopLevelItem(root_item)

        # Walk file
        self.h5.visititems(lambda name, obj: add_item(name, obj))
        self.tree.expandToDepth(1)

    def find_item_by_path(self, path: str) -> Optional[QTreeWidgetItem]:
        it = QTreeWidgetItemIteratorSafe(self.tree)
        while it.value():
            item = it.value()
            if item.data(0, Qt.UserRole) == path:
                return item
            it += 1
        return None

    # ------------------------- Selection handling ---------------------------
    def on_tree_selection(self):
        items = self.tree.selectedItems()
        if not items or self.h5 is None:
            return
        item = items[0]
        path = item.data(0, Qt.UserRole)
        self.current_path = path
        obj = self.h5[path]

        # Meta info
        if is_dataset(obj):
            self.type_label.setText("Dataset")
            self.shape_label.setText(human_shape(obj.shape))
            self.dtype_label.setText(str(obj.dtype))
        elif is_group(obj):
            self.type_label.setText("Group")
            self.shape_label.setText("—")
            self.dtype_label.setText("—")
        else:
            self.type_label.setText(type(obj).__name__)
        self.path_label.setText(path)

        # Attributes
        self.populate_attrs(obj)

        # Data preview if dataset
        if is_dataset(obj):
            self.prepare_preview(obj)
        else:
            self.table.setModel(None)

    def populate_attrs(self, obj):
        attrs = list(obj.attrs.items())
        self.attr_table.setRowCount(len(attrs))
        for r, (k, v) in enumerate(attrs):
            self.attr_table.setItem(r, 0, QTableWidgetItem(str(k)))
            try:
                if isinstance(v, (bytes, np.bytes_)):
                    try:
                        val = v.decode('utf-8')
                    except Exception:
                        val = repr(v)
                else:
                    val = np.array(v).tolist() if isinstance(v, np.ndarray) else str(v)
            except Exception as e:
                val = f"<err: {e}>"
            self.attr_table.setItem(r, 1, QTableWidgetItem(str(val)))

    # --------------------------- Preview logic ------------------------------
    def prepare_preview(self, dset: h5py.Dataset, index_expr: Optional[str] = None):
        # Reset paging
        self.row_offset.blockSignals(True)
        self.col_offset.blockSignals(True)
        self.row_offset.setValue(0)
        self.col_offset.setValue(0)
        self.row_offset.blockSignals(False)
        self.col_offset.blockSignals(False)

        self.index_edit.blockSignals(True)
        self.index_edit.setText(index_expr or ("" if dset.ndim <= 2 else ":, :" if dset.ndim == 2 else ", ".join([":" for _ in range(dset.ndim)])))
        self.index_edit.blockSignals(False)

        self.refresh_preview()

    def parse_index(self, text: str, ndim: int):
        if not text.strip():
            return tuple(slice(None) for _ in range(ndim))
        # Build a tuple of slices/ints using numpy.s_ evaluator in a safe namespace
        try:
            idx = eval(f"np.s_[{text}]", {"np": np})
        except Exception as e:
            raise ValueError(f"Bad index: {e}")
        # Ensure tuple length matches ndim
        if not isinstance(idx, tuple):
            idx = (idx,)
        if len(idx) != ndim:
            raise ValueError(f"Index dims {len(idx)} != dataset ndim {ndim}")
        return idx

    def refresh_preview(self):
        if self.h5 is None or self.current_path is None:
            return
        obj = self.h5[self.current_path]
        if not is_dataset(obj):
            self.table.setModel(None)
            return

        try:
            idx = self.parse_index(self.index_edit.text(), obj.ndim)
        except Exception as e:
            self.table.setModel(None)
            QMessageBox.warning(self, "Index error", str(e))
            return

        # After applying index, bring result to 2D for viewing
        try:
            arr = obj[idx]
        except Exception as e:
            self.table.setModel(None)
            QMessageBox.critical(self, "Read failed", f"Failed reading dataset slice:\n{e}")
            return

        arr = np.asarray(arr)
        # If result has more than 2 dims, collapse trailing dims into 2D by reshaping
        if arr.ndim == 0:
            arr2d = arr.reshape(1, 1)
        elif arr.ndim == 1:
            arr2d = arr.reshape(arr.shape[0], 1)
        elif arr.ndim >= 2:
            # Show a window (paging) over the first two axes; flatten the rest
            # If >2D after indexing, flatten remaining dims into columns
            if arr.ndim > 2:
                new_cols = int(np.prod(arr.shape[1:]))
                try:
                    arr2d = arr.reshape(arr.shape[0], new_cols)
                except Exception:
                    arr2d = arr.reshape(arr.shape[0], -1)
            else:
                arr2d = arr
        else:
            arr2d = arr

        r0 = int(self.row_offset.value())
        c0 = int(self.col_offset.value())
        r1 = min(r0 + self.PAGE_ROWS, arr2d.shape[0])
        c1 = min(c0 + self.PAGE_COLS, arr2d.shape[1])
        window = arr2d[r0:r1, c0:c1]

        model = NumpyTableModel(window)
        self.table.setModel(model)

    def apply_index(self):
        if self.h5 is None or self.current_path is None:
            return
        obj = self.h5[self.current_path]
        if not is_dataset(obj):
            return
        self.refresh_preview()


# Safe iterator over QTreeWidgetItems
class QTreeWidgetItemIteratorSafe:
    def __init__(self, tree: QTreeWidget):
        from PyQt5.QtWidgets import QTreeWidgetItemIterator
        self._it = QTreeWidgetItemIterator(tree)

    def value(self) -> Optional[QTreeWidgetItem]:
        return self._it.value()

    def __iadd__(self, other: int):
        self._it.__iadd__(other)
        return self


def main():
    app = QApplication(sys.argv)
    path = sys.argv[1] if len(sys.argv) > 1 else None
    win = HDF5Viewer(path)
    win.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
