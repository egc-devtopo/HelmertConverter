"""
Dialogue de gestion des conversions Helmert.
Permet d'activer/désactiver ou supprimer définitivement une conversion.
"""

from qgis.PyQt.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QLabel, QHeaderView, QAbstractItemView, QMessageBox,
    QCheckBox, QTextEdit, QGroupBox, QWidget
)
from qgis.PyQt.QtCore import Qt, pyqtSignal
from qgis.PyQt.QtGui import QColor, QFont, QBrush

from .converter import emq_quality, EMQ_COLORS, EMQ_LABELS
from . import data_manager


class ManageDialog(QDialog):
    conversions_changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Gérer les conversions Helmert")
        self.setMinimumSize(900, 500)
        self.conversions = data_manager.load_conversions()
        self._build_ui()
        self._populate_table()

    def _build_ui(self):
        layout = QVBoxLayout(self)

        # Title
        title = QLabel("Jeux de paramètres Helmert 2D disponibles")
        font = QFont()
        font.setBold(True)
        font.setPointSize(11)
        title.setFont(font)
        layout.addWidget(title)

        subtitle = QLabel(
            "Décochez pour masquer une conversion, ou supprimez-la définitivement si elle est incorrecte."
        )
        subtitle.setWordWrap(True)
        layout.addWidget(subtitle)

        # Table
        self.table = QTableWidget()
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels([
            "Actif", "Zone", "Direction", "N pts", "EMQ (cm)", "Qualité", "Fichier source"
        ])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Fixed)
        self.table.setColumnWidth(0, 50)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Fixed)
        self.table.setColumnWidth(3, 50)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Fixed)
        self.table.setColumnWidth(4, 80)
        self.table.horizontalHeader().setSectionResizeMode(5, QHeaderView.Fixed)
        self.table.setColumnWidth(5, 120)
        self.table.itemSelectionChanged.connect(self._on_selection_changed)
        layout.addWidget(self.table)

        # Notes area
        notes_group = QGroupBox("Notes")
        notes_layout = QVBoxLayout(notes_group)
        self.notes_edit = QTextEdit()
        self.notes_edit.setMaximumHeight(70)
        self.notes_edit.setPlaceholderText("Ajoutez des notes sur la conversion sélectionnée...")
        self.notes_edit.textChanged.connect(self._on_notes_changed)
        notes_layout.addWidget(self.notes_edit)
        layout.addWidget(notes_group)

        # Buttons
        btn_layout = QHBoxLayout()

        self.btn_delete = QPushButton("Supprimer définitivement")
        self.btn_delete.setStyleSheet("QPushButton { color: white; background-color: #e74c3c; } "
                                      "QPushButton:hover { background-color: #c0392b; } "
                                      "QPushButton:disabled { background-color: #bdc3c7; }")
        self.btn_delete.setEnabled(False)
        self.btn_delete.clicked.connect(self._delete_selected)
        btn_layout.addWidget(self.btn_delete)

        btn_layout.addStretch()

        btn_close = QPushButton("Fermer")
        btn_close.clicked.connect(self.accept)
        btn_layout.addWidget(btn_close)

        layout.addLayout(btn_layout)

        # Legend
        legend_layout = QHBoxLayout()
        legend_layout.addWidget(QLabel("Qualité :"))
        for key in ('excellent', 'bon', 'moyen', 'faible', 'mauvais'):
            lbl = QLabel(EMQ_LABELS[key])
            lbl.setStyleSheet(
                f"background-color: {EMQ_COLORS[key]}; color: white; "
                f"padding: 2px 6px; border-radius: 3px; font-size: 10px;"
            )
            legend_layout.addWidget(lbl)
        legend_layout.addStretch()
        layout.addLayout(legend_layout)

    def _populate_table(self):
        self.table.setRowCount(0)
        self._checkboxes = {}

        for row_idx, conv in enumerate(self.conversions):
            self.table.insertRow(row_idx)

            # Column 0: Active checkbox
            chk = QCheckBox()
            chk.setChecked(conv.get('enabled', True))
            chk.setProperty('conv_id', conv['id'])
            chk.toggled.connect(self._on_toggle)
            # Center it in cell
            chk_widget_layout = QHBoxLayout()
            chk_widget_layout.addWidget(chk)
            chk_widget_layout.setAlignment(Qt.AlignCenter)
            chk_widget_layout.setContentsMargins(0, 0, 0, 0)
            chk_widget = QWidget()
            chk_widget.setLayout(chk_widget_layout)
            self.table.setCellWidget(row_idx, 0, chk_widget)
            self._checkboxes[conv['id']] = chk

            # Column 1: Zone
            item_zone = QTableWidgetItem(conv['zone'])
            item_zone.setData(Qt.UserRole, conv['id'])
            self.table.setItem(row_idx, 1, item_zone)

            # Column 2: Direction
            direction = f"{conv.get('source_system','?')} → {conv.get('target_system','?')}"
            self.table.setItem(row_idx, 2, QTableWidgetItem(direction))

            # Column 3: N points
            n_pts = str(int(conv.get('n_points', 0)))
            item_n = QTableWidgetItem(n_pts)
            item_n.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row_idx, 3, item_n)

            # Column 4: EMQ
            emq = conv.get('emq_cm', 0)
            item_emq = QTableWidgetItem(f"{emq:.1f}")
            item_emq.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row_idx, 4, item_emq)

            # Column 5: Quality
            quality = emq_quality(emq)
            item_qual = QTableWidgetItem(quality.capitalize())
            item_qual.setTextAlignment(Qt.AlignCenter)
            color = EMQ_COLORS[quality]
            item_qual.setBackground(QBrush(QColor(color)))
            item_qual.setForeground(QBrush(QColor('white')))
            self.table.setItem(row_idx, 5, item_qual)

            # Column 6: Source file
            self.table.setItem(row_idx, 6, QTableWidgetItem(conv.get('source_file', '')))

            # Gray out disabled rows
            if not conv.get('enabled', True):
                for col in range(1, 7):
                    item = self.table.item(row_idx, col)
                    if item:
                        item.setForeground(QBrush(QColor('#95a5a6')))

    def _on_toggle(self, checked):
        chk = self.sender()
        conv_id = chk.property('conv_id')
        self.conversions = data_manager.toggle_conversion(self.conversions, conv_id, checked)
        self._current_conv_id = None
        self._populate_table()
        self.conversions_changed.emit()

    def _on_selection_changed(self):
        rows = self.table.selectedItems()
        if rows:
            conv_id = self.table.item(self.table.currentRow(), 1).data(Qt.UserRole)
            self.btn_delete.setEnabled(True)
            # Load notes
            for conv in self.conversions:
                if conv['id'] == conv_id:
                    self.notes_edit.blockSignals(True)
                    self.notes_edit.setPlainText(conv.get('notes', ''))
                    self.notes_edit.blockSignals(False)
                    self._current_conv_id = conv_id
                    break
        else:
            self.btn_delete.setEnabled(False)
            self._current_conv_id = None

    def _on_notes_changed(self):
        if hasattr(self, '_current_conv_id') and self._current_conv_id:
            notes = self.notes_edit.toPlainText()
            self.conversions = data_manager.update_notes(
                self.conversions, self._current_conv_id, notes
            )

    def _delete_selected(self):
        row = self.table.currentRow()
        if row < 0:
            return
        conv_id = self.table.item(row, 1).data(Qt.UserRole)
        conv_label = ""
        for conv in self.conversions:
            if conv['id'] == conv_id:
                conv_label = conv.get('label', conv_id)
                break

        reply = QMessageBox.question(
            self,
            "Confirmer la suppression",
            f"Supprimer définitivement la conversion :\n\n{conv_label}\n\n"
            f"Cette action est irréversible. Continuer ?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            self.conversions = data_manager.delete_conversion(self.conversions, conv_id)
            self._populate_table()
            self.conversions_changed.emit()
            QMessageBox.information(self, "Supprimé", f"La conversion '{conv_label}' a été supprimée.")
