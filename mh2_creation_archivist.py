"""
MakeHuman 2 Standalone Community Studio Suite V1.3 (Archive + Creator + 3D Multi-View + Downloader Tools)
Hybrid of all of Elvs Creations built into one Suite. 
Contributed by Elvaerwyn_MH2 2026
"""
import os
import sys
import traceback

_ROOT = os.path.dirname(os.path.abspath(sys.argv[0] if getattr(sys, "frozen", False) else __file__))
for _sub in ("", "core", "ui", "apparel", "animation", "props"):
    _p = os.path.join(_ROOT, _sub)
    if os.path.isdir(_p) and _p not in sys.path:
        sys.path.insert(0, _p)

def _early_excepthook(exc_type, exc_value, exc_tb):
    err = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
    with open(os.path.join(_ROOT, "crash_log.txt"), "w", encoding="utf-8") as f:
        f.write(err)
    try:
        from PySide6.QtWidgets import QApplication, QMessageBox
        _app = QApplication.instance() or QApplication(sys.argv)
        QMessageBox.critical(None, "MH2 Studio Import / Startup Error", err)
    except Exception:
        print(err, file=sys.stderr)

sys.excepthook = _early_excepthook

import os
import sys
import zipfile
import urllib.request
from PySide6.QtCore import Qt, QUrl, QThread, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QComboBox, QMessageBox, QProgressDialog, QFileDialog, QCheckBox
)


from core.mh2_standalone_core import (
    inject_standalone_mh2_shims,
    get_windows_mh2_userdata,
    get_app_folder,
    StandaloneThumb,
    open_external_link
)

inject_standalone_mh2_shims()

from mh2_studio_suite import MH2UnifiedStudioWidget
from ui.mh2_vault_downloader import _fetch_bytes
from core.theme import MH2ThemeManager, ThemeSelectorBar
from ui.uv_preview_dialog import show_uv_preview
from core.mh2_language import MH2LanguageManager, LanguageSelectorBar

class _StandaloneEnv:
    def __init__(self):
        self.path_userdata = get_windows_mh2_userdata()
        self.basename = "hm08"
        self.auto_pbr = True
        self.osindex = 0 if os.name == "nt" else 1
        self.basefolders = [
            "clothes", "hair", "eyes", "eyebrows", "eyelashes",
            "teeth", "tongue", "proxy", "rigs", "expressions", "animations"
        ]

    def logLine(self, level, msg):
        print(f"[MH2 Studio] {msg}")


class _StandaloneMainWindow(_StandaloneMainWindow if False else QMainWindow):
    def syncRepositories(self, force=False):
        pass


class _StandaloneBaseClass:
    def __init__(self, mesh_name="hm08"):
        self.baseInfo = {
            "name": mesh_name,
            "parentmesh": "hm08" if mesh_name == "fantasy" else None
        }

    def detachAssetByName(self, path):
        pass


class _StandaloneGlob:
    def __init__(self, main_win):
        self.env = _StandaloneEnv()
        self.baseClass = _StandaloneBaseClass(self.env.basename)
        self.MainWindow = main_win
        self.pluginRepo = {}
        self.openGLBlock = False
        self.openGLWindow = None
        self.lastdownload = ""


class BulkThumbSyncWorker(QThread):
    progress = Signal(int, str)
    finished_ok = Signal(bool, str)

    def __init__(self, render_dir):
        super().__init__()
        self.render_dir = render_dir

    def run(self):
        host = "https://" + "github.com"
        url = f"{host}/Makehuman-2/MH2_Legacy_Vault/releases/latest/download/library_thumbs.zip"
        os.makedirs(self.render_dir, exist_ok=True)
        zip_tmp = os.path.join(self.render_dir, "_thumbs_tmp.zip")
        try:
            self.progress.emit(10, "Downloading library_thumbs.zip from MH2_Legacy_Vault...")
            raw_zip = _fetch_bytes(url, timeout=60)
            with open(zip_tmp, "wb") as out:
                out.write(raw_zip)

            thumb_scaler = StandaloneThumb()
            with zipfile.ZipFile(zip_tmp, "r") as zf:
                members = [m for m in zf.namelist() if not m.endswith("/")]
                total = max(len(members), 1)
                for idx, member in enumerate(members):
                    fname = os.path.basename(member)
                    if not fname:
                        continue
                    if fname.lower().endswith(".png"):
                        fname = fname[:-4] + ".thumb"
                    elif not fname.lower().endswith(".thumb"):
                        fname = fname + ".thumb"
                    dest = os.path.join(self.render_dir, fname)
                    with zf.open(member) as src, open(dest, "wb") as dst:
                        dst.write(src.read())
                    thumb_scaler.rescale(dest)
                    if idx % 50 == 0:
                        self.progress.emit(15 + int((idx / total) * 85), f"Extracting ({idx}/{total})...")

            if os.path.exists(zip_tmp):
                os.remove(zip_tmp)
            self.finished_ok.emit(True, "Thumbnail cache synchronized from MH2_Legacy_Vault!")
        except Exception as e:
            if os.path.exists(zip_tmp):
                os.remove(zip_tmp)
            self.finished_ok.emit(False, f"Thumbnail sync failed: {e}")


class MH2StandaloneWindow(_StandaloneMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("MakeHuman 2 — Standalone Asset Studio (Archive + Creator + 3D)")

        from PySide6.QtGui import QGuiApplication

        self.setMinimumSize(1024, 680)
        self._restore_window_geometry()

        self.mh_glob = _StandaloneGlob(self)

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        # Top Control & Official Links Bar
        # Top Control & Official Links Bar (Row 1)
        top_bar = QHBoxLayout()
        title = QLabel("MakeHuman 2 Standalone Studio")
        title.setStyleSheet("font-weight: bold; font-size: 11pt;")
        top_bar.addWidget(title)

        top_bar.addWidget(QLabel("  Target Mesh:"))
        self.mesh_combo = QComboBox()
        self.mesh_combo.addItems(["hm08", "fantasy", "mh2bot", "Custom Mesh..."])
        self.mesh_combo.setToolTip("Select target MakeHuman 2 base mesh folder for asset installation")
        self.mesh_combo.currentTextChanged.connect(self._on_mesh_changed)
        top_bar.addWidget(self.mesh_combo)

        top_bar.addWidget(QLabel("  Storage:"))
        self.storage_combo = QComboBox()
        self.storage_combo.addItems([
            "Portable (App Folder)",
            "MakeHuman 2 Data Folder",
            "Custom Folder..."
        ])
        cfg_path = os.path.join(get_app_folder(), "mh2_studio_config.json")
        if os.path.exists(cfg_path):
            try:
                import json
                with open(cfg_path, "r", encoding="utf-8") as f:
                    saved_mode = json.load(f).get("mode", "portable")
                idx_map = {"portable": 0, "mh2": 1, "custom": 2}
                self.storage_combo.setCurrentIndex(idx_map.get(saved_mode, 0))
            except Exception:
                pass
        self.storage_combo.currentIndexChanged.connect(self._on_storage_mode_changed)
        top_bar.addWidget(self.storage_combo)
        top_bar.addStretch()
        layout.addLayout(top_bar)

        # Row 2: Tools, Theme & Credits
        top_bar2 = QHBoxLayout()
        btn_sync_thumbs = QPushButton("Sync Legacy Thumbnails")
        btn_sync_thumbs.setToolTip("Download and cache library_thumbs.zip from Makehuman-2/MH2_Legacy_Vault")
        btn_sync_thumbs.clicked.connect(self._sync_thumbnails)
        top_bar2.addWidget(btn_sync_thumbs)

        btn_open_data = QPushButton("Open MH2 Data Folder")
        btn_open_data.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(self.mh_glob.env.path_userdata))
        )
        top_bar2.addWidget(btn_open_data)

        self.chk_global_pbr = QCheckBox("Auto-PBR (.mhmat)")
        self.chk_global_pbr.setChecked(True)
        self.chk_global_pbr.setToolTip("Automatically convert .mhmat files to MakeHuman 2 PBR on download/unpack")
        self.chk_global_pbr.toggled.connect(lambda state: setattr(self.mh_glob.env, "auto_pbr", state))
        top_bar2.addWidget(self.chk_global_pbr)

        btn_pbr_folder = QPushButton("Convert Folder to PBR...")
        btn_pbr_folder.setToolTip("Batch-convert all .mhmat files inside a chosen folder to PBR")
        btn_pbr_folder.clicked.connect(self._convert_folder_to_pbr)
        top_bar2.addWidget(btn_pbr_folder)

        top_bar2.addStretch()

        gh_org_home = "https://github.com/Makehuman-2"
        pt_main_page = "https://www.patreon.com/cw/Makehuman2"

        btn_gh = QPushButton("MakeHuman 2 Org")
        btn_gh.clicked.connect(lambda: open_external_link(gh_org_home))
        top_bar2.addWidget(btn_gh)

        btn_pt = QPushButton("MakeHuman 2 Patreon")
        btn_pt.clicked.connect(lambda: open_external_link(pt_main_page))
        top_bar2.addWidget(btn_pt)

        layout.addLayout(top_bar2)

        # Unified Archive + Creator + 3D Multi-View Suite
        self.studio = MH2UnifiedStudioWidget(self, self.mh_glob, standalone=True)
        layout.addWidget(self.studio, 1)

        # 1. Initialize Theme Manager (creates <data>/themes/theme.ini) & add top-bar2 picker
        self.theme_mgr = MH2ThemeManager(self.mh_glob, self)
        self.theme_bar = ThemeSelectorBar(self.theme_mgr)
        top_bar2.addWidget(self.theme_bar)
        self.theme_mgr.apply()

        self.lang_mgr = MH2LanguageManager(self)
        self.lang_bar = LanguageSelectorBar(self.lang_mgr)
        top_bar2.addWidget(self.lang_bar)
        self.lang_mgr.apply()

        from PySide6.QtWidgets import QMenu

        btn_credits = QPushButton("Credits, License & Links ▾")
        credits_menu = QMenu(btn_credits)
        credits_menu.addAction("About & Studio Credits...", self._show_credits_dialog)
        credits_menu.addSeparator()

        gh_base = "https://" + "github.com/Makehuman-2"
        agpl_license_url = f"{gh_base}/MH2_Asset_repository_AGPL/blob/main/LICENSE"

        # Release Download Links
        credits_menu.addAction(
            "Archives: CC0 Releases",
            lambda: open_external_link(f"{gh_base}/MH2_Asset_Repository_CCO/releases/tag/CC0"),
        )
        credits_menu.addAction(
            "Archives: CC-BY Releases",
            lambda: open_external_link(f"{gh_base}/MH2_Asset_Repository_CC-By/releases/tag/CC-by"),
        )
        credits_menu.addAction(
            "Archives: AGPL Releases",
            lambda: open_external_link(f"{gh_base}/MH2_Asset_repository_AGPL/releases/tag/AGPL"),
        )
        credits_menu.addSeparator()
        credits_menu.addAction(
            "General / Blender: CC0 Releases",
            lambda: open_external_link(f"{gh_base}/MH2_Asset_Repository_General/releases/tag/CC0"),
        )
        credits_menu.addAction(
            "General / Blender: CC-BY Releases",
            lambda: open_external_link(f"{gh_base}/MH2_Asset_Repository_General/releases/tag/CC-by"),
        )
        credits_menu.addAction(
            "Creator Portal: 2026 Contributions",
            lambda: open_external_link(f"{gh_base}/MH2_Creator_Portal/releases/tag/cc-by"),
        )
        credits_menu.addSeparator()
        credits_menu.addAction(
            "View AGPL-3.0 License (GitHub)",
            lambda: open_external_link(agpl_license_url),
        )

        btn_credits.setMenu(credits_menu)
        top_bar.addWidget(btn_credits)

    def _restore_window_geometry(self):
        import json
        from PySide6.QtCore import QByteArray
        from PySide6.QtGui import QGuiApplication

        cfg_path = os.path.join(get_app_folder(), "mh2_studio_config.json")
        if os.path.isfile(cfg_path):
            try:
                with open(cfg_path, "r", encoding="utf-8") as f:
                    geom_b64 = json.load(f).get("window_geometry")
                if geom_b64:
                    raw = QByteArray.fromBase64(geom_b64.encode("ascii"))
                    if self.restoreGeometry(raw):
                        return
            except Exception:
                pass

        # Fallback: dynamic DPI-aware default (1280x800 capped at 85% of screen)
        screen = QGuiApplication.primaryScreen().availableGeometry()
        target_w = min(1280, int(screen.width() * 0.85))
        target_h = min(800, int(screen.height() * 0.85))
        self.resize(target_w, target_h)
        self.move(
            screen.x() + (screen.width() - target_w) // 2,
            screen.y() + (screen.height() - target_h) // 2,
        )

    def closeEvent(self, event):
        import json
        cfg_path = os.path.join(get_app_folder(), "mh2_studio_config.json")
        cfg = {}
        if os.path.isfile(cfg_path):
            try:
                with open(cfg_path, "r", encoding="utf-8") as f:
                    cfg = json.load(f)
            except Exception:
                cfg = {}

        cfg["window_geometry"] = bytes(self.saveGeometry().toBase64()).decode("ascii")
        try:
            with open(cfg_path, "w", encoding="utf-8") as f:
                json.dump(cfg, f, indent=4)
        except Exception:
            pass

        super().closeEvent(event)

    def _show_credits_dialog(self):
        gh_base = "https://" + "github.com/Makehuman-2"
        agpl_link = f"{gh_base}/MH2_Asset_repository_AGPL/blob/main/LICENSE"
        cc0_rel = f"{gh_base}/MH2_Asset_Repository_CCO/releases/tag/CC0"
        ccby_rel = f"{gh_base}/MH2_Asset_Repository_CC-By/releases/tag/CC-by"
        agpl_rel = f"{gh_base}/MH2_Asset_repository_AGPL/releases/tag/AGPL"
        gen_cc0_rel = f"{gh_base}/MH2_Asset_Repository_General/releases/tag/CC0"
        gen_ccby_rel = f"{gh_base}/MH2_Asset_Repository_General/releases/tag/CC-by"
        portal_rel = f"{gh_base}/MH2_Creator_Portal/releases/tag/cc-by"

        QMessageBox.information(
            self,
            "MakeHuman 2 — Creation Archivist Credits & License",
            "<h3>MakeHuman 2 — Creation Archivist &amp; Asset Studio</h3>"
            "<p><b>Lead Architecture, UI Theme &amp; Tools:</b> Elvaerwyn_MH2 (Licentyius)</p>"
            "<p><b>MakeHuman 2 Core &amp; Material Architecture:</b> black-punkduck &amp; MakeHuman 2 Team</p>"
            "<p><b>Community Asset Archives:</b> MakeHuman Community Contributors (CC0, CC-BY, AGPL-3.0)</p>"
            "<p><b>Official Release Repositories:</b><br>"
            f"&bull; <a href='{cc0_rel}' style='color:#f69038;'>MH2 Asset Repository — CC0</a><br>"
            f"&bull; <a href='{ccby_rel}' style='color:#f69038;'>MH2 Asset Repository — CC-BY</a><br>"
            f"&bull; <a href='{agpl_rel}' style='color:#f69038;'>MH2 Asset Repository — AGPL</a><br>"
            f"&bull; <a href='{gen_cc0_rel}' style='color:#f69038;'>MH2 General &amp; Blender — CC0</a><br>"
            f"&bull; <a href='{gen_ccby_rel}' style='color:#f69038;'>MH2 General &amp; Blender — CC-BY</a><br>"
            f"&bull; <a href='{portal_rel}' style='color:#f69038;'>MH2 Creator Portal (2026 Contributions)</a></p>"
            f"<p><b>Software License:</b> GNU AGPL-3.0<br>"
            f"<a href='{agpl_link}' style='color:#f69038;'>{agpl_link}</a></p>",
        )


    def _on_mesh_changed(self, mesh_name):
        if mesh_name == "Custom Mesh...":
            from PySide6.QtWidgets import QInputDialog
            custom_name, ok = QInputDialog.getText(
                self, "Custom Target Base Mesh", "Enter custom base mesh folder name (e.g., anime, toon):"
            )
            clean = "".join(c if (c.isalnum() or c in "_-") else "_" for c in custom_name).strip("_").lower()
            if not ok or not clean:
                self.mesh_combo.blockSignals(True)
                self.mesh_combo.setCurrentText(self.mh_glob.env.basename)
                self.mesh_combo.blockSignals(False)
                return
            self.mesh_combo.blockSignals(True)
            if self.mesh_combo.findText(clean) == -1:
                self.mesh_combo.insertItem(self.mesh_combo.count() - 1, clean)
            self.mesh_combo.setCurrentText(clean)
            self.mesh_combo.blockSignals(False)
            mesh_name = clean

        self.mh_glob.env.basename = mesh_name
        self.mh_glob.baseClass = _StandaloneBaseClass(mesh_name)
        self.studio.archive_panel.fetch_remote_manifest()
        if hasattr(self.studio, "vault_downloader"):
            self.studio.vault_downloader._load_cached_lists()
        if hasattr(self.studio, "purger_ctrl"):
            self.studio.purger_ctrl.sync_installed_to_cart()
        if hasattr(self.studio, "material_maker"):
            self.studio.material_maker.sync_materials_from_disk()

    def _convert_folder_to_pbr(self):
        from core.auto_mhmat_fixer2 import convert_folder_mhmats_to_pbr

        folder = QFileDialog.getExistingDirectory(
            self, "Select Folder to Convert .mhmat Files to PBR", self.mh_glob.env.path_userdata
        )
        if not folder:
            return
        converted, skipped, _ = convert_folder_mhmats_to_pbr(folder)
        QMessageBox.information(
            self,
            "PBR Material Converter",
            f"PBR Conversion Complete!\n\nConverted: {converted} .mhmat file(s)\nAlready PBR / Skipped: {skipped}"
        )

    def _on_storage_mode_changed(self, index):
        if index == 0:
            new_path = get_windows_mh2_userdata(mode="portable")
        elif index == 1:
            new_path = get_windows_mh2_userdata(mode="mh2")
        else:
            folder = QFileDialog.getExistingDirectory(
                self, "Select MakeHuman 2 Data Folder", self.mh_glob.env.path_userdata
            )
            if not folder:
                return
            new_path = get_windows_mh2_userdata(mode="custom", custom_path=folder)

        self.mh_glob.env.path_userdata = new_path

        # Update Archive Panel paths
        arch = self.studio.archive_panel
        arch.local_install_destination = os.path.join(new_path, "downloads", "staging").replace("\\", "/")
        arch.favorites_storage_file = os.path.normpath(os.path.join(new_path, "downloads", "mh2_archive_favorites.json"))
        arch.load_local_favorites_database()
        arch.fetch_remote_manifest()

        # Update Vault Downloader paths
        if hasattr(self.studio, "vault_downloader"):
            vd = self.studio.vault_downloader
            vd.lbl_data_path.setText(f"Data: {new_path}")
            vd._load_cached_lists()

        # Update Creator Staging folder (while keeping vault_pref.json pinned in app folder)
        cr = self.studio.creator_ctrl
        norm_new = new_path.replace("\\", "/")
        cr.creator_root_folder = f"{norm_new}/creator"
        os.makedirs(cr.creator_root_folder, exist_ok=True)
        self.studio.creator_panel.path_input.setText(cr.creator_root_folder)
        cr.refresh_local_file_index(cr.creator_root_folder, manual_refresh=True, auto_detect=True)

        # Sync Asset Purger & Material Maker inventories to the new storage folder
        if hasattr(self.studio, "purger_ctrl"):
            self.studio.purger_ctrl.sync_installed_to_cart()
        if hasattr(self.studio, "material_maker"):
            self.studio.material_maker.sync_materials_from_disk()

        # 2. Sync <new_path>/themes/theme.ini when storage mode changes
        self.theme_mgr._ensure_ini()
        self.theme_bar.combo.blockSignals(True)
        self.theme_bar.combo.clear()
        self.theme_bar.combo.addItems(self.theme_mgr.list_presets())
        self.theme_bar.combo.setCurrentText(self.theme_mgr.get_active_preset())
        self.theme_bar.combo.blockSignals(False)
        self.theme_mgr.apply()
        
        self.lang_mgr.apply()

    def _sync_thumbnails(self):
        render_dir = os.path.join(
            self.mh_glob.env.path_userdata, "downloads", self.mh_glob.env.basename, "render"
        )
        self.prog = QProgressDialog("Starting thumbnail sync...", None, 0, 100, self)
        self.prog.setWindowModality(Qt.WindowModal)
        self.prog.show()

        self.thumb_worker = BulkThumbSyncWorker(render_dir)
        self.thumb_worker.progress.connect(lambda val, txt: (self.prog.setValue(val), self.prog.setLabelText(txt)))
        self.thumb_worker.finished_ok.connect(self._on_thumbs_done)
        self.thumb_worker.start()

    def _on_thumbs_done(self, ok, msg):
        self.prog.close()
        if ok:
            QMessageBox.information(self, "Thumbnail Cache Ready", msg)
            self.studio.archive_panel.fetch_remote_manifest()
        else:
            QMessageBox.warning(self, "Sync Notice", msg)


if __name__ == "__main__":
    import traceback
    from PySide6.QtGui import QGuiApplication

    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    try:
        win = MH2StandaloneWindow()
        # 3. Apply Steel Theme onto QApplication right before showing window
        win.theme_mgr.apply(app)
        win.show()
        sys.exit(app.exec())
    except Exception:
        err = traceback.format_exc()
        with open("crash_log.txt", "w", encoding="utf-8") as f:
            f.write(err)
        QMessageBox.critical(None, "Startup Error", err)
        sys.exit(1)
