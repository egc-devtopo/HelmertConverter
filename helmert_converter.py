"""
Plugin QGIS : Helmert Converter
Conversion de coordonnées XY par transformation de Helmert 2D.
"""

import os
from qgis.PyQt.QtWidgets import QAction
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtCore import QCoreApplication, Qt


class HelmertConverterPlugin:
    def __init__(self, iface):
        self.iface = iface
        self.plugin_dir = os.path.dirname(__file__)
        self.action_convert = None
        self.action_manage = None
        self.dlg = None  # référence au dialog non-modal

    def tr(self, message):
        return QCoreApplication.translate('HelmertConverter', message)

    def initGui(self):
        icon_path = os.path.join(self.plugin_dir, 'icon.png')
        icon = QIcon(icon_path) if os.path.exists(icon_path) else QIcon()

        self.action_convert = QAction(
            icon, self.tr("Convertir des coordonnées"), self.iface.mainWindow())
        self.action_convert.setToolTip(
            self.tr("Helmert 2D — Convertir des coordonnées"))
        self.action_convert.triggered.connect(self.open_convert_dialog)

        self.action_manage = QAction(
            self.tr("Gérer les transformations..."), self.iface.mainWindow())
        self.action_manage.triggered.connect(self.open_manage_dialog)

        self.iface.addPluginToMenu(self.tr("Helmert Converter"), self.action_convert)
        self.iface.addPluginToMenu(self.tr("Helmert Converter"), self.action_manage)
        self.iface.addToolBarIcon(self.action_convert)

    def unload(self):
        self.iface.removePluginMenu(self.tr("Helmert Converter"), self.action_convert)
        self.iface.removePluginMenu(self.tr("Helmert Converter"), self.action_manage)
        self.iface.removeToolBarIcon(self.action_convert)
        if self.dlg:
            self.dlg.close()
            self.dlg = None

    def open_convert_dialog(self):
        if self.dlg is not None:
            # Dialog déjà ouvert : ramener au premier plan
            self.dlg.raise_()
            self.dlg.activateWindow()
            return
        from .dialog_convert import ConvertDialog
        self.dlg = ConvertDialog(self.iface, self.iface.mainWindow())
        self.dlg.setAttribute(Qt.WA_DeleteOnClose)
        self.dlg.destroyed.connect(self._on_dlg_closed)
        self.dlg.show()

    def _on_dlg_closed(self):
        self.dlg = None

    def open_manage_dialog(self):
        from .dialog_manage import ManageDialog
        dlg = ManageDialog(self.iface.mainWindow())
        dlg.exec_()
