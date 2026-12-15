##############
#  Asset Inventory & Asset Purger V1.3
#  Official Core Tool Module by Elvaerwyn_MH2 for MakeHuman 2
#  Changes for linux and baseclass dedicated behaviour by punkduck
#  V2.0: Side-by-side Thumbnail Inspector, Growing Trash Pile, Filter & Select All
##############

import os
import gc
from send2trash import send2trash
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QListWidget, QListWidgetItem, QMessageBox, QCheckBox, QDockWidget,
    QSplitter, QLineEdit, QComboBox, QGroupBox, QFrame
)


class MH2AssetPurgerPanel():
    def __init__(self, mh_app, mh_glob, pluginname):
        self.mh_app = mh_app
        self.mh_glob = mh_glob
        self.pluginname = pluginname
        self.mainwindow = self.mh_glob.MainWindow
        self.repo = self.mh_glob.pluginRepo
        self.dock = None
        self.panel = None

        self.installed_assets_cache = {}
        self.categories = []

    class Panel(QWidget):
        def __init__(self, parent):
            super().__init__()
            self.parent_ctrl = parent
            self.setObjectName("MH2AssetPurgerPanel")

            main_layout = QVBoxLayout(self)
            main_layout.setContentsMargins(8, 8, 8, 8)
            main_layout.setSpacing(6)

            # Header
            header_row = QHBoxLayout()
            title = QLabel("🗑️ Asset Inventory & Recycle Bin Purger")
            title.setStyleSheet("font-weight: bold; font-size: 13px;")
            header_row.addWidget(title)
            header_row.addStretch()

            self.btn_sync = QPushButton("🔄 Sync Inventory")
            self.btn_sync.setToolTip("Rescan user workspace folders for installed assets")
            self.btn_sync.clicked.connect(parent.sync_installed_to_cart)
            header_row.addWidget(self.btn_sync)
            main_layout.addLayout(header_row)

            # Main Horizontal Splitter (Left = Inventory List | Right = Preview + Growing Ditch Pile)
            splitter = QSplitter(Qt.Horizontal)

            # ==========================================
            # LEFT PANE: Filter + Inventory + Select All
            # ==========================================
            left_pane = QWidget()
            left_lay = QVBoxLayout(left_pane)
            left_lay.setContentsMargins(0, 0, 4, 0)
            left_lay.setSpacing(6)

            filter_row = QHBoxLayout()
            self.search_input = QLineEdit()
            self.search_input.setPlaceholderText("🔍 Filter assets...")
            self.search_input.textChanged.connect(parent.filter_inventory_list)
            filter_row.addWidget(self.search_input, 2)

            self.cat_combo = QComboBox()
            self.cat_combo.addItem("All Categories")
            self.cat_combo.currentIndexChanged.connect(parent.filter_inventory_list)
            filter_row.addWidget(self.cat_combo, 1)
            left_lay.addLayout(filter_row)

            select_row = QHBoxLayout()
            self.btn_select_all = QPushButton("☑️ Select All Visible")
            self.btn_select_all.clicked.connect(parent.select_all_visible)
            select_row.addWidget(self.btn_select_all)

            self.btn_clear_sel = QPushButton("⬜ Clear Selection")
            self.btn_clear_sel.clicked.connect(parent.clear_all_selections)
            select_row.addWidget(self.btn_clear_sel)
            left_lay.addLayout(select_row)

            self.cart_list_widget = QListWidget()
            self.cart_list_widget.setSelectionMode(QListWidget.MultiSelection)
            self.cart_list_widget.itemSelectionChanged.connect(parent.on_inventory_selection_changed)
            self.cart_list_widget.currentItemChanged.connect(parent.on_current_item_changed)
            left_lay.addWidget(self.cart_list_widget, 1)

            splitter.addWidget(left_pane)

            # ==================================================
            # RIGHT PANE: Thumbnail Inspector + Trash Pile Queue
            # ==================================================
            right_pane = QWidget()
            right_lay = QVBoxLayout(right_pane)
            right_lay.setContentsMargins(4, 0, 0, 0)
            right_lay.setSpacing(6)

            # 1. Thumbnail & Metadata Card
            preview_group = QGroupBox("Asset Visual Inspector")
            preview_group.setStyleSheet("QGroupBox { font-weight: bold; }")
            preview_lay = QVBoxLayout(preview_group)
            preview_lay.setContentsMargins(6, 10, 6, 6)
            preview_lay.setSpacing(6)

            self.thumb_preview = QLabel("Click an asset on the left\nto preview its thumbnail")
            self.thumb_preview.setAlignment(Qt.AlignCenter)
            self.thumb_preview.setMinimumHeight(150)
            self.thumb_preview.setFrameShape(QFrame.StyledPanel)
            self.thumb_preview.setStyleSheet(
                "background-color: #1e1e1e; color: #aaaaaa; border: 1px solid #444444; border-radius: 4px;"
            )
            preview_lay.addWidget(self.thumb_preview)

            self.asset_info_label = QLabel("No asset highlighted.")
            self.asset_info_label.setWordWrap(True)
            self.asset_info_label.setStyleSheet("font-size: 11px; color: #dddddd;")
            preview_lay.addWidget(self.asset_info_label)

            right_lay.addWidget(preview_group)

            # 2. Growing "To Be Ditched" Staging Pile
            pile_group = QGroupBox("To Be Ditched Pile (0)")
            self.pile_group = pile_group
            pile_group.setStyleSheet("QGroupBox { font-weight: bold; }")
            pile_lay = QVBoxLayout(pile_group)
            pile_lay.setContentsMargins(6, 10, 6, 6)
            pile_lay.setSpacing(4)

            pile_hint = QLabel("Selected items accumulate below (double-click an item to remove it from pile):")
            pile_hint.setWordWrap(True)
            pile_hint.setStyleSheet("font-size: 10px; color: #aaaaaa; font-weight: normal;")
            pile_lay.addWidget(pile_hint)

            self.ditch_pile_widget = QListWidget()
            self.ditch_pile_widget.setStyleSheet(
                "QListWidget { background-color: #251a1a; border: 1px solid #663333; }"
            )
            self.ditch_pile_widget.itemDoubleClicked.connect(parent.remove_item_from_ditch_pile)
            self.ditch_pile_widget.currentItemChanged.connect(parent.on_pile_item_clicked)
            pile_lay.addWidget(self.ditch_pile_widget, 1)

            right_lay.addWidget(pile_group, 1)

            # Bottom Controls
            self.chk_force_detach = QCheckBox("Force drop items from active 3D view before wipe")
            self.chk_force_detach.setChecked(True)
            right_lay.addWidget(self.chk_force_detach)

            self.btn_purge = QPushButton("🗑️ Move Pile to Trash (0)")
            self.btn_purge.setEnabled(False)
            self.btn_purge.setStyleSheet(
                "QPushButton { font-weight: bold; padding: 6px; background-color: #8B2626; color: white; border-radius: 4px; } "
                "QPushButton:disabled { background-color: #3a3a3a; color: #777777; }"
            )
            self.btn_purge.clicked.connect(parent.execute_mass_purge_cart)
            right_lay.addWidget(self.btn_purge)

            splitter.addWidget(right_pane)
            splitter.setChildrenCollapsible(True)
            splitter.setSizes([260, 280])

            main_layout.addWidget(splitter, 1)

    def _find_thumbnail_for_asset(self, asset_data):
        """Locates .thumb or .png preview next to the asset file or in render cache."""
        primary_file = asset_data.get("primary_file", "")
        parent_folder = asset_data.get("parent_folder", "")
        asset_name = asset_data.get("name", "")
        base_no_ext = os.path.splitext(primary_file)[0]

        candidates = [
            base_no_ext + ".thumb",
            base_no_ext + ".png",
            os.path.join(parent_folder, asset_name + ".thumb"),
            os.path.join(parent_folder, asset_name + ".png"),
        ]

        # Also check any .thumb / .png inside the asset's dedicated subfolder
        cat_root = os.path.normpath(
            os.path.join(self.mh_glob.env.path_userdata, asset_data["category"], self.mh_glob.env.basename)
        ).replace("\\", "/")
        if os.path.normpath(parent_folder).replace("\\", "/") != cat_root and os.path.exists(parent_folder):
            for fname in os.listdir(parent_folder):
                if fname.lower().endswith((".thumb", ".png", ".jpg", ".jpeg")):
                    candidates.append(os.path.join(parent_folder, fname))

        # Check downloader render cache as fallback
        render_cache = os.path.join(
            self.mh_glob.env.path_userdata, "downloads", self.mh_glob.env.basename, "render"
        )
        candidates.extend([
            os.path.join(render_cache, asset_name + ".thumb"),
            os.path.join(render_cache, asset_name + ".png"),
        ])

        for path in candidates:
            if path and os.path.exists(path) and os.path.getsize(path) > 0:
                pix = QPixmap(path)
                if not pix.isNull():
                    return pix, path
        return None, None

    def update_inspector_preview(self, label):
        if not label or label not in self.installed_assets_cache:
            self.panel.thumb_preview.clear()
            self.panel.thumb_preview.setText("Click an asset on the left\nto preview its thumbnail")
            self.panel.asset_info_label.setText("No asset highlighted.")
            return

        data = self.installed_assets_cache[label]
        pix, thumb_path = self._find_thumbnail_for_asset(data)
        if pix:
            scaled = pix.scaled(220, 145, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.panel.thumb_preview.setPixmap(scaled)
        else:
            self.panel.thumb_preview.clear()
            self.panel.thumb_preview.setText("📦 No Thumbnail Found")
        rel_folder = os.path.basename(data["parent_folder"])
        self.panel.asset_info_label.setText(
            f"<b>Name:</b> {data['name']}<br>"
            f"<b>Category:</b> {data['category'].upper()}<br>"
            f"<b>Folder:</b> {rel_folder}<br>"
            f"<b>File:</b> {os.path.basename(data['primary_file'])}"
        )

    def on_current_item_changed(self, current, _previous):
        if current:
            self.update_inspector_preview(current.text())

    def on_pile_item_clicked(self, current, _previous):
        if current:
            self.update_inspector_preview(current.text())

    def on_inventory_selection_changed(self):
        """Syncs all selected items on the left into the growing right-hand Trash Pile."""
        selected_labels = [
            item.text()
            for item in self.panel.cart_list_widget.selectedItems()
            if item.text() in self.installed_assets_cache
        ]
        selected_labels.sort()

        self.panel.ditch_pile_widget.clear()
        for lbl in selected_labels:
            self.panel.ditch_pile_widget.addItem(lbl)

        count = len(selected_labels)
        self.panel.pile_group.setTitle(f"To Be Ditched Pile ({count})")
        self.panel.btn_purge.setText(f"🗑️ Move Pile to Trash ({count})")
        self.panel.btn_purge.setEnabled(count > 0)

        if selected_labels:
            self.update_inspector_preview(selected_labels[-1])

    def remove_item_from_ditch_pile(self, pile_item):
        """Double-clicking an item in the right-hand pile unselects it from the left list."""
        target_label = pile_item.text()
        matches = self.panel.cart_list_widget.findItems(target_label, Qt.MatchExactly)
        for m in matches:
            m.setSelected(False)

    def select_all_visible(self):
        self.panel.cart_list_widget.blockSignals(True)
        for i in range(self.panel.cart_list_widget.count()):
            item = self.panel.cart_list_widget.item(i)
            if not item.isHidden() and item.text() in self.installed_assets_cache:
                item.setSelected(True)
        self.panel.cart_list_widget.blockSignals(False)
        self.on_inventory_selection_changed()

    def clear_all_selections(self):
        self.panel.cart_list_widget.clearSelection()

    def filter_inventory_list(self):
        query = self.panel.search_input.text().strip().lower()
        selected_cat = self.panel.cat_combo.currentText()

        for i in range(self.panel.cart_list_widget.count()):
            item = self.panel.cart_list_widget.item(i)
            lbl = item.text()
            if lbl not in self.installed_assets_cache:
                continue
            info = self.installed_assets_cache[lbl]
            cat_match = (selected_cat == "All Categories") or (info["category"].lower() == selected_cat.lower())
            text_match = (not query) or (query in lbl.lower())
            item.setHidden(not (cat_match and text_match))

    def sync_installed_to_cart(self):
        self.panel.cart_list_widget.clear()
        self.panel.ditch_pile_widget.clear()
        self.installed_assets_cache = {}

        env = self.mh_glob.env
        basename = env.basename

        self.categories = list(env.basefolders)
        for extra in ["target", "geometries", "skins", "poses", "props", "models"]:
            if extra not in self.categories:
                self.categories.append(extra)

        user_data_dir = env.path_userdata
        found_cats = set()

        for cat in self.categories:
            cat_path = os.path.normpath(os.path.join(user_data_dir, cat, basename)).replace("\\", "/")
            if not os.path.exists(cat_path):
                continue

            for root, _, files in os.walk(cat_path):
                for file in files:
                    if "manifest" in file.lower() or file.endswith((".json", ".log", ".pysync")):
                        continue

                    if file.lower().endswith(('.mhclo', '.mhbin', '.mhh', '.target', '.mhm', '.bvh', '.mhpose', '.mhskel')):
                        asset_name, _ = os.path.splitext(file)
                        full_path = os.path.normpath(os.path.join(root, file)).replace("\\", "/")

                        label = f"[{cat.upper()}]  {asset_name}"
                        if label not in self.installed_assets_cache:
                            self.installed_assets_cache[label] = {
                                'name': asset_name,
                                'category': cat,
                                'primary_file': full_path,
                                'parent_folder': os.path.normpath(root).replace("\\", "/")
                            }
                            self.panel.cart_list_widget.addItem(label)
                            found_cats.add(cat)

        # Refresh Category Dropdown
        self.panel.cat_combo.blockSignals(True)
        self.panel.cat_combo.clear()
        self.panel.cat_combo.addItem("All Categories")
        for c in sorted(found_cats):
            self.panel.cat_combo.addItem(c)
        self.panel.cat_combo.blockSignals(False)

        if self.panel.cart_list_widget.count() == 0:
            self.panel.cart_list_widget.addItem("No assets found in workspace directory.")
        else:
            self.panel.cart_list_widget.sortItems()

        self.on_inventory_selection_changed()
        self.update_inspector_preview(None)

    def execute_mass_purge_cart(self):
        pile_count = self.panel.ditch_pile_widget.count()
        if pile_count == 0:
            QMessageBox.information(self.panel, "Pile Empty", "Please select items on the left to add them to the Trash Pile first.")
            return

        msg = QMessageBox(self.panel)
        msg.setIcon(QMessageBox.Question)
        msg.setWindowTitle("Send Pile to Recycle Bin?")
        msg.setText(f"Move all {pile_count} asset package(s) in your Trash Pile to the Recycle Bin?")
        msg.setInformativeText(
            "This will safely relocate the precise asset layers and empty custom subfolders. "
            "You can restore them from your Recycle Bin if needed."
        )

        msg.addButton(QMessageBox.Yes)
        no_btn = msg.addButton(QMessageBox.No)
        msg.setDefaultButton(QMessageBox.No)
        msg.exec()

        if msg.clickedButton() == no_btn:
            return

        env = self.mh_glob.env
        purged_count = 0
        base_cls = self.mh_glob.baseClass

        labels_to_purge = [self.panel.ditch_pile_widget.item(i).text() for i in range(pile_count)]

        for label in labels_to_purge:
            if label not in self.installed_assets_cache:
                continue

            asset_data = self.installed_assets_cache[label]
            primary_file = os.path.normpath(asset_data['primary_file']).replace("\\", "/")

            if self.panel.chk_force_detach.isChecked() and base_cls:
                base_cls.detachAssetByName(primary_file)

            parent_folder = os.path.normpath(asset_data['parent_folder']).replace("\\", "/")
            cat_root = os.path.normpath(
                os.path.join(env.path_userdata, asset_data['category'], env.basename)
            ).replace("\\", "/")

            if primary_file.lower().endswith(('.mhclo', '.mhbin')) and parent_folder != cat_root:
                env.logLine(1, f"[mh2_asset_purge] Removing custom subfolder structure: {parent_folder}")
                send2trash(os.path.normpath(parent_folder))
                purged_count += 1
            else:
                target_name = asset_data['name'].lower() if env.osindex == 0 else asset_data['name']

                if os.path.exists(parent_folder):
                    for file in os.listdir(parent_folder):
                        file_path = os.path.normpath(os.path.join(parent_folder, file)).replace("\\", "/")

                        if os.path.isdir(file_path):
                            continue

                        if "manifest" in file.lower() or file.endswith((".json", ".log")):
                            continue

                        file_name_no_ext, _ = os.path.splitext(file)
                        if env.osindex == 0:
                            file_name_no_ext = file_name_no_ext.lower()

                        if file_name_no_ext == target_name:
                            env.logLine(1, f"[mh2_asset_purge] Moving asset layer to Recycle Bin: {file_path}")
                            send2trash(file_path)
                            purged_count += 1

        gc.collect()
        self.mh_glob.MainWindow.syncRepositories(True)

        if self.mh_glob.openGLWindow:
            self.mh_glob.openGLWindow.update()

        self.sync_installed_to_cart()
        QMessageBox.information(
            self.panel, "Purge Complete", f"Successfully moved {purged_count} item(s) to your Recycle Bin/Trash."
        )

    def shutdown(self):
        if self.panel:
            self.panel.close()
            self.panel.deleteLater()
        if self.dock:
            self.mainwindow.removeDockWidget(self.dock)
            self.dock.close()
            self.dock.deleteLater()
        self.dock = None

    def initialize(self):
        if self.pluginname in self.repo:
            self.shutdown()

        self.dock = QDockWidget("Asset Inventory Purger", self.mainwindow)
        self.dock.setObjectName("mh2_asset_purger_dock_widget")
        self.dock.setAllowedAreas(Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea)

        self.panel = self.Panel(self)
        self.dock.setWidget(self.panel)
        self.sync_installed_to_cart()

        if hasattr(self.mainwindow, "addDockWidget"):
            self.mainwindow.addDockWidget(Qt.RightDockWidgetArea, self.dock)
        else:
            self.dock.setWindowFlags(Qt.Window | Qt.WindowStaysOnTopHint)

        self.dock.show()
        self.repo[self.pluginname] = self
        return True

def load_extension(app, glob):
    pluginname = os.path.abspath(__file__)
    plugin = MH2AssetPurgerPanel(app, glob, pluginname)
    return plugin.initialize()


def unload_extension(glob):
    pluginname = os.path.abspath(__file__)
    if pluginname in glob.pluginRepo:
        glob.pluginRepo[pluginname].shutdown()
        glob.pluginRepo.pop(pluginname)
