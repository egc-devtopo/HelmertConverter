"""
Dialogue principal de conversion de coordonnées Helmert.
"""

from qgis.PyQt.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QLineEdit, QComboBox, QPushButton,
    QGroupBox, QTabWidget, QWidget, QFrame,
    QPlainTextEdit, QRadioButton, QButtonGroup,
    QMessageBox, QApplication, QProgressBar
)
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QDoubleValidator, QFont

from qgis.core import (
    QgsProject, QgsVectorLayer, QgsFeature, QgsGeometry,
    QgsPointXY, QgsField, QgsFields, QgsWkbTypes,
    QgsCoordinateReferenceSystem
)
from qgis.PyQt.QtCore import QVariant

from .converter import helmert_2d, formula_form_for, emq_quality, EMQ_COLORS, EMQ_LABELS
from . import data_manager
from .dialog_manage import ManageDialog


# CRS par système de destination
CRS_MAP = {
    'Lambert':  'EPSG:26194',   # Merchich / Sahara Nord
    'GPS':      'EPSG:26194',   # Merchich / Sahara Nord (système GPS local marocain)
    'Local':    '',
    'Cadastre': '',
}


def _crs_for(target_system):
    epsg = CRS_MAP.get(target_system, '')
    return QgsCoordinateReferenceSystem(epsg) if epsg else QgsCoordinateReferenceSystem()


def _geom_type_str(wkb_type):
    flat = QgsWkbTypes.flatType(wkb_type)
    return {
        QgsWkbTypes.Point:            'Point',
        QgsWkbTypes.MultiPoint:       'MultiPoint',
        QgsWkbTypes.LineString:       'LineString',
        QgsWkbTypes.MultiLineString:  'MultiLineString',
        QgsWkbTypes.Polygon:          'Polygon',
        QgsWkbTypes.MultiPolygon:     'MultiPolygon',
    }.get(flat, 'Point')


def transform_geometry(geom, a, b, Gx_src, Gy_src, Gx_dst, Gy_dst, formula_form):
    """Transforme tout type de géométrie QGIS par Helmert 2D."""

    def tr(pt):
        x, y = helmert_2d(pt.x(), pt.y(), a, b,
                          Gx_src, Gy_src, Gx_dst, Gy_dst,
                          formula_form=formula_form)
        return QgsPointXY(x, y)

    flat = QgsWkbTypes.flatType(geom.wkbType())

    if flat == QgsWkbTypes.Point:
        return QgsGeometry.fromPointXY(tr(geom.asPoint()))

    elif flat == QgsWkbTypes.MultiPoint:
        return QgsGeometry.fromMultiPointXY([tr(p) for p in geom.asMultiPoint()])

    elif flat == QgsWkbTypes.LineString:
        return QgsGeometry.fromPolylineXY([tr(p) for p in geom.asPolyline()])

    elif flat == QgsWkbTypes.MultiLineString:
        return QgsGeometry.fromMultiPolylineXY(
            [[tr(p) for p in line] for line in geom.asMultiPolyline()])

    elif flat == QgsWkbTypes.Polygon:
        return QgsGeometry.fromPolygonXY(
            [[tr(p) for p in ring] for ring in geom.asPolygon()])

    elif flat == QgsWkbTypes.MultiPolygon:
        return QgsGeometry.fromMultiPolygonXY(
            [[[tr(p) for p in ring] for ring in poly]
             for poly in geom.asMultiPolygon()])

    return QgsGeometry(geom)  # fallback : inchangé


class ConvertDialog(QDialog):
    def __init__(self, iface, parent=None):
        super().__init__(parent)
        self.iface = iface
        self.setWindowTitle("Helmert Converter — ELFADILY GEOCONSEIL")
        self.setMinimumSize(600, 520)
        # Permettre l'interaction avec QGIS pendant que le dialog est ouvert
        self.setWindowFlags(self.windowFlags() | Qt.WindowStaysOnTopHint)
        self.conversions = data_manager.load_conversions()
        # État interne
        self._single_result = None    # (x_dst, y_dst, conv)
        self._bulk_results  = None    # [(x_dst, y_dst), ...] parallèle aux lignes valides
        self._bulk_conv     = None
        self._build_ui()
        self._refresh_zones()

    # ------------------------------------------------------------------ #
    #  UI                                                                  #
    # ------------------------------------------------------------------ #

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(6)

        hdr = QLabel("Transformation de Helmert 2D")
        f = QFont(); f.setBold(True); f.setPointSize(12)
        hdr.setFont(f); hdr.setAlignment(Qt.AlignCenter)
        layout.addWidget(hdr)

        # ── Sélection transformation (partagée) ──
        sel = QGroupBox("Transformation")
        sg = QGridLayout(sel); sg.setColumnStretch(1, 1)

        sg.addWidget(QLabel("Zone :"), 0, 0)
        self.combo_zone = QComboBox()
        self.combo_zone.currentTextChanged.connect(self._on_zone_changed)
        sg.addWidget(self.combo_zone, 0, 1)

        sg.addWidget(QLabel("Transformation :"), 1, 0)
        self.combo_conv = QComboBox()
        self.combo_conv.currentIndexChanged.connect(self._on_conv_changed)
        sg.addWidget(self.combo_conv, 1, 1)

        layout.addWidget(sel)

        self.lbl_quality = QLabel()
        self.lbl_quality.setAlignment(Qt.AlignCenter)
        self.lbl_quality.setMinimumHeight(26)
        layout.addWidget(self.lbl_quality)

        # ── Onglets ──
        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_single_tab(), "Point unique")
        self.tabs.addTab(self._build_bulk_tab(),   "Lot de points")
        self.tabs.addTab(self._build_layer_tab(),  "Couche active")
        layout.addWidget(self.tabs)

        # ── Bas ──
        sep = QFrame(); sep.setFrameShape(QFrame.HLine)
        layout.addWidget(sep)

        bot = QHBoxLayout()
        btn_manage = QPushButton("Gérer les conversions...")
        btn_manage.clicked.connect(self._open_manage)
        bot.addWidget(btn_manage)
        bot.addStretch()
        btn_close = QPushButton("Fermer")
        btn_close.clicked.connect(self.close)
        bot.addWidget(btn_close)
        layout.addLayout(bot)

    # ── Tab 1 : Point unique ──────────────────────────────────────────── #

    def _build_single_tab(self):
        w = QWidget(); lay = QVBoxLayout(w); lay.setSpacing(8)

        src = QGroupBox("Coordonnées source")
        sg = QGridLayout(src)
        dbl = QDoubleValidator(); dbl.setDecimals(6)

        self.lbl_x_src = QLabel("X :")
        sg.addWidget(self.lbl_x_src, 0, 0)
        self.edit_x = QLineEdit()
        self.edit_x.setValidator(dbl)
        self.edit_x.setPlaceholderText("ex. 459123.456")
        self.edit_x.returnPressed.connect(self._convert_point)
        sg.addWidget(self.edit_x, 0, 1)

        self.lbl_y_src = QLabel("Y :")
        sg.addWidget(self.lbl_y_src, 1, 0)
        self.edit_y = QLineEdit()
        self.edit_y.setValidator(dbl)
        self.edit_y.setPlaceholderText("ex. 624567.890")
        self.edit_y.returnPressed.connect(self._convert_point)
        sg.addWidget(self.edit_y, 1, 1)

        lay.addWidget(src)

        self.btn_convert1 = QPushButton("Convertir")
        self.btn_convert1.setMinimumHeight(34)
        self.btn_convert1.setStyleSheet(
            "QPushButton{background:#2980b9;color:white;font-weight:bold;border-radius:4px;}"
            "QPushButton:hover{background:#1a6a9a;}")
        self.btn_convert1.clicked.connect(self._convert_point)
        lay.addWidget(self.btn_convert1)

        dst = QGroupBox("Résultat")
        dg = QGridLayout(dst)

        self.lbl_x_dst = QLabel("X :")
        dg.addWidget(self.lbl_x_dst, 0, 0)
        self.edit_x_res = QLineEdit(); self.edit_x_res.setReadOnly(True)
        self.edit_x_res.setStyleSheet("background:#ecf0f1;font-weight:bold;")
        dg.addWidget(self.edit_x_res, 0, 1)
        b = QPushButton("Copier"); b.setMaximumWidth(65)
        b.clicked.connect(lambda: self._copy(self.edit_x_res.text()))
        dg.addWidget(b, 0, 2)

        self.lbl_y_dst = QLabel("Y :")
        dg.addWidget(self.lbl_y_dst, 1, 0)
        self.edit_y_res = QLineEdit(); self.edit_y_res.setReadOnly(True)
        self.edit_y_res.setStyleSheet("background:#ecf0f1;font-weight:bold;")
        dg.addWidget(self.edit_y_res, 1, 1)
        b2 = QPushButton("Copier"); b2.setMaximumWidth(65)
        b2.clicked.connect(lambda: self._copy(self.edit_y_res.text()))
        dg.addWidget(b2, 1, 2)

        lay.addWidget(dst)

        self.btn_add_single = QPushButton("Ajouter au projet QGIS")
        self.btn_add_single.setEnabled(False)
        self.btn_add_single.setStyleSheet(
            "QPushButton{background:#8e44ad;color:white;font-weight:bold;border-radius:4px;}"
            "QPushButton:hover{background:#6c3483;}"
            "QPushButton:disabled{background:#bdc3c7;}")
        self.btn_add_single.clicked.connect(self._add_single_to_project)
        lay.addWidget(self.btn_add_single)

        lay.addStretch()
        return w

    # ── Tab 2 : Lot de points ─────────────────────────────────────────── #

    def _build_bulk_tab(self):
        w = QWidget(); lay = QVBoxLayout(w); lay.setSpacing(6)

        sep_g = QGroupBox("Séparateur")
        sl = QHBoxLayout(sep_g)
        self._sep_group = QButtonGroup(self)
        self._sep_map = {}
        for i, (lbl, ch) in enumerate([("Espace", ' '), ("Tabulation", '\t'),
                                        ("Virgule", ','), ("Point-virgule", ';')]):
            rb = QRadioButton(lbl)
            if i == 0: rb.setChecked(True)
            self._sep_group.addButton(rb, i)
            self._sep_map[i] = ch
            sl.addWidget(rb)
        sl.addStretch()
        lay.addWidget(sep_g)

        io = QHBoxLayout(); io.setSpacing(8)

        # Entrée
        inb = QVBoxLayout()
        inb.addWidget(QLabel("Entrée  (X<sep>Y, un point par ligne) :"))
        self.text_in = QPlainTextEdit()
        self.text_in.setPlaceholderText("459123.456 624567.890\n459200.000 624600.000\n...")
        self.text_in.setFont(QFont("Courier New", 9))
        inb.addWidget(self.text_in)
        bc = QPushButton("Effacer"); bc.setMaximumWidth(80)
        bc.clicked.connect(self.text_in.clear)
        bc.setStyleSheet("color:#7f8c8d;")
        inb.addWidget(bc, alignment=Qt.AlignRight)
        io.addLayout(inb)

        # Bouton central
        mid = QVBoxLayout(); mid.addStretch()
        btn_go = QPushButton("▶")
        btn_go.setMinimumSize(36, 60)
        btn_go.setToolTip("Convertir le lot")
        btn_go.setStyleSheet(
            "QPushButton{background:#27ae60;color:white;font-size:16px;"
            "font-weight:bold;border-radius:4px;}"
            "QPushButton:hover{background:#1e8449;}")
        btn_go.clicked.connect(self._convert_bulk)
        mid.addWidget(btn_go); mid.addStretch()
        io.addLayout(mid)

        # Sortie
        outb = QVBoxLayout()
        outb.addWidget(QLabel("Résultat :"))
        self.text_out = QPlainTextEdit(); self.text_out.setReadOnly(True)
        self.text_out.setFont(QFont("Courier New", 9))
        self.text_out.setStyleSheet("background:#ecf0f1;")
        outb.addWidget(self.text_out)
        bca = QPushButton("Copier tout"); bca.setMaximumWidth(90)
        bca.clicked.connect(lambda: self._copy(self.text_out.toPlainText()))
        outb.addWidget(bca, alignment=Qt.AlignRight)
        io.addLayout(outb)

        lay.addLayout(io)

        self.lbl_bulk_status = QLabel()
        self.lbl_bulk_status.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.lbl_bulk_status)

        self.btn_create_bulk = QPushButton("Créer couche QGIS depuis le résultat")
        self.btn_create_bulk.setEnabled(False)
        self.btn_create_bulk.setStyleSheet(
            "QPushButton{background:#8e44ad;color:white;font-weight:bold;border-radius:4px;}"
            "QPushButton:hover{background:#6c3483;}"
            "QPushButton:disabled{background:#bdc3c7;}")
        self.btn_create_bulk.clicked.connect(self._create_bulk_layer)
        lay.addWidget(self.btn_create_bulk)

        return w

    # ── Tab 3 : Couche active ─────────────────────────────────────────── #

    def _build_layer_tab(self):
        w = QWidget(); lay = QVBoxLayout(w); lay.setSpacing(8)

        info = QLabel(
            "Sélectionnez une couche vecteur chargée dans QGIS (points, lignes ou polygones).\n"
            "Toutes les entités (ou la sélection active) seront transformées."
        )
        info.setWordWrap(True)
        info.setStyleSheet("color:#555; font-style:italic;")
        lay.addWidget(info)

        # Couche
        lyr_g = QGroupBox("Couche source")
        lg = QGridLayout(lyr_g)

        lg.addWidget(QLabel("Couche :"), 0, 0)
        self.combo_layer = QComboBox()
        lg.addWidget(self.combo_layer, 0, 1)
        btn_ref = QPushButton("Actualiser"); btn_ref.setMaximumWidth(80)
        btn_ref.clicked.connect(self._refresh_project_layers)
        lg.addWidget(btn_ref, 0, 2)

        # Entités à traiter
        self._feat_group = QButtonGroup(self)
        rb_all = QRadioButton("Toutes les entités"); rb_all.setChecked(True)
        rb_sel = QRadioButton("Sélection uniquement")
        self._feat_group.addButton(rb_all, 0)
        self._feat_group.addButton(rb_sel, 1)
        feat_lay = QHBoxLayout()
        feat_lay.addWidget(rb_all); feat_lay.addWidget(rb_sel)
        feat_lay.addStretch()
        lg.addLayout(feat_lay, 1, 0, 1, 3)

        lay.addWidget(lyr_g)

        self.btn_convert_lyr = QPushButton("Convertir et créer couche")
        self.btn_convert_lyr.setMinimumHeight(36)
        self.btn_convert_lyr.setStyleSheet(
            "QPushButton{background:#27ae60;color:white;font-weight:bold;border-radius:4px;}"
            "QPushButton:hover{background:#1e8449;}"
            "QPushButton:disabled{background:#bdc3c7;}")
        self.btn_convert_lyr.clicked.connect(self._convert_layer)
        lay.addWidget(self.btn_convert_lyr)

        self.lyr_progress = QProgressBar()
        self.lyr_progress.setVisible(False)
        lay.addWidget(self.lyr_progress)

        self.lbl_lyr_status = QLabel()
        self.lbl_lyr_status.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.lbl_lyr_status)

        lay.addStretch()
        self._refresh_project_layers()
        return w

    # ------------------------------------------------------------------ #
    #  REFRESH                                                             #
    # ------------------------------------------------------------------ #

    def _refresh_zones(self):
        enabled = data_manager.get_enabled_conversions(self.conversions)
        zones = sorted(set(c['zone'] for c in enabled))
        self.combo_zone.blockSignals(True)
        self.combo_zone.clear()
        self.combo_zone.addItems(zones)
        self.combo_zone.blockSignals(False)
        self._on_zone_changed(self.combo_zone.currentText())

    def _on_zone_changed(self, zone):
        self.combo_conv.blockSignals(True)
        self.combo_conv.clear()
        for conv in data_manager.get_conversions_for_zone(self.conversions, zone):
            self.combo_conv.addItem(conv['label'], userData=conv)
        self.combo_conv.blockSignals(False)
        self._on_conv_changed()

    def _on_conv_changed(self, _=0):
        conv = self.combo_conv.currentData()
        self._update_quality(conv)
        self._update_labels(conv)

    def _update_quality(self, conv):
        if not conv:
            self.lbl_quality.setText(""); self.lbl_quality.setStyleSheet(""); return
        emq = conv.get('emq_cm', 0); q = emq_quality(emq)
        self.lbl_quality.setText(
            f"EMQ : {emq:.2f} cm — {EMQ_LABELS[q]}  |  {conv.get('n_points', 0)} points d'appui")
        self.lbl_quality.setStyleSheet(
            f"background:{EMQ_COLORS[q]};color:white;border-radius:4px;padding:3px;font-weight:bold;")

    def _update_labels(self, conv):
        if not conv: return
        src = conv.get('source_system', 'Source')
        dst = conv.get('target_system', 'Dest')
        self.lbl_x_src.setText(f"X {src} :")
        self.lbl_y_src.setText(f"Y {src} :")
        self.lbl_x_dst.setText(f"X {dst} :")
        self.lbl_y_dst.setText(f"Y {dst} :")

    def _refresh_project_layers(self):
        self.combo_layer.clear()
        for lyr in QgsProject.instance().mapLayers().values():
            if isinstance(lyr, QgsVectorLayer) and lyr.geometryType() in (
                    QgsWkbTypes.PointGeometry,
                    QgsWkbTypes.LineGeometry,
                    QgsWkbTypes.PolygonGeometry):
                self.combo_layer.addItem(lyr.name(), userData=lyr)
        # Pré-sélectionner la couche active si elle est vecteur
        active = self.iface.activeLayer()
        if active and isinstance(active, QgsVectorLayer):
            idx = self.combo_layer.findText(active.name())
            if idx >= 0:
                self.combo_layer.setCurrentIndex(idx)

    # ------------------------------------------------------------------ #
    #  CONVERSION                                                          #
    # ------------------------------------------------------------------ #

    def _get_conv(self):
        conv = self.combo_conv.currentData()
        if not conv:
            QMessageBox.warning(self, "Erreur", "Aucune transformation sélectionnée.")
        return conv

    def _apply(self, conv, x, y):
        form = formula_form_for(conv.get('source_system', 'Lambert'))
        return helmert_2d(x, y, conv['a'], conv['b'],
                          conv['Gx_src'], conv['Gy_src'],
                          conv['Gx_dst'], conv['Gy_dst'],
                          formula_form=form)

    # Tab 1
    def _convert_point(self):
        conv = self._get_conv()
        if not conv: return
        try:
            x = float(self.edit_x.text().replace(',', '.'))
            y = float(self.edit_y.text().replace(',', '.'))
        except ValueError:
            QMessageBox.warning(self, "Erreur", "Coordonnées invalides."); return
        xr, yr = self._apply(conv, x, y)
        self.edit_x_res.setText(f"{xr:.3f}")
        self.edit_y_res.setText(f"{yr:.3f}")
        self._single_result = (x, y, xr, yr, conv)
        self.btn_add_single.setEnabled(True)

    def _add_single_to_project(self):
        if not self._single_result: return
        x_src, y_src, xr, yr, conv = self._single_result
        src = conv.get('source_system', 'src')
        dst = conv.get('target_system', 'dst')
        crs = _crs_for(dst)

        lyr = QgsVectorLayer(f"Point?crs={crs.authid()}", f"Helmert_{conv['zone']}_{dst}", "memory")
        pr = lyr.dataProvider()
        flds = QgsFields()
        for name, typ in [(f'X_{src}', QVariant.Double), (f'Y_{src}', QVariant.Double),
                           (f'X_{dst}', QVariant.Double), (f'Y_{dst}', QVariant.Double)]:
            flds.append(QgsField(name, typ, 'double', 15, 3))
        pr.addAttributes(flds); lyr.updateFields()

        feat = QgsFeature(lyr.fields())
        feat.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(xr, yr)))
        feat.setAttributes([x_src, y_src, xr, yr])
        pr.addFeature(feat)
        lyr.updateExtents()
        QgsProject.instance().addMapLayer(lyr)

    # Tab 2
    def _convert_bulk(self):
        conv = self._get_conv()
        if not conv: return

        sep = self._sep_map.get(self._sep_group.checkedId(), ' ')
        lines = self.text_in.toPlainText().splitlines()
        results, pts, ok, errors = [], [], 0, 0

        for line in lines:
            line = line.strip()
            if not line:
                results.append(''); pts.append(None); continue
            tokens = line.split() if sep == ' ' else [p.strip() for p in line.split(sep) if p.strip()]
            if len(tokens) < 2:
                results.append(f"# ERREUR: {line}"); pts.append(None); errors += 1; continue
            try:
                x, y = float(tokens[0].replace(',', '.')), float(tokens[1].replace(',', '.'))
                xr, yr = self._apply(conv, x, y)
                results.append(f"{xr:.3f}{sep}{yr:.3f}")
                pts.append((x, y, xr, yr))
                ok += 1
            except ValueError:
                results.append(f"# ERREUR: {line}"); pts.append(None); errors += 1

        self.text_out.setPlainText('\n'.join(results))
        self._bulk_results = pts
        self._bulk_conv = conv

        msg = f"{ok} point(s) convertis"
        if errors: msg += f", {errors} erreur(s)"
        color = "#27ae60" if not errors else "#e67e22"
        self.lbl_bulk_status.setText(msg)
        self.lbl_bulk_status.setStyleSheet(f"color:{color};font-weight:bold;")
        self.btn_create_bulk.setEnabled(ok > 0)

    def _create_bulk_layer(self):
        if not self._bulk_results or not self._bulk_conv: return
        conv = self._bulk_conv
        src = conv.get('source_system', 'src')
        dst = conv.get('target_system', 'dst')
        crs = _crs_for(dst)

        lyr = QgsVectorLayer(f"Point?crs={crs.authid()}", f"Helmert_{conv['zone']}_{dst}_lot", "memory")
        pr = lyr.dataProvider()
        flds = QgsFields()
        for name, typ in [(f'X_{src}', QVariant.Double), (f'Y_{src}', QVariant.Double),
                           (f'X_{dst}', QVariant.Double), (f'Y_{dst}', QVariant.Double)]:
            flds.append(QgsField(name, typ, 'double', 15, 3))
        pr.addAttributes(flds); lyr.updateFields()

        feats = []
        for pt in self._bulk_results:
            if pt is None: continue
            x_src, y_src, xr, yr = pt
            feat = QgsFeature(lyr.fields())
            feat.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(xr, yr)))
            feat.setAttributes([x_src, y_src, xr, yr])
            feats.append(feat)
        pr.addFeatures(feats)
        lyr.updateExtents()
        QgsProject.instance().addMapLayer(lyr)

    # Tab 3
    def _convert_layer(self):
        conv = self._get_conv()
        if not conv: return

        lyr = self.combo_layer.currentData()
        if not lyr:
            QMessageBox.warning(self, "Erreur", "Aucune couche sélectionnée."); return

        selection_only = self._feat_group.checkedId() == 1
        features = list(lyr.selectedFeatures() if selection_only else lyr.getFeatures())
        if not features:
            QMessageBox.warning(self, "Erreur",
                "Aucune entité à convertir." +
                (" (pas de sélection active)" if selection_only else "")); return

        src = conv.get('source_system', 'src')
        dst = conv.get('target_system', 'dst')
        crs = _crs_for(dst)
        geom_type = _geom_type_str(lyr.wkbType())
        out_name = f"{lyr.name()}_helmert"

        out_lyr = QgsVectorLayer(
            f"{geom_type}?crs={crs.authid()}",
            out_name, "memory")
        pr = out_lyr.dataProvider()

        # Champs : copie des champs originaux + X_orig, Y_orig (centroïde source)
        new_fields = QgsFields()
        for f in lyr.fields():
            new_fields.append(f)
        new_fields.append(QgsField('X_orig', QVariant.Double, 'double', 15, 3))
        new_fields.append(QgsField('Y_orig', QVariant.Double, 'double', 15, 3))
        pr.addAttributes(new_fields); out_lyr.updateFields()

        form = formula_form_for(src)
        a, b = conv['a'], conv['b']
        Gxs, Gys = conv['Gx_src'], conv['Gy_src']
        Gxd, Gyd = conv['Gx_dst'], conv['Gy_dst']

        self.lyr_progress.setMaximum(len(features))
        self.lyr_progress.setValue(0)
        self.lyr_progress.setVisible(True)
        self.btn_convert_lyr.setEnabled(False)
        QApplication.processEvents()

        ok = errors = 0
        for i, feat in enumerate(features):
            try:
                orig_geom = feat.geometry()
                orig_centroid = orig_geom.centroid().asPoint()
                new_geom = transform_geometry(orig_geom, a, b, Gxs, Gys, Gxd, Gyd, form)
                new_feat = QgsFeature(new_fields)
                new_feat.setGeometry(new_geom)
                new_feat.setAttributes(
                    list(feat.attributes()) + [orig_centroid.x(), orig_centroid.y()])
                pr.addFeature(new_feat)
                ok += 1
            except Exception:
                errors += 1
            self.lyr_progress.setValue(i + 1)
            if i % 50 == 0:
                QApplication.processEvents()

        out_lyr.updateExtents()
        self.lyr_progress.setVisible(False)
        self.btn_convert_lyr.setEnabled(True)

        QgsProject.instance().addMapLayer(out_lyr)

        msg = f"{ok} entité(s) converties"
        if errors: msg += f", {errors} erreur(s)"
        color = "#27ae60" if not errors else "#e67e22"
        self.lbl_lyr_status.setText(msg)
        self.lbl_lyr_status.setStyleSheet(f"color:{color};font-weight:bold;")

    # ------------------------------------------------------------------ #
    #  UTILITAIRES                                                         #
    # ------------------------------------------------------------------ #

    def _copy(self, text):
        if text: QApplication.clipboard().setText(text)

    def _open_manage(self):
        dlg = ManageDialog(self)
        dlg.conversions_changed.connect(self._on_conversions_changed)
        dlg.exec_()

    def _on_conversions_changed(self):
        self.conversions = data_manager.load_conversions()
        self._refresh_zones()
