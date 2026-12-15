"""
MakeHuman 2 Community Archive Downloader V5.2sa - Elvaerwyn_MH2 2026
Completely Independent Visual Content Browser, Search Engine, Cart & Favorites Matrix
"""

import os
import json
import urllib.request
import urllib.error
import shutil
import zipfile
import ssl
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QPixmap, QIcon
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLineEdit,
    QLabel, QTextEdit, QProgressBar, QScrollArea, QGridLayout,
    QFrame, QComboBox, QApplication, QMessageBox, QGroupBox,
    QStyle, QDockWidget, QTabWidget, QCheckBox, QSplitter
)

from mh2_standalone_core import PanZoomImageViewer


def safe_urlopen(req, timeout=15):
    """Attempts verified HTTPS (including Windows Root CA store), with fallback for Steam/AV cert bundles."""
    try:
        ctx = ssl.create_default_context()
        if hasattr(ctx, "load_default_certs"):
            ctx.load_default_certs(ssl.Purpose.SERVER_AUTH)
        return urllib.request.urlopen(req, timeout=timeout, context=ctx)
    except (ssl.SSLError, urllib.error.URLError) as err:
        if "CERTIFICATE_VERIFY_FAILED" in str(err) or isinstance(err, ssl.SSLError):
            unverified_ctx = ssl._create_unverified_context()
            return urllib.request.urlopen(req, timeout=timeout, context=unverified_ctx)
        raise


# ===========================================
# SECTION 1: THE BACKGROUND DOWNLOAD WORKERS
# ===========================================
class QuickThumbWorker(QThread):
    done = Signal(bool)

    def __init__(self, url, dest_path, parent=None):
        super().__init__(parent)
        self.url = url
        self.dest_path = dest_path

    def run(self):
        try:
            req = urllib.request.Request(self.url, headers={"User-Agent": "MH2_Archive_Downloader/3.2"})
            with safe_urlopen(req, timeout=15) as response:
                data = response.read()
            if data:
                os.makedirs(os.path.dirname(self.dest_path), exist_ok=True)
                with open(self.dest_path, "wb") as f:
                    f.write(data)
                self.done.emit(True)
            else:
                self.done.emit(False)
        except Exception:
            self.done.emit(False)


class AssetDownloadWorker(QThread):
    progress_signal = Signal(int)
    log_signal = Signal(str)
    finished_signal = Signal(bool, str)

    def __init__(self, asset_entry, local_target_base, repo_path):
        super().__init__()
        self.asset_entry = asset_entry
        self.local_target_base = local_target_base
        self.repo_path = repo_path
        self.error = None

    def run(self):
        files = self.asset_entry.get("files", [])
        url_pack_target = self.asset_entry.get("url", "")

        if not files and url_pack_target:
            files = [url_pack_target]

        if not files:
            self.error = "No assets or package binaries listed in manifest."
            self.finished_signal.emit(False, self.error)
            return

        raw_host = ".".join(["raw", "githubusercontent", "com"])
        gh_host = ".".join(["github", "com"])
        total_files = len(files)
        for index, remote_rel_path in enumerate(files):
            try:
                clean_rel_path = str(remote_rel_path).strip().lstrip("/")
                self.log_signal.emit(f"Downloading: {os.path.basename(clean_rel_path)}")

                if clean_rel_path.startswith("http"):
                    source_url = clean_rel_path.replace(" ", "%20")
                elif "releases/download/" in clean_rel_path:
                    source_url = f"https://{gh_host}/{clean_rel_path}".replace(" ", "%20")
                else:
                    source_url = f"https://{raw_host}/{self.repo_path}/main/{clean_rel_path}".replace(" ", "%20")

                destination_path = os.path.normpath(os.path.join(self.local_target_base, os.path.basename(clean_rel_path)))
                os.makedirs(os.path.dirname(destination_path), exist_ok=True)

                req = urllib.request.Request(source_url, headers={"User-Agent": "MH2_Archive_Downloader/3.2"})
                with safe_urlopen(req, timeout=25) as response:
                    with open(destination_path, "wb") as output_file:
                        output_file.write(response.read())

                self.progress_signal.emit(int(((index + 1) / total_files) * 100))
            except Exception as e:
                self.error = f"Download failure: {str(e)}\nTarget URL: {source_url}"
                self.finished_signal.emit(False, self.error)
                return
        self.finished_signal.emit(True, "Asset package safely pulled and staged!")


# =============================================
# SECTION 2: STANDALONE CARD DISPLAY COMPONENT
# =============================================
class MH2AssetCard(QFrame):
    def __init__(self, key, data, mode, browser_panel):
        super().__init__()
        self.key = str(key)
        self.data = data
        self.mode = mode
        self.browser = browser_panel

        self.setFrameShape(QFrame.StyledPanel)
        self.setFrameShadow(QFrame.Raised)
        self.setLineWidth(1)
        self.setFixedSize(145, 235)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(4)

        header_row = QHBoxLayout()
        header_row.setContentsMargins(0, 0, 0, 0)

        self.fav_btn = QPushButton("☆")
        self.fav_btn.setFixedSize(22, 20)
        self.fav_btn.setToolTip("Toggle Favorite")
        self.fav_btn.setStyleSheet("font-weight: bold; background-color: transparent; border: none; color: #FFA000; font-size: 14px;")
        self.fav_btn.clicked.connect(self.toggle_favorite_status)
        header_row.addWidget(self.fav_btn, 0, Qt.AlignLeft)
        header_row.addStretch()

        layout.addLayout(header_row)

        self.thumb_label = QLabel()
        self.thumb_label.setFixedSize(133, 100)
        self.thumb_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.thumb_label)

        asset_title = str(self.data.get("title", self.key))
        if len(asset_title) > 18:
            asset_title = asset_title[:15] + "..."

        self.title_label = QLabel(asset_title)
        self.title_label.setAlignment(Qt.AlignCenter)
        self.title_label.setStyleSheet("font-weight: bold; font-size: 11px;")
        layout.addWidget(self.title_label)

        btn_row = QHBoxLayout()
        self.action_btn = QPushButton("Inspect")
        self.action_btn.clicked.connect(lambda: self.browser.highlight_asset(self))
        btn_row.addWidget(self.action_btn)

        self.cart_btn = QPushButton("+ Cart")
        self.cart_btn.clicked.connect(self.toggle_cart_status)
        btn_row.addWidget(self.cart_btn)

        layout.addLayout(btn_row)

        self.refresh_thumbnail_preview()
        self.update_card_ui_states()

    def _build_thumb_url_and_name(self):
        manifest_thumb = self.data.get("thumb", "").strip()
        if not manifest_thumb:
            return "", ""
        raw_host = ".".join(["raw", "githubusercontent", "com"])
        gh_host = ".".join(["github", "com"])
        raw_url = (
            manifest_thumb.replace(f"https://{gh_host}", f"https://{raw_host}")
            .replace(f"http://{gh_host}", f"https://{raw_host}")
            .replace("/blob/main/", "/main/")
            .replace("/tree/main/", "/main/")
            .replace("/blob/master/", "/master/")
            .replace("/tree/master/", "/master/")
        )
        if not raw_url.startswith("http"):
            repo_path = self.browser.get_current_repo_path()
            if repo_path.startswith("http"):
                repo_base = repo_path.rsplit("/", 1)[0]
                raw_url = f"{repo_base}/{raw_url.lstrip('/')}"
            else:
                raw_url = f"https://{raw_host}/{repo_path}/main/{raw_url.lstrip('/')}"
        raw_url = raw_url.replace(" ", "%20")
        clean_u, _, _ = raw_url.partition("?")
        return raw_url, os.path.basename(clean_u)

    def refresh_thumbnail_preview(self):
        env = self.browser.mh_glob.env
        cache_dir = os.path.normpath(os.path.join(env.path_userdata, "downloads", env.basename, "render"))
        os.makedirs(cache_dir, exist_ok=True)

        raw_url, raw_bname = self._build_thumb_url_and_name()

        clean_key_base = self.key
        for pref in ("hm08-", "common-", "fantasy-", "mh2bot-", "legacy-"):
            if clean_key_base.lower().startswith(pref):
                clean_key_base = clean_key_base[len(pref):]
                break
        clean_key_base = (
            clean_key_base.replace(".zip", "")
            .replace("_unzip", "")
            .replace("_Kit", "")
            .replace("_kit", "")
            .lower()
        )
        if clean_key_base.startswith("pd_"):
            clean_key_base = clean_key_base[3:]
        if "wonder_woman" in clean_key_base:
            clean_key_base = "ww_kit"
        if "poison_ivy" in clean_key_base:
            clean_key_base = "pduck_ivy"

        possible_names = []
        if raw_bname:
            possible_names.append(f"{self.key}__{raw_bname}")
            possible_names.append(raw_bname)
        possible_names.extend([
            self.key + ".thumb",
            self.key + ".png",
            f"{clean_key_base}.thumb",
            f"{clean_key_base}.png",
            f"{clean_key_base}_demo.png",
        ])

        local_thumb_path = None
        for name in possible_names:
            p1 = os.path.normpath(os.path.join(cache_dir, name))
            if os.path.exists(p1) and os.path.getsize(p1) > 0:
                local_thumb_path = p1
                break
            p2 = os.path.normpath(os.path.join(self.browser.local_install_destination, name))
            if os.path.exists(p2) and os.path.getsize(p2) > 0:
                local_thumb_path = p2
                break

        if local_thumb_path and os.path.exists(local_thumb_path):
            pix = QPixmap(local_thumb_path)
            if not pix.isNull():
                self.thumb_label.setPixmap(pix.scaled(125, 90, Qt.KeepAspectRatio, Qt.SmoothTransformation))
                self.thumb_label.setStyleSheet("border: 1px solid #555555; border-radius: 2px;")
                return

        if raw_url and raw_bname:
            target_download_path = os.path.normpath(os.path.join(cache_dir, f"{self.key}__{raw_bname}"))
            if not os.path.exists(target_download_path):
                self.thumb_label.setText("🔄 Syncing...")
                self.thumb_label.setStyleSheet("color: #D35400; font-size: 9px;")
                self.browser.async_pull_thumbnail(raw_url, target_download_path, self)
                return

        self.thumb_label.setText("📦 No Local Preview\n[Ready to Sync]")
        self.thumb_label.setStyleSheet("background-color: rgba(0, 0, 0, 40); color: #888888; font-size: 9px; border: 1px dashed #444444; border-radius: 2px;")

    def update_card_ui_states(self):
        if self.key in self.browser.favorites_db["assets"]:
            self.fav_btn.setText("★")
        else:
            self.fav_btn.setText("☆")

        if self.key in self.browser.download_cart:
            self.cart_btn.setText("In Cart ✓")
            self.cart_btn.setStyleSheet("font-weight: bold; color: #2ECC71;")
        else:
            self.cart_btn.setText("+ Cart")
            self.cart_btn.setStyleSheet("")

    def toggle_favorite_status(self):
        if self.key in self.browser.favorites_db["assets"]:
            self.browser.favorites_db["assets"].remove(self.key)
        else:
            self.browser.favorites_db["assets"].append(self.key)
        self.browser.save_local_favorites_database()
        self.update_card_ui_states()
        if self.browser.current_view_mode == "FAVORITES":
            self.browser.filter_browser_grid()

    def toggle_cart_status(self):
        if self.key in self.browser.download_cart:
            self.browser.download_cart.remove(self.key)
        else:
            self.browser.download_cart.append(self.key)
        self.browser.sync_cart_label_counters()
        self.update_card_ui_states()
        if self.browser.current_view_mode == "CART":
            self.browser.filter_browser_grid()


# =======================================================
# SECTION 3: THE MASTER DETACHED EXPLORER BACKEND PANEL
# =======================================================
class MH2AssetBrowserPanel(QWidget):
    def __init__(self, parent_extension, mh_glob):
        super().__init__()
        self.parent_ext = parent_extension
        self.mh_glob = mh_glob
        self.selected_card = None
        self.download_cart = []
        self.active_batch_processing_queue = []
        self.favorites_db = {"assets": []}
        self.current_view_mode = "ALL"
        self._thumb_threads = []
        self._dl_workers = []

        raw_host = ".".join(["raw", "githubusercontent", "com"])
        self.repositories = {
            "Creative Commons BY (Attribution)": "Makehuman-2/MH2_Asset_Repository_CC-By",
            "Creative Commons 0 (Public Domain)": "Makehuman-2/MH2_Asset_Repository_CCO",
            "AGPL (Copyleft Software Archive)": "Makehuman-2/MH2_Asset_repository_AGPL",
            "Creator Portal(Current and Recent Uploads)": f"https://{raw_host}/Makehuman-2/MH2_Creator_Portal/main/manifest.json",
        }
        env = self.mh_glob.env
        base_user_data = env.path_userdata.replace("\\", "/")
        self.local_install_destination = os.path.join(base_user_data, "downloads", "staging").replace("\\", "/")
        self.favorites_storage_file = os.path.normpath(os.path.join(base_user_data, "downloads", "mh2_archive_favorites.json"))
        self.manifest_data = {"packs": {}}
        self.load_local_favorites_database()
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(6)

        # Top Repository & View Mode Bar (matches Vault Downloader top header height)
        repo_row = QHBoxLayout()
        repo_row.addWidget(QLabel("Repository:"))
        self.repo_dropdown = QComboBox()
        self.repo_dropdown.addItems(list(self.repositories.keys()))
        self.repo_dropdown.currentIndexChanged.connect(self.fetch_remote_manifest)
        repo_row.addWidget(self.repo_dropdown, 1)

        self.btn_refresh = QPushButton("🔄 Refresh")
        self.btn_refresh.setToolTip("Force reload the current remote repository asset manifest catalog")
        self.btn_refresh.clicked.connect(self.fetch_remote_manifest)
        repo_row.addWidget(self.btn_refresh)

        self.chk_dev_mode = QCheckBox("🛠️ Dev Mode")
        self.chk_dev_mode.setToolTip("Unlock legacy-* asset packs for testing and development")
        self.chk_dev_mode.toggled.connect(self.on_dev_mode_toggled)
        repo_row.addWidget(self.chk_dev_mode)
        layout.addLayout(repo_row)

        # Main Side-by-Side Splitter (Left = Visual Cards Grid | Right = Inspector + Compact Actions)
        main_splitter = QSplitter(Qt.Horizontal)

        # LEFT PANE: Filter Ribbon + Search/Category + Card Grid
        left_pane = QWidget()
        left_lay = QVBoxLayout(left_pane)
        left_lay.setContentsMargins(0, 0, 4, 0)
        left_lay.setSpacing(6)

        ribbon = QHBoxLayout()
        self.btn_view_all = QPushButton("🗂️ All Packs")
        self.btn_view_all.setCheckable(True)
        self.btn_view_all.setChecked(True)
        self.btn_view_all.clicked.connect(lambda: self.switch_view_mode("ALL"))
        self.btn_view_favs = QPushButton("★ Favorites")
        self.btn_view_favs.setCheckable(True)
        self.btn_view_favs.clicked.connect(lambda: self.switch_view_mode("FAVORITES"))
        self.btn_view_cart = QPushButton("🛒 Cart (0)")
        self.btn_view_cart.setCheckable(True)
        self.btn_view_cart.clicked.connect(lambda: self.switch_view_mode("CART"))
        ribbon.addWidget(self.btn_view_all)
        ribbon.addWidget(self.btn_view_favs)
        ribbon.addWidget(self.btn_view_cart)
        left_lay.addLayout(ribbon)

        search_row = QHBoxLayout()
        self.search_bar = QLineEdit()
        self.search_bar.setPlaceholderText("🔍 Search registry by asset name or tags...")
        self.search_bar.textChanged.connect(lambda: self.filter_browser_grid())
        search_row.addWidget(self.search_bar, 2)

        self.category_filter = QComboBox()
        self.category_filter.addItems([
            "All Categories",
            "Clothes",
            "Hair",
            "Skins / Materials",
            "Models",
            "Poses",
            "Expressions",
            "Targets / Morphs",
            "Proxies",
            "Rigs",
            "Props",
            "Skyboxes",
            "Floors",
            "Animations",
            "Eyes / Eyebrows / Lashes"
        ])
        self.category_filter.currentIndexChanged.connect(lambda: self.filter_browser_grid())
        search_row.addWidget(self.category_filter, 1)
        left_lay.addLayout(search_row)

        self.grid_scroll = QScrollArea()
        self.grid_scroll.setWidgetResizable(True)
        self.grid_scroll.setMinimumWidth(165)
        self.grid_container = QWidget()
        self.grid_layout = QGridLayout(self.grid_container)
        self.grid_layout.setSpacing(6)
        self.grid_layout.setContentsMargins(4, 4, 4, 4)
        self.grid_layout.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.grid_scroll.setWidget(self.grid_container)
        left_lay.addWidget(self.grid_scroll, 1)

        main_splitter.addWidget(left_pane)

        # RIGHT PANE: Tall Deep Inspector Matrix + Compact 2-Column Batch Actions
        right_pane = QWidget()
        right_lay = QVBoxLayout(right_pane)
        right_lay.setContentsMargins(4, 0, 0, 0)
        right_lay.setSpacing(6)

        inspection_group = QGroupBox("Target Package Deep Inspector Matrix")
        inspection_group.setStyleSheet(
            "QGroupBox { margin-top: 12px; padding-top: 10px; font-weight: bold; } "
            "QGroupBox::title { subcontrol-origin: margin; subcontrol-position: top left; left: 8px; padding: 0 4px; }"
        )
        inspection_layout = QVBoxLayout(inspection_group)
        inspection_layout.setContentsMargins(6, 14, 6, 6)
        inspection_layout.setSpacing(4)

        self.inspect_tabs = QTabWidget()
        self.preview_canvas = PanZoomImageViewer(
            "Select an item card to inspect properties.\n(Wheel = Zoom • Drag = Pan • Double-Click = Reset)",
            min_height=240,
        )
        self.inspect_tabs.addTab(self.preview_canvas, "🔍 Inspection Image")

        self.meta_display = QTextEdit()
        self.meta_display.setReadOnly(True)
        self.meta_display.setStyleSheet("font-family: 'Courier New', monospace; font-size: 11px;")
        self.inspect_tabs.addTab(self.meta_display, "📄 Asset Profile Logs")

        self.readme_display = QTextEdit()
        self.readme_display.setReadOnly(True)
        self.readme_display.setStyleSheet("font-family: 'Courier New', monospace; font-size: 11px; background-color: #1e1e1e; color: #ffffff;")
        self.inspect_tabs.addTab(self.readme_display, "📖 Internal Readme Guide")

        inspection_layout.addWidget(self.inspect_tabs, 1)
        right_lay.addWidget(inspection_group, 1)

        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        right_lay.addWidget(self.progress_bar)

        # Compact 2-Column Batch Actions Grid (no giant full-width stacked bars)
        ops_group = QGroupBox("Batch Repository Actions")
        ops_grid = QGridLayout(ops_group)
        ops_grid.setContentsMargins(6, 12, 6, 6)
        ops_grid.setSpacing(4)

        self.btn_download = QPushButton("📥 Download Selected")
        self.btn_download.setEnabled(False)
        self.btn_download.setStyleSheet("font-weight: bold; padding: 4px 8px;")
        self.btn_download.clicked.connect(self.execute_download_pipeline)
        ops_grid.addWidget(self.btn_download, 0, 0)

        self.btn_download_repo = QPushButton("🌐 Download All Visible")
        self.btn_download_repo.setStyleSheet("font-weight: bold; padding: 4px 8px;")
        self.btn_download_repo.clicked.connect(self.execute_repo_bulk_download)
        ops_grid.addWidget(self.btn_download_repo, 0, 1)

        self.btn_extract = QPushButton("📦 Unpack & Sort Files")
        self.btn_extract.setStyleSheet("font-weight: bold; padding: 4px 8px;")
        self.btn_extract.clicked.connect(self.execute_extraction_pipeline)
        ops_grid.addWidget(self.btn_extract, 1, 0)

        self.btn_convert_pbr = QPushButton("🎨 Convert Folder PBR...")
        self.btn_convert_pbr.setToolTip("Batch-convert all .mhmat files inside a chosen folder to MakeHuman 2 PBR")
        self.btn_convert_pbr.setStyleSheet("padding: 4px 8px;")
        self.btn_convert_pbr.clicked.connect(self.execute_manual_pbr_conversion)
        ops_grid.addWidget(self.btn_convert_pbr, 1, 1)

        self.chk_auto_pbr = QCheckBox("✨ Auto-PBR on Unpack")
        self.chk_auto_pbr.setChecked(True)
        self.chk_auto_pbr.setToolTip("Automatically upgrades legacy .mhmat materials to MakeHuman 2 PBR shader when unpacking")
        ops_grid.addWidget(self.chk_auto_pbr, 2, 0)

        self.btn_cleanup = QPushButton("🧹 Clear Temp Cache")
        self.btn_cleanup.setStyleSheet("padding: 4px 8px;")
        self.btn_cleanup.clicked.connect(self.execute_cleanup_pipeline)
        ops_grid.addWidget(self.btn_cleanup, 2, 1)

        right_lay.addWidget(ops_group)
        main_splitter.addWidget(right_pane)

        # Reflow card columns dynamically when user drags the splitter handle
        main_splitter.splitterMoved.connect(lambda _pos, _idx: self.relayout_browser_grid())
        main_splitter.setChildrenCollapsible(True)
        main_splitter.setSizes([340, 380])

        layout.addWidget(main_splitter, 1)

        self.fetch_remote_manifest()

    def async_pull_thumbnail(self, url, dest_path, card_widget):
        def _on_thumb_finished(success):
            if success and os.path.exists(dest_path):
                card_widget.refresh_thumbnail_preview()
                if self.selected_card == card_widget:
                    pix = QPixmap(dest_path)
                    if not pix.isNull():
                        self.preview_canvas.setPixmap(pix)
            else:
                card_widget.thumb_label.setText("📦 No Local Preview\n[Ready to Sync]")
                card_widget.thumb_label.setStyleSheet(
                    "background-color: rgba(0, 0, 0, 40); color: #888888; font-size: 9px; border: 1px dashed #444444; border-radius: 2px;"
                )
                if self.selected_card == card_widget:
                    self.preview_canvas.clear()
                    self.preview_canvas.setText("📦 Pack Staged\n[No Preview Image Available]")

        worker = QuickThumbWorker(url, dest_path, self)
        worker.done.connect(_on_thumb_finished)
        self._thumb_threads.append(worker)
        worker.finished.connect(lambda w=worker: self._thumb_threads.remove(w) if w in self._thumb_threads else None)
        worker.start()

    def highlight_asset(self, asset_card):
        self.selected_card = asset_card
        if hasattr(self, 'inspect_tabs'):
            self.inspect_tabs.setCurrentIndex(0)

        env = self.mh_glob.env
        cache_dir = os.path.normpath(os.path.join(env.path_userdata, "downloads", env.basename, "render"))

        raw_url, raw_bname = asset_card._build_thumb_url_and_name()

        clean_key_base = asset_card.key
        for pref in ("hm08-", "common-", "fantasy-", "mh2bot-", "legacy-"):
            if clean_key_base.lower().startswith(pref):
                clean_key_base = clean_key_base[len(pref):]
                break
        clean_key_base = (
            clean_key_base.replace(".zip", "")
            .replace("_unzip", "")
            .replace("_Kit", "")
            .replace("_kit", "")
            .lower()
        )
        if clean_key_base.startswith("pd_"):
            clean_key_base = clean_key_base[3:]
        if "wonder_woman" in clean_key_base:
            clean_key_base = "ww_kit"
        if "poison_ivy" in clean_key_base:
            clean_key_base = "pduck_ivy"

        possible_names = []
        if raw_bname:
            possible_names.append(f"{asset_card.key}__{raw_bname}")
            possible_names.append(raw_bname)
        possible_names.extend([
            asset_card.key + ".thumb",
            asset_card.key + ".png",
            f"{clean_key_base}.thumb",
            f"{clean_key_base}.png",
            f"{clean_key_base}_demo.png",
        ])

        local_full_res_path = None
        for name in possible_names:
            p1 = os.path.normpath(os.path.join(cache_dir, name))
            if os.path.exists(p1) and os.path.getsize(p1) > 0:
                local_full_res_path = p1
                break
            p2 = os.path.normpath(os.path.join(self.local_install_destination, name))
            if os.path.exists(p2) and os.path.getsize(p2) > 0:
                local_full_res_path = p2
                break

        high_res_pixmap = QPixmap(local_full_res_path) if local_full_res_path else QPixmap()
        if not high_res_pixmap.isNull():
            self.preview_canvas.setPixmap(high_res_pixmap)
            if max(high_res_pixmap.width(), high_res_pixmap.height()) <= 160 and raw_url and raw_bname:
                full_target = os.path.normpath(os.path.join(cache_dir, f"{asset_card.key}__{raw_bname}"))
                if local_full_res_path != full_target:
                    self.async_pull_thumbnail(raw_url, full_target, asset_card)
        elif raw_url and raw_bname:
            self.preview_canvas.clear()
            self.preview_canvas.setText("🔄 Fetching Full-Resolution Preview...")
            full_target = os.path.normpath(os.path.join(cache_dir, f"{asset_card.key}__{raw_bname}"))
            self.async_pull_thumbnail(raw_url, full_target, asset_card)
        else:
            self.preview_canvas.clear()
            self.preview_canvas.setText("📦 Pack Staged\n[No Preview Cache discovered]")

        target_zip_file = os.path.normpath(os.path.join(self.local_install_destination, asset_card.key if asset_card.key.endswith(".zip") else f"{asset_card.key}.zip"))
        disk_status = "🟢 [STAGED & READY TO UNPACK]" if os.path.exists(target_zip_file) else "❌ [NOT DOWNLOADED YET]"

        readme_content = ""
        if os.path.exists(target_zip_file):
            try:
                with zipfile.ZipFile(target_zip_file, 'r') as arch:
                    doc_files = [f for f in arch.namelist() if any(k in f.lower() for k in ["readme", "read_me", ".txt", ".md"])]
                    if doc_files:
                        doc_files.sort(key=lambda x: 0 if "readme" in x.lower() else 1)
                        first_doc = next(iter(doc_files))
                        with arch.open(first_doc) as f:
                            readme_content = f.read().decode('utf-8', errors='ignore')
            except Exception as e:
                readme_content = f"[Documentation Extraction Failure]: {str(e)}"
        else:
            readme_content = "⚠️ README documentation will become readable inside this tab immediately after downloading this asset package to your local storage drive."

        self.readme_display.setText(readme_content)

        if asset_card.mode == "PACK_MODE":
            pack_info = asset_card.data
            active_repo_label = self.repo_dropdown.currentText()
            default_license = "Not specified"
            if "CC-By" in active_repo_label or "BY" in active_repo_label:
                default_license = "CC-BY (Repo Default)"
            elif "CCO" in active_repo_label or "0" in active_repo_label:
                default_license = "CC0 (Repo Default)"
            elif "AGPL" in active_repo_label:
                default_license = "AGPL (Repo Default)"

            descr = str(pack_info.get("descr", "No description listed.")).strip()
            author = str(pack_info.get("author", "Not specified")).strip()
            license_val = str(pack_info.get("license", default_license)).strip()
            base_mesh = str(pack_info.get("base", "hm08")).strip()
            pack_type = str(pack_info.get("type", "Standard Variant")).strip()
            size_val = str(pack_info.get("size", "Unknown")).strip()
            url_val = str(pack_info.get("url", "None")).strip()
            thumb_val = str(pack_info.get("thumb", "None")).strip()

            known_keys = {"descr", "author", "license", "base", "type", "size", "url", "thumb"}
            extra_lines = [
                f"{str(k).upper()}: {str(v).strip()}"
                for k, v in pack_info.items()
                if k not in known_keys
            ]
            extra_block = ("\n" + "\n".join(extra_lines)) if extra_lines else ""

            metadata_text = (
                f"== PACKAGE IDENTITY ARCHIVE ==\n"
                f"TARGET PACK:         {asset_card.key}\n"
                f"STATUS:              {disk_status}\n"
                f"DESCRIPTION:         {descr}\n"
                f"AUTHOR:              {author}\n"
                f"LICENSE:             {license_val}\n"
                f"BASE MESH:           {base_mesh}\n"
                f"MANIFEST REPO TYPES: {pack_type}\n"
                f"FILE SIZE:           {size_val} MB\n"
                f"REMOTE URL:          {url_val}\n"
                f"THUMBNAIL URL:       {thumb_val}"
                f"{extra_block}\n"
                f"CACHE PATH:          {target_zip_file}"
            )

        else:
            metadata_text = (
                f"== INDIVIDUAL ASSET LOGS ==\n"
                f"ID INDEX:    {str(asset_card.data.get('id', asset_card.key))}\n"
                f"TITLE:       {asset_card.data.get('title', 'Generic Bundle')}\n"
                f"STATUS:      {disk_status}\n"
                f"FILE COUNT:  {len(asset_card.data.get('files', []))}\n"
                f"ROUTING:     Staging Stream active"
            )
        self.meta_display.setText(metadata_text)

        if len(self.download_cart) > 0:
            self.btn_download.setText(f"📥 Download All in Cart ({len(self.download_cart)} Items)")
        else:
            self.btn_download.setText(f"📥 Download Highlighted: {asset_card.key}")

        self.btn_download.setEnabled(True)

    def execute_manual_pbr_conversion(self):
        from PySide6.QtWidgets import QFileDialog
        from auto_mhmat_fixer2 import convert_folder_mhmats_to_pbr

        folder = QFileDialog.getExistingDirectory(
            self, "Select Folder to Convert .mhmat Files to PBR", self.mh_glob.env.path_userdata
        )
        if not folder:
            return
        converted, skipped, logs = convert_folder_mhmats_to_pbr(folder)
        summary = f"PBR Conversion Complete!\n\nConverted: {converted} .mhmat file(s)\nAlready PBR / Skipped: {skipped}"
        if logs:
            self.meta_display.setText("\n".join(logs))
        QMessageBox.information(self, "PBR Material Converter", summary)

    def get_current_repo_path(self):
        if hasattr(self, 'repo_dropdown') and self.repo_dropdown:
            active_text = self.repo_dropdown.currentText()
            return self.repositories.get(active_text, "Makehuman-2/MH2_Asset_Repository_CC-By").strip()
        return "Makehuman-2/MH2_Asset_Repository_CC-By"

    def switch_view_mode(self, mode):
        self.current_view_mode = mode
        self.btn_view_all.setChecked(mode == "ALL")
        self.btn_view_favs.setChecked(mode == "FAVORITES")
        self.btn_view_cart.setChecked(mode == "CART")
        self.filter_browser_grid()

    def sync_cart_label_counters(self):
        self.btn_view_cart.setText(f"🛒 Cart ({len(self.download_cart)})")
        self.btn_download.setEnabled(bool(self.download_cart or self.selected_card))

    def load_local_favorites_database(self):
        if os.path.exists(self.favorites_storage_file):
            try:
                with open(self.favorites_storage_file, 'r') as f:
                    self.favorites_db = json.load(f)
                if "assets" not in self.favorites_db:
                    self.favorites_db = {"assets": []}
            except Exception:
                self.favorites_db = {"assets": []}

    def save_local_favorites_database(self):
        try:
            os.makedirs(os.path.dirname(self.favorites_storage_file), exist_ok=True)
            with open(self.favorites_storage_file, 'w') as f:
                json.dump(self.favorites_db, f, indent=4)
        except Exception as e:
            print(f"[MH2 Archive Error] Failed to write database parameters: {str(e)}")

    def fetch_remote_manifest(self):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        self.selected_card = None

        if hasattr(self, 'preview_canvas') and self.preview_canvas:
            self.preview_canvas.clear()
            self.preview_canvas.setText("Select an item card to inspect properties.")
        if hasattr(self, 'meta_display') and self.meta_display:
            self.meta_display.clear()

        while self.grid_layout.count():
            item = self.grid_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if self.mh_glob.baseClass is None:
            allowprefix = ["common", "legacy"]
            parentmesh = None
        else:
            parentmesh = self.mh_glob.baseClass.baseInfo.get("parentmesh")
            allowprefix = ["common", "legacy", self.mh_glob.env.basename]
            if self.mh_glob.env.basename in ("fantasy", "mh2bot"):
                allowprefix.append("hm08")

        if parentmesh:
            allowprefix.append(parentmesh)

        active_repo = self.repo_dropdown.currentText()
        repo_path = self.repositories.get(active_repo, "Makehuman-2/MH2_Asset_Repository_CC-By").strip()
        raw_host = ".".join(["raw", "githubusercontent", "com"])

        if repo_path.startswith("http"):
            manifest_url = repo_path
        else:
            manifest_url = f"https://{raw_host}/{repo_path}/main/community_packs.json".replace(" ", "")

        try:
            req = urllib.request.Request(manifest_url, headers={"User-Agent": "Mozilla/5.0"})
            with safe_urlopen(req, timeout=10) as response:
                self.manifest_data = json.loads(response.read().decode('utf-8'))
            columns_limit = 2
            row, col = 0, 0

            if "packs" in self.manifest_data:
                packs = self.manifest_data.get("packs", {})
                for pack_key, pack_info in packs.items():
                    if "-" not in pack_key:
                        card = MH2AssetCard(pack_key, pack_info, "PACK_MODE", self)
                        self.grid_layout.addWidget(card, row, col)
                        col += 1
                        if col >= columns_limit:
                            col = 0
                            row += 1
                        continue

                    parts = pack_key.split("-")
                    first_part = next(iter(parts))
                    pack_prefixes = [p.strip() for p in first_part.split(",")]
                    if not any(p in allowprefix for p in pack_prefixes):
                        continue

                    card = MH2AssetCard(pack_key, pack_info, "PACK_MODE", self)
                    self.grid_layout.addWidget(card, row, col)
                    col += 1
                    if col >= columns_limit:
                        col = 0
                        row += 1
            if "assets" in self.manifest_data:
                assets = self.manifest_data.get("assets", [])
                for index, asset_data in enumerate(assets):
                    asset_key = asset_data.get("id", f"asset_{index}")
                    card = MH2AssetCard(asset_key, asset_data, "ASSET_MODE", self)
                    self.grid_layout.addWidget(card, row, col)
                    col += 1
                    if col >= columns_limit:
                        col = 0
                        row += 1
            self.filter_browser_grid()
        except Exception as e:
            if hasattr(self, 'meta_display') and self.meta_display is not None:
                self.meta_display.setText(f"Manifest synchronization failure: {str(e)}\nTarget: {manifest_url}")

        self.sync_cart_label_counters()
        QApplication.restoreOverrideCursor()

    def on_dev_mode_toggled(self, checked):
        if not checked:
            self.download_cart = [k for k in self.download_cart if not str(k).lower().startswith("legacy-")]
            self.sync_cart_label_counters()
        self.filter_browser_grid()

    def filter_browser_grid(self):
        query = self.search_bar.text().lower().strip()
        dev_mode = hasattr(self, 'chk_dev_mode') and self.chk_dev_mode.isChecked()
        selected_cat = self.category_filter.currentText() if hasattr(self, 'category_filter') else "All Categories"

        cat_aliases = {
            "Clothes": {"clothes", "clothing"},
            "Hair": {"hair"},
            "Skins / Materials": {"skin", "skins", "material", "materials"},
            "Models": {"model", "models"},
            "Poses": {"pose", "poses"},
            "Expressions": {"expression", "expressions"},
            "Targets / Morphs": {"target", "targets"},
            "Proxies": {"proxy", "proxymeshes"},
            "Rigs": {"rig", "rigs"},
            "Props": {"prop", "props"},
            "Skyboxes": {"skybox"},
            "Floors": {"floor"},
            "Animations": {"animation", "animations"},
            "Eyes / Eyebrows / Lashes": {"eye", "eyes", "eyebrow", "eyebrows", "eyelash", "eyelashes", "teeth", "tongue"}
        }
        target_slugs = cat_aliases.get(selected_cat, set())

        for i in range(self.grid_layout.count()):
            card = self.grid_layout.itemAt(i).widget()
            if isinstance(card, MH2AssetCard):
                if str(card.key).lower().startswith("legacy-") and not dev_mode:
                    card.hide()
                    continue

                if self.current_view_mode == "FAVORITES" and card.key not in self.favorites_db["assets"]:
                    card.hide()
                    continue
                if self.current_view_mode == "CART" and card.key not in self.download_cart:
                    card.hide()
                    continue

                if target_slugs:
                    raw_type = card.data.get("type", "")
                    if isinstance(raw_type, list):
                        card_types = {str(t).strip().lower() for t in raw_type}
                    else:
                        card_types = {t.strip().lower() for t in str(raw_type).split(",") if t.strip()}

                    fallback_text = f"{card.key} {card.data.get('descr', '')} {card.data.get('description', '')}".lower()
                    matches_type = bool(card_types & target_slugs) or (not card_types and any(s in fallback_text for s in target_slugs))
                    if not matches_type:
                        card.hide()
                        continue

                title = str(card.data.get("title", card.data.get("name", card.key))).lower()
                descr = str(card.data.get("descr", card.data.get("description", ""))).lower()

                if query and (query not in title and query not in descr):
                    card.hide()
                else:
                    card.show()

        self.relayout_browser_grid()

    def relayout_browser_grid(self):
        if not hasattr(self, 'grid_scroll') or not hasattr(self, 'grid_layout'):
            return

        viewport_w = self.grid_scroll.viewport().width()
        card_w = 145
        spacing = self.grid_layout.spacing()
        margins = self.grid_layout.contentsMargins()
        usable_w = max(viewport_w - margins.left() - margins.right(), card_w)

        columns_limit = max(1, (usable_w + spacing) // (card_w + spacing))

        cards = []
        while self.grid_layout.count():
            item = self.grid_layout.takeAt(0)
            w = item.widget()
            if isinstance(w, MH2AssetCard):
                cards.append(w)

        row, col = 0, 0
        for card in cards:
            if card.isHidden():
                self.grid_layout.addWidget(card, 0, 0)
                continue
            self.grid_layout.addWidget(card, row, col)
            col += 1
            if col >= columns_limit:
                col = 0
                row += 1

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.relayout_browser_grid()

    def execute_download_pipeline(self):
        if self.active_batch_processing_queue:
            return
        dev_mode = hasattr(self, 'chk_dev_mode') and self.chk_dev_mode.isChecked()

        if not self.download_cart and self.selected_card:
            queue = [self.selected_card.key]
        else:
            queue = list(self.download_cart)

        if not dev_mode:
            queue = [k for k in queue if not str(k).lower().startswith("legacy-")]

        self.active_batch_processing_queue = queue

        if not self.active_batch_processing_queue:
            QMessageBox.information(self, "No Item Selected", "Please select an available asset card or enable Dev Mode for legacy packs.")
            return

        self.btn_download.setEnabled(False)
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(True)
        self.process_next_queue_element()



    def process_next_queue_element(self):

        if not self.active_batch_processing_queue:
            self.progress_bar.setVisible(False)
            self.btn_download.setEnabled(True)
            self.meta_display.setText("All pipeline package download processes finished successfully!")
            QMessageBox.information(self, "Download Complete", "Staged operations built successfully! Ready to run Extract loops.")
            return

        target_key = str(self.active_batch_processing_queue[0]).strip()
        if "packs" in self.manifest_data and target_key in self.manifest_data["packs"]:
            pack_info = self.manifest_data["packs"][target_key]
        elif "assets" in self.manifest_data and isinstance(self.manifest_data["assets"], list):
            pack_info = next((a for a in self.manifest_data["assets"] if str(a.get("id")) == target_key), None)
            if not pack_info:
                pack_info = {"files": [target_key], "url": target_key}
        else:
            pack_info = {"files": [target_key], "url": target_key}

        self.meta_display.setText(f"Processing download pipeline task: {target_key}...")
        active_repo = self.repo_dropdown.currentText()
        repo_path = self.repositories.get(active_repo, "Makehuman-2/MH2_Asset_Repository_CC-By")
        
        if repo_path.startswith("http"):
            if "://githubusercontent.com" in repo_path:
                parts = repo_path.split("://githubusercontent.com")[-1].strip("/").split("/")
                if len(parts) >= 2:
                    repo_path = f"{parts[0]}/{parts[1]}"

        worker = AssetDownloadWorker(pack_info, self.local_install_destination, repo_path)
        worker.progress_signal.connect(self.progress_bar.setValue)
        worker.log_signal.connect(self.meta_display.setText)
        worker.finished_signal.connect(self.pipeline_element_download_finished)
        self._dl_workers.append(worker)
        worker.finished.connect(lambda w=worker: self._dl_workers.remove(w) if w in self._dl_workers else None)
        worker.start()

    def pipeline_element_download_finished(self, success, message):
        if not self.active_batch_processing_queue:
            return

        completed_key = self.active_batch_processing_queue.pop(0)
        if completed_key in self.download_cart:
            self.download_cart.remove(completed_key)
        self.sync_cart_label_counters()

        if success:
            try:
                staged_zip = os.path.normpath(os.path.join(self.local_install_destination, completed_key if completed_key.endswith(".zip") else f"{completed_key}.zip"))
                if os.path.exists(staged_zip):
                    with zipfile.ZipFile(staged_zip, 'r') as archive:
                        manifest_thumb_name = None
                        if "packs" in self.manifest_data and completed_key in self.manifest_data["packs"]:
                            manifest_thumb_url = self.manifest_data["packs"][completed_key].get("thumb", "")
                            if manifest_thumb_url:
                                manifest_thumb_name = os.path.basename(manifest_thumb_url).strip()
                        
                        internal_img = None
                        if manifest_thumb_name and manifest_thumb_name in archive.namelist():
                            internal_img = manifest_thumb_name
                        else:
                            internal_img = next((f for f in archive.namelist() if f.lower().endswith(('.thumb', '.png', '.jpg', '.jpeg'))), None)
                            
                        if internal_img:
                            render_cache_dir = os.path.normpath(os.path.join(self.mh_glob.env.path_userdata, "downloads", self.mh_glob.env.basename, "render"))
                            os.makedirs(render_cache_dir, exist_ok=True)
                            target_thumbnail_dest = os.path.join(render_cache_dir, completed_key + ".thumb")
                            
                            with archive.open(internal_img) as source_img, open(target_thumbnail_dest, 'wb') as dest_file:
                                dest_file.write(source_img.read())
            except Exception as img_err:
                print(f"[Image Extract Error] {str(img_err)}")
                
            for i in range(self.grid_layout.count()):
                w = self.grid_layout.itemAt(i).widget()
                if isinstance(w, MH2AssetCard) and w.key == completed_key:
                    w.refresh_thumbnail_preview()
                    w.update_card_ui_states()
                    if self.selected_card == w:
                        self.highlight_asset(w)
                    break
        else:
            print(f"[Queue Skip Alert] Target package '{completed_key}' failed: {message}")
            if hasattr(self, 'meta_display') and self.meta_display:
                self.meta_display.append(f"\n⚠️ [SKIPPED] {completed_key} failed to sync or stage.")

        self.process_next_queue_element()

    def execute_extraction_pipeline(self):
        """Unpacks staged zip packages and Creator Portal asset folders using manifest metadata."""
        if not os.path.exists(self.local_install_destination):
            QMessageBox.warning(self, "Queue Empty", "Staging cache folder not found.\nPlease download packages first.")
            return

        staged_entries = os.listdir(self.local_install_destination)
        staged_zips = [f for f in staged_entries if f.lower().endswith('.zip')]
        staged_dirs = [f for f in staged_entries if os.path.isdir(os.path.join(self.local_install_destination, f))]

        if not staged_zips and not staged_dirs:
            QMessageBox.information(self, "Nothing to Unpack", "No staged zip packages or asset folders found.")
            return

        try:
            from core.importfiles import AssetPack
            unzipper = AssetPack()
        except ImportError:
            QMessageBox.critical(self, "Engine Error", "Failed to interface with MakeHuman 2's core AssetPack module.")
            return

        default_mesh = self.mh_glob.env.basename if self.mh_glob.env.basename else "hm08"
        user_data_path = os.path.normpath(self.mh_glob.env.path_userdata)

        type_map = {
            "clothes": "clothes", "clothing": "clothes",
            "hair": "hair",
            "eyebrows": "eyebrows", "eyebrow": "eyebrows",
            "eyelashes": "eyelashes", "eyelash": "eyelashes",
            "teeth": "teeth",
            "tongue": "tongue",
            "eyes": "eyes", "eye": "eyes",
            "skin": "skins", "skins": "skins",
            "target": "target", "targets": "target",
            "proxy": "proxy", "proxymeshes": "proxy",
            "pose": "poses", "poses": "poses",
            "expression": "expressions", "expressions": "expressions",
            "animation": "animations", "animations": "animations",
            "rig": "rigs", "rigs": "rigs",
            "prop": "props", "props": "props",
            "model": "models", "models": "models",
            "skybox": "skybox",
            "floor": "floor"
        }

        def normalize_types(raw_type):
            if isinstance(raw_type, list):
                items = [str(t).strip().lower() for t in raw_type]
            elif isinstance(raw_type, str) and raw_type.strip():
                items = [t.strip().lower() for t in raw_type.split(",")]
            else:
                items = []
            return [type_map.get(t, t) for t in items if t]

        def copy_and_sanitize_file(src, dst):
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            if os.path.exists(dst + "bin"):
                try:
                    os.remove(dst + "bin")
                except Exception:
                    pass
            if dst.lower().endswith(".mhmat"):
                with open(src, "r", encoding="utf-8", errors="ignore") as f_in:
                    lines = f_in.readlines()
                cleaned = []
                for line in lines:
                    if any(line.startswith(k) for k in ["ambientColor", "diffuseColor", "specularColor", "emissiveColor", "colorationColor", "glassColor"]):
                        line = " ".join(p.rstrip(",") for p in line.split()) + "\n"
                    cleaned.append(line)
                with open(dst, "w", encoding="utf-8") as f_out:
                    f_out.writelines(cleaned)
                if getattr(self.mh_glob.env, "auto_pbr", True):
                    from auto_mhmat_fixer2 import convert_mhmat_to_pbr
                    convert_mhmat_to_pbr(dst)
            else:
                shutil.copy2(src, dst)


        def classify_directory_for_multitype(dir_path, rel_lower, files_in_dir, allowed):
            exts = {os.path.splitext(f)[1].lower() for f in files_in_dir}

            # 1. Explicit subfolder match first
            for candidate in allowed:
                if candidate in rel_lower.split("/") or candidate in rel_lower:
                    return candidate

            # 2. Extension-based detection
            if (".target" in exts or ".npz" in exts) and "target" in allowed:
                return "target"
            if ".proxy" in exts and "proxy" in allowed:
                return "proxy"
            if (".mhp" in exts or ".mhpose" in exts):
                if "expressions" in allowed and "poses" not in allowed:
                    return "expressions"
                if "expressions" in allowed and ("expression" in rel_lower or "face" in rel_lower):
                    return "expressions"
                if "poses" in allowed:
                    return "poses"

            if ".bvh" in exts and "animations" in allowed:
                return "animations"
            if ".mhskel" in exts and "rigs" in allowed:
                return "rigs"
            if ".mhm" in exts and "models" in allowed:
                return "models"


            # 3. Material-only folder (no .mhclo or .obj) -> skins
            if "skins" in allowed and ".mhclo" not in exts and ".obj" not in exts and ".mhmat" in exts:
                return "skins"

            # 4. Inspect .mhclo tags/names when both clothes and hair are allowed
            if "hair" in allowed and "clothes" in allowed and ".mhclo" in exts:
                for fname in files_in_dir:
                    if fname.lower().endswith(".mhclo"):
                        mhclo_path = os.path.join(dir_path, fname)
                        try:
                            with open(mhclo_path, "r", encoding="utf-8", errors="ignore") as f:
                                header = f.read(1024).lower()
                            if "hair" in fname.lower() or "tag hair" in header or "wig" in header:
                                return "hair"
                        except Exception:
                            pass
                return "clothes"

            return allowed[0] if allowed else "clothes"

        processed_count = 0
        failed_count = 0

        # 1. Process ZIP archives (Pack Mode) using community_packs.json metadata
        for zip_file in staged_zips:
            staged_zip_path = os.path.normpath(os.path.join(self.local_install_destination, zip_file))
            pack_info = self.manifest_data.get("packs", {}).get(zip_file, {})
            allowed_types = normalize_types(pack_info.get("type", ""))
            manifest_base = str(pack_info.get("base", "")).strip().lower()

            try:
                self.meta_display.setText(f"Unpacking: {zip_file}...")
                temp_dir, error = unzipper.unZip(staged_zip_path)
                if error:
                    raise ValueError(error)

                for root, dirs, files in os.walk(temp_dir):
                    if not files:
                        continue

                    rel_path = os.path.relpath(root, temp_dir).replace("\\", "/")
                    rel_parts = [p for p in rel_path.split("/") if p and p != "."]
                    rel_lower = rel_path.lower()
                    exts_in_dir = {os.path.splitext(f)[1].lower() for f in files}

                    # Respect "base" from community_packs.json first, then path hints
                    if manifest_base:
                        active_mesh = manifest_base
                    elif "fantasy" in rel_lower or "fantasy" in zip_file.lower():
                        active_mesh = "fantasy"
                    elif "mh2bot" in rel_lower or "mh2bot" in zip_file.lower():
                        active_mesh = "mh2bot"
                    else:
                        active_mesh = default_mesh


                    # Respect "type" from community_packs.json
                    if len(allowed_types) == 1:
                        category = allowed_types[0]
                    else:
                        candidates = allowed_types if allowed_types else list(type_map.values())
                        category = classify_directory_for_multitype(root, rel_lower, files, candidates)

                        if not category:
                            if ".target" in exts_in_dir or ".npz" in exts_in_dir:
                                category = "target"
                            elif ".proxy" in exts_in_dir:
                                category = "proxy"
                            elif ".mhp" in exts_in_dir or ".mhpose" in exts_in_dir:
                                if "expression" in zip_file.lower() or "expression" in rel_lower:
                                    category = "expressions"
                                else:
                                    category = "poses"
                            elif ".mhs" in exts_in_dir:
                                category = "expressions"
                            elif ".bvh" in exts_in_dir:
                                category = "animations"
                            elif ".mhskel" in exts_in_dir:
                                category = "rigs"
                            else:
                                category = allowed_types if allowed_types else "clothes"

                    # Determine the asset's own folder name so textures stay with their .mhclo or .proxy
                    mesh_descriptor_files = [
                        os.path.splitext(f)[0] for f in files
                        if f.lower().endswith((".mhclo", ".proxy"))
                    ]
                    skip_names = {
                        "data", "clothes", "hair", "eyes", "eyebrows", "eyelashes",
                        "teeth", "tongue", "skins", "proxy", "target", "hm08",
                        "fantasy", "common", "materials", "textures"
                    }
                    if len(mesh_descriptor_files) == 1:
                        asset_folder = mesh_descriptor_files[0]
                    elif rel_parts and rel_parts[-1].lower() not in skip_names:
                        asset_folder = rel_parts[-1]
                    else:
                        asset_folder = os.path.splitext(zip_file)[0].replace("hm08-", "").replace("common-", "").replace("fantasy-", "")

                    # Build final destination directory
                    if category in ["themes", "models"]:
                        dest_dir = os.path.join(user_data_path, category)
                    elif category in ["skybox", "floor"]:
                        dest_dir = os.path.join(user_data_path, "shaders", category, asset_folder)
                    elif category == "target":
                        if rel_parts and rel_parts[-1].lower() == "icons":
                            dest_dir = os.path.join(user_data_path, "target", active_mesh, "icons")
                        else:
                            target_sub = rel_parts[-1] if (rel_parts and rel_parts[-1].lower() not in skip_names) else "community"
                            dest_dir = os.path.join(user_data_path, "target", active_mesh, target_sub)
                    elif category in ["rigs", "poses", "expressions", "animations"]:
                        dest_dir = os.path.join(user_data_path, category, active_mesh)
                    elif category == "props":
                        dest_dir = os.path.join(user_data_path, "props", asset_folder)
                    elif category in ["eyes", "skins"]:
                        dest_dir = os.path.join(user_data_path, category, active_mesh)
                    else:
                        dest_dir = os.path.join(user_data_path, category, active_mesh, asset_folder)

                    for file in files:
                        src_file = os.path.join(root, file)

                        file_category = category
                        if file.lower().endswith((".mhpose", ".mhp")) and "expressions" in allowed_types and "poses" in allowed_types:
                            try:
                                with open(src_file, "r", encoding="utf-8", errors="ignore") as f_pose:
                                    pose_text = f_pose.read(1024).lower()
                                if "expression" in file.lower() or "tag expression" in pose_text:
                                    file_category = "expressions"
                                else:
                                    file_category = "poses"
                            except Exception:
                                pass

                        if file_category == "target":
                            if (rel_parts and rel_parts[-1].lower() == "icons") or file.lower().endswith(".png"):
                                final_dst = os.path.join(user_data_path, "target", active_mesh, "icons", file)
                            else:
                                target_sub = rel_parts[-1] if (rel_parts and rel_parts[-1].lower() not in skip_names) else "community"
                                final_dst = os.path.join(user_data_path, "target", active_mesh, target_sub, file)
                        elif file_category in ["rigs", "poses", "expressions", "animations"]:
                            final_dst = os.path.join(user_data_path, file_category, active_mesh, file)
                        elif len(mesh_descriptor_files) > 1:
                            item_base = os.path.splitext(file)[0]
                            matched_owner = next((m for m in mesh_descriptor_files if item_base.lower().startswith(m.lower())), item_base)
                            final_dst = os.path.join(user_data_path, file_category, active_mesh, matched_owner, file)
                        else:
                            final_dst = os.path.join(dest_dir, file)

                        copy_and_sanitize_file(src_file, final_dst)



                unzipper.cleanupUnzip()
                processed_count += 1
            except Exception as e:
                print(f"[Batch Extract Failed] {zip_file}: {str(e)}")
                failed_count += 1

        # 2. Process Creator Portal Staged Folders (Asset Mode)
        for folder_id in staged_dirs:
            staged_folder = os.path.join(self.local_install_destination, folder_id)
            asset_meta = next(
                (a for a in self.manifest_data.get("assets", []) if str(a.get("id")) == folder_id),
                {}
            )
            allowed_types = normalize_types(asset_meta.get("type", "clothes"))
            category = allowed_types[0] if allowed_types else "clothes"

            if category == "target":
                dest_dir = os.path.join(user_data_path, "target", default_mesh, "community")
            elif category in ["rigs", "poses", "expressions", "animations"]:
                dest_dir = os.path.join(user_data_path, category, default_mesh)
            else:
                dest_dir = os.path.join(user_data_path, category, default_mesh, folder_id)

            for fname in os.listdir(staged_folder):
                src_file = os.path.join(staged_folder, fname)
                if os.path.isfile(src_file):
                    copy_and_sanitize_file(src_file, os.path.join(dest_dir, fname))
            processed_count += 1

        self.mh_glob.MainWindow.syncRepositories()
        completion_msg = f"Batch extraction complete!\nSuccessfully Unpacked: {processed_count} packages."
        if failed_count > 0:
            completion_msg += f"\nSkipped Errors: {failed_count} packages."
        self.meta_display.setText(completion_msg)
        QMessageBox.information(self, "Batch Process Finished", completion_msg)

    def execute_repo_bulk_download(self):

        visible_keys = []
        for i in range(self.grid_layout.count()):
            card = self.grid_layout.itemAt(i).widget()
            if isinstance(card, MH2AssetCard) and not card.isHidden():
                visible_keys.append(card.key)
        if not visible_keys:
            QMessageBox.information(self, "No Packs Found", "There are no visible asset packs to download in this repository view right now.")
            return
        confirm = QMessageBox.question(
            self,
            "Confirm Bulk Download",
            f"Are you sure you want to download ALL {len(visible_keys)} visible packs in this repository view back-to-back?",
            QMessageBox.Yes | QMessageBox.No
        )
        if confirm == QMessageBox.Yes:
            self.active_batch_processing_queue = list(visible_keys)
            self.btn_download.setEnabled(False)
            self.progress_bar.setValue(0)
            self.progress_bar.setVisible(True)
            self.process_next_queue_element()

    def execute_cleanup_pipeline(self):
        if not os.path.exists(self.local_install_destination):
            return
        try:
            shutil.rmtree(self.local_install_destination)
            os.makedirs(self.local_install_destination, exist_ok=True)
            self.meta_display.setText("Staging folders cache completely cleared.")
            QMessageBox.information(self, "Cleared", "Temporary staging folders cache cleared successfully.")
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
# ============================================
# SECTION 4: THE MAIN EXTENSION ANCHOR HOOKS
# ============================================
class MH2ArchiveExtension:
    def __init__(self, mh_app, mh_glob, pluginname):
        self.mh_app = mh_app
        self.mh_glob = mh_glob
        self.mainwindow = mh_glob.MainWindow
        self.repo = mh_glob.pluginRepo
        self.pluginname = pluginname
        self.dock = None
        self.panel = None

    def initialize(self):
        """Assembles, binds, and positions the extension interface natively."""
        self.dock = QDockWidget("MH2 Asset Archive Portal (Standalone Edition)", self.mainwindow)
        self.panel = MH2AssetBrowserPanel(self, self.mh_glob)
        self.dock.setWidget(self.panel)
        self.mainwindow.addDockWidget(Qt.RightDockWidgetArea, self.dock)
        self.dock.show()
        
        # Register extension instance inside application environment repositories
        self.repo[self.pluginname] = self
        return True

    def shutdown(self):
        """Executes a clean interface destruction sequence on application exit."""
        if self.dock:
            self.mainwindow.removeDockWidget(self.dock)
            self.dock.close()
            self.dock.deleteLater()
            self.dock = None
        self.panel = None

def load_extension(app, glob):
    """Entry point hook triggered automatically by MakeHuman 2's loader module."""
    name = os.path.abspath(__file__)
    plugin = MH2ArchiveExtension(app, glob, name)
    return plugin.initialize()

def unload_extension(glob):
    """Clean unloader engine callback loop wrapper."""
    name = os.path.abspath(__file__)
    if name in glob.pluginRepo:
        glob.pluginRepo[name].shutdown()
        glob.pluginRepo.pop(name)
