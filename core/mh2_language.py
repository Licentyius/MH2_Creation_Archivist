"""
MakeHuman 2 Language conversion V1.2 by Elvaerwyn_MH2 2026
Adds language packs to the tool (EN / FR / ES / DE / PT / IT / ZH-CN)
"""

import json
import os
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QTabBar,
    QTabWidget,
    QWidget,
)
from mh2_standalone_core import get_app_folder

LANGUAGES = {
    "English": "en",
    "Français": "fr",
    "Español": "es",
    "Deutsch": "de",
    "Português": "pt",
    "Italiano": "it",
    "简体中文": "zh",
}

TRANSLATIONS = {
    # --- Main Top Bar & Tabs ---
    "MakeHuman 2 Standalone Studio": {
        "fr": "Studio Autonome MakeHuman 2",
        "es": "Estudio Independiente MakeHuman 2",
        "de": "MakeHuman 2 Eigenständiges Studio",
        "pt": "Estúdio Autônomo MakeHuman 2",
        "it": "Studio Autonomo MakeHuman 2",
        "zh": "MakeHuman 2 独立工作室",
    },
    "Target Mesh:": {"fr": "Maillage cible :", "es": "Malla objetivo:", "de": "Ziel-Mesh:", "pt": "Malha alvo:", "it": "Mesh target:", "zh": "目标网格:"},
    "Storage:": {"fr": "Stockage :", "es": "Almacenamiento:", "de": "Speicher:", "pt": "Armazenamento:", "it": "Archiviazione:", "zh": "存储位置:"},
    "Sync Legacy Thumbnails": {"fr": "Sync. miniatures", "es": "Sinc. miniaturas", "de": "Vorschaubilder synchr.", "pt": "Sinc. miniaturas", "it": "Sinc. miniature", "zh": "同步旧版缩略图"},
    "Open MH2 Data Folder": {"fr": "Ouvrir dossier MH2", "es": "Abrir carpeta MH2", "de": "MH2-Datenordner öffnen", "pt": "Abrir pasta MH2", "it": "Apri cartella MH2", "zh": "打开 MH2 数据目录"},
    "Auto-PBR (.mhmat)": {"fr": "Auto-PBR (.mhmat)", "es": "Auto-PBR (.mhmat)", "de": "Auto-PBR (.mhmat)", "pt": "Auto-PBR (.mhmat)", "it": "Auto-PBR (.mhmat)", "zh": "自动转 PBR (.mhmat)"},
    "Convert Folder to PBR...": {"fr": "Convertir dossier en PBR...", "es": "Convertir carpeta a PBR...", "de": "Ordner zu PBR konvertieren...", "pt": "Converter pasta para PBR...", "it": "Converti cartella in PBR...", "zh": "批量转换文件夹 PBR..."},
    "Theme:": {"fr": "Thème :", "es": "Tema:", "de": "Design:", "pt": "Tema:", "it": "Tema:", "zh": "主题:"},
    "Reload INI": {"fr": "Recharger INI", "es": "Recargar INI", "de": "INI neu laden", "pt": "Recarregar INI", "it": "Ricarica INI", "zh": "重载配置"},
    "Credits, License & Links ▾": {"fr": "Crédits, Licence et Liens ▾", "es": "Créditos, Licencia y Enlaces ▾", "de": "Credits, Lizenz & Links ▾", "pt": "Créditos, Licença e Links ▾", "it": "Crediti, Licenza e Link ▾", "zh": "致谢、协议与链接 ▾"},
    "Official MH2 Hubs:": {"fr": "Centres officiels MH2 :", "es": "Centros oficiales MH2:", "de": "Offizielle MH2-Hubs:", "pt": "Centros oficiais MH2:", "it": "Hub ufficiali MH2:", "zh": "MH2 官方中心:"},
    "GitHub Repositories": {"fr": "Dépôts GitHub", "es": "Repositorios GitHub", "de": "GitHub-Repositories", "pt": "Repositórios GitHub", "it": "Repository GitHub", "zh": "GitHub 仓库"},
    "Patreon Free Legacy Full Zips": {"fr": "Archives ZIP gratuites Patreon", "es": "ZIPs gratuitos en Patreon", "de": "Kostenlose Patreon-ZIPs", "pt": "ZIPs gratuitos no Patreon", "it": "ZIP gratuiti su Patreon", "zh": "Patreon 免费完整包"},

    # --- Master Suite Tabs ---
    "Community Archive": {"fr": "Archives Communautaires", "es": "Archivo Comunitario", "de": "Community-Archiv", "pt": "Arquivo Comunitário", "it": "Archivio Comunitario", "zh": "社区资源库"},
    "Vault & Cart Downloader": {"fr": "Coffre et Panier", "es": "Bóveda y Carrito", "de": "Tresor & Warenkorb", "pt": "Cofre e Carrinho", "it": "Cassaforte e Carrello", "zh": "宝库与批量下载"},
    "Material Maker": {"fr": "Éditeur de Matériaux", "es": "Editor de Materiales", "de": "Material-Editor", "pt": "Editor de Materiais", "it": "Editor Materiali", "zh": "材质编辑器"},
    "Asset Purger": {"fr": "Nettoyeur de Ressources", "es": "Limpiador de Recursos", "de": "Asset-Bereinigung", "pt": "Limpador de Recursos", "it": "Pulizia Risorse", "zh": "资源清理器"},
    "Creator Upload Studio": {"fr": "Studio de Publication", "es": "Estudio de Subida", "de": "Creator-Upload-Studio", "pt": "Estúdio de Envio", "it": "Studio Caricamento", "zh": "创作者上传工作室"},
    "3D Multi-View Inspector": {"fr": "Visualiseur 3D Multi-Vue", "es": "Visor 3D Multivista", "de": "3D-Mehrfachansicht", "pt": "Visualizador 3D Multivista", "it": "Visualizzatore 3D Multivista", "zh": "3D 多视图查看器"},

    # --- Community Archive ---
    "Repository:": {"fr": "Dépôt :", "es": "Repositorio:", "de": "Repository:", "pt": "Repositório:", "it": "Repository:", "zh": "仓库源:"},
    "🔄 Refresh": {"fr": "🔄 Actualiser", "es": "🔄 Actualizar", "de": "🔄 Aktualisieren", "pt": "🔄 Atualizar", "it": "🔄 Aggiorna", "zh": "🔄 刷新"},
    "🛠️ Dev Mode": {"fr": "🛠️ Mode Dév.", "es": "🛠️ Modo Dev", "de": "🛠️ Entwicklermodus", "pt": "🛠️ Modo Dev", "it": "🛠️ Modalità Dev", "zh": "🛠️ 开发者模式"},
    "🗂️ All Packs": {"fr": "🗂️ Tous les packs", "es": "🗂️ Todos los packs", "de": "🗂️ Alle Pakete", "pt": "🗂️ Todos os pacotes", "it": "🗂️ Tutti i pacchetti", "zh": "🗂️ 全部资源包"},
    "★ Favorites": {"fr": "★ Favoris", "es": "★ Favoritos", "de": "★ Favoriten", "pt": "★ Favoritos", "it": "★ Preferiti", "zh": "★ 收藏夹"},
    "Target Package Deep Inspector Matrix": {"fr": "Aperçu détaillé du pack", "es": "Vista detallada del paquete", "de": "Paket-Detailansicht", "pt": "Visualização Detalhada do Pacote", "it": "Dettagli Pacchetto", "zh": "目标资源包深度查看器"},
    "🔍 Inspection Image": {"fr": "🔍 Aperçu image", "es": "🔍 Vista previa", "de": "🔍 Vorschaubild", "pt": "🔍 Imagem de Prévia", "it": "🔍 Anteprima Immagine", "zh": "🔍 预览图像"},
    "3D & Multi-View": {"fr": "3D et Multi-Vue", "es": "3D y Multivista", "de": "3D & Mehrfachansicht", "pt": "3D e Multivista", "it": "3D e Multivista", "zh": "3D 与多视图"},
    "📄 Asset Profile Logs": {"fr": "📄 Journaux du profil", "es": "📄 Registros del perfil", "de": "📄 Profil-Protokolle", "pt": "📄 Logs do Perfil", "it": "📄 Log Profilo", "zh": "📄 资源配置日志"},
    "📖 Internal Readme Guide": {"fr": "📖 Guide Lisez-moi interne", "es": "📖 Guía Léame interna", "de": "📖 Interne Readme-Anleitung", "pt": "📖 Guia Leia-me Interno", "it": "📖 Guida Leggimi Interna", "zh": "📖 内置说明文档"},
    "Batch Repository Actions": {"fr": "Actions groupées du dépôt", "es": "Acciones por lotes del repositorio", "de": "Stapelaktionen", "pt": "Ações em Lote", "it": "Azioni di Gruppo", "zh": "仓库批量操作"},
    "📥 Download Selected": {"fr": "📥 Télécharger la sélection", "es": "📥 Descargar selección", "de": "📥 Auswahl herunterladen", "pt": "📥 Baixar Selecionado", "it": "📥 Scarica Selezionato", "zh": "📥 下载选中项"},
    "🌐 Download All Visible": {"fr": "🌐 Tout télécharger (visible)", "es": "🌐 Descargar todo visible", "de": "🌐 Alle sichtbaren laden", "pt": "🌐 Baixar Todos Visíveis", "it": "🌐 Scarica Tutti Visibili", "zh": "🌐 下载当前全部"},
    "📦 Unpack & Sort Files": {"fr": "📦 Extraire et trier", "es": "📦 Descomprimir y ordenar", "de": "📦 Entpacken & Sortieren", "pt": "📦 Extrair e Organizar", "it": "📦 Estrai e Ordina", "zh": "📦 解压并分类文件"},
    "🎨 Convert Folder PBR...": {"fr": "🎨 Convertir dossier PBR...", "es": "🎨 Convertir carpeta PBR...", "de": "🎨 Ordner zu PBR...", "pt": "🎨 Converter Pasta PBR...", "it": "🎨 Converti Cartella PBR...", "zh": "🎨 转换文件夹 PBR..."},
    "✨ Auto-PBR on Unpack": {"fr": "✨ Auto-PBR à l'extraction", "es": "✨ Auto-PBR al extraer", "de": "✨ Auto-PBR beim Entpacken", "pt": "✨ Auto-PBR ao Extrair", "it": "✨ Auto-PBR all'Estrazione", "zh": "✨ 解压时自动转 PBR"},
    "🧹 Clear Temp Cache": {"fr": "🧹 Vider le cache temp.", "es": "🧹 Limpiar caché temporal", "de": "🧹 Temp-Cache leeren", "pt": "🧹 Limpar Cache Temp.", "it": "🧹 Svuota Cache Temp.", "zh": "🧹 清理临时缓存"},
    "Inspect": {"fr": "Examiner", "es": "Ver", "de": "Ansehen", "pt": "Visualizar", "it": "Visualizza", "zh": "查看"},
    "+ Cart": {"fr": "+ Panier", "es": "+ Carrito", "de": "+ Warenkorb", "pt": "+ Carrinho", "it": "+ Carrello", "zh": "+ 购物车"},
    "In Cart ✓": {"fr": "Dans le panier ✓", "es": "En carrito ✓", "de": "Im Warenkorb ✓", "pt": "No Carrinho ✓", "it": "Nel Carrello ✓", "zh": "已加入 ✓"},

    # --- Vault & Cart Downloader ---
    "Sync Legacy Vault Lists": {"fr": "Sync. listes du Coffre", "es": "Sinc. listas de Bóveda", "de": "Tresor-Listen synchr.", "pt": "Sinc. Listas do Cofre", "it": "Sinc. Liste Cassaforte", "zh": "同步旧版宝库列表"},
    "Set MH2 Data Folder...": {"fr": "Dossier données MH2...", "es": "Carpeta de datos MH2...", "de": "MH2-Datenordner wählen...", "pt": "Pasta de Dados MH2...", "it": "Cartella Dati MH2...", "zh": "设置 MH2 数据目录..."},
    "Filter:": {"fr": "Filtre :", "es": "Filtro:", "de": "Filter:", "pt": "Filtro:", "it": "Filtro:", "zh": "筛选:"},
    "Selected Asset": {"fr": "Ressource sélectionnée", "es": "Recurso seleccionado", "de": "Ausgewähltes Asset", "pt": "Recurso Selecionado", "it": "Risorsa Selezionata", "zh": "当前选中资源"},
    "2D Thumbnail": {"fr": "Miniature 2D", "es": "Miniatura 2D", "de": "2D-Vorschau", "pt": "Miniatura 2D", "it": "Miniatura 2D", "zh": "2D 缩略图"},
    "Single Download": {"fr": "Téléchargement unique", "es": "Descarga individual", "de": "Einzel-Download", "pt": "Download Único", "it": "Download Singolo", "zh": "单独下载"},
    "☆ Bookmark": {"fr": "☆ Favori", "es": "☆ Marcador", "de": "☆ Lesezeichen", "pt": "☆ Favorito", "it": "☆ Segnalibro", "zh": "☆ 收藏"},
    "★ Bookmark": {"fr": "★ Favori", "es": "★ Marcador", "de": "★ Lesezeichen", "pt": "★ Favorito", "it": "★ Segnalibro", "zh": "★ 收藏"},
    "★ Bookmarked": {"fr": "★ En favoris", "es": "★ Guardado", "de": "★ Gespeichert", "pt": "★ Salvo", "it": "★ Salvato", "zh": "★ 已收藏"},
    "Favorites / Bookmarks": {"fr": "Favoris / Signets", "es": "Favoritos / Marcadores", "de": "Favoriten / Lesezeichen", "pt": "Favoritos / Marcadores", "it": "Preferiti / Segnalibri", "zh": "收藏夹 / 书签"},
    "+ Add to Cart": {"fr": "+ Ajouter au panier", "es": "+ Añadir al carrito", "de": "+ In den Warenkorb", "pt": "+ Adicionar ao Carrinho", "it": "+ Aggiungi al Carrello", "zh": "+ 加入购物车"},
    "Remove": {"fr": "Retirer", "es": "Quitar", "de": "Entfernen", "pt": "Remover", "it": "Rimuovi", "zh": "移除"},
    "Clear": {"fr": "Vider", "es": "Limpiar", "de": "Leeren", "pt": "Limpar", "it": "Svuota", "zh": "清空"},
    "Batch Asset Cart": {"fr": "Panier de ressources", "es": "Carrito por lotes", "de": "Stapel-Warenkorb", "pt": "Carrinho em Lote", "it": "Carrello Multiplo", "zh": "批量资源购物车"},
    "+ Add Selected Asset to Cart": {"fr": "+ Ajouter la sélection au panier", "es": "+ Añadir selección al carrito", "de": "+ Auswahl in Warenkorb", "pt": "+ Adicionar Seleção", "it": "+ Aggiungi Selezione", "zh": "+ 将选中资源加入购物车"},
    "Asset Pack URL / Local ZIP Extractor": {"fr": "Extracteur URL / ZIP local", "es": "Extractor de URL / ZIP local", "de": "URL / Lokaler ZIP-Extraktor", "pt": "Extrator URL / ZIP Local", "it": "Estrattore URL / ZIP Locale", "zh": "资源包 URL / 本地 ZIP 解压器"},
    "Browse...": {"fr": "Parcourir...", "es": "Examinar...", "de": "Durchsuchen...", "pt": "Procurar...", "it": "Sfoglia...", "zh": "浏览..."},
    "Download & Extract ZIP": {"fr": "Télécharger et extraire ZIP", "es": "Descargar y extraer ZIP", "de": "ZIP laden & entpacken", "pt": "Baixar e Extrair ZIP", "it": "Scarica ed Estrai ZIP", "zh": "下载并解压 ZIP"},

    # --- 3D & UV Inspector ---
    "Scan Repo .OBJs": {"fr": "Scanner .OBJ du dépôt", "es": "Escanear .OBJ del repo", "de": "Repo-.OBJs scannen", "pt": "Escanear .OBJs do Repo", "it": "Scansiona .OBJ Repo", "zh": "扫描仓库 .OBJ"},
    "Pack:": {"fr": "Pack :", "es": "Paquete:", "de": "Paket:", "pt": "Pacote:", "it": "Pacchetto:", "zh": "资源包:"},
    "Item:": {"fr": "Élément :", "es": "Elemento:", "de": "Element:", "pt": "Item:", "it": "Elemento:", "zh": "项目:"},
    "Front": {"fr": "Face", "es": "Frente", "de": "Vorne", "pt": "Frente", "it": "Fronte", "zh": "正面"},
    "Side": {"fr": "Profil", "es": "Lado", "de": "Seite", "pt": "Lado", "it": "Lato", "zh": "侧面"},
    "Back": {"fr": "Dos", "es": "Atrás", "de": "Hinten", "pt": "Costas", "it": "Retro", "zh": "背面"},
    "Textured": {"fr": "Texturé", "es": "Texturizado", "de": "Texturiert", "pt": "Texturizado", "it": "Texturizzato", "zh": "贴图"},
    "Wireframe": {"fr": "Filaire", "es": "Alambre", "de": "Drahtgitter", "pt": "Malha", "it": "Wireframe", "zh": "线框"},
    "4-View": {"fr": "4 Vues", "es": "4 Vistas", "de": "4-Ansicht", "pt": "4 Vistas", "it": "4 Viste", "zh": "四视图"},
    "Smooth": {"fr": "Lissé", "es": "Suavizado", "de": "Glatt", "pt": "Suave", "it": "Smussato", "zh": "平滑着色"},
    "Body:": {"fr": "Corps :", "es": "Cuerpo:", "de": "Körper:", "pt": "Corpo:", "it": "Corpo:", "zh": "人体:"},
    "Pop-Up Preview": {"fr": "Aperçu fenêtre", "es": "Vista previa emergente", "de": "Pop-up-Vorschau", "pt": "Prévia Pop-up", "it": "Anteprima Pop-up", "zh": "弹窗预览"},
    "View UV Map": {"fr": "Voir carte UV", "es": "Ver mapa UV", "de": "UV-Map anzeigen", "pt": "Ver Mapa UV", "it": "Mostra Mappa UV", "zh": "查看 UV 贴图"},
    "Fast Mode": {"fr": "Mode rapide", "es": "Modo rápido", "de": "Schnellmodus", "pt": "Modo Rápido", "it": "Modalità Rapida", "zh": "流畅模式"},
    "Open Local Folder (.obj)": {"fr": "Ouvrir dossier local (.obj)", "es": "Abrir carpeta local (.obj)", "de": "Lokalen Ordner öffnen (.obj)", "pt": "Abrir Pasta Local (.obj)", "it": "Apri Cartella Locale (.obj)", "zh": "打开本地文件夹 (.obj)"},
    "Open Staged ZIP (.obj)": {"fr": "Ouvrir ZIP téléchargé (.obj)", "es": "Abrir ZIP descargado (.obj)", "de": "Zwischengespeicherte ZIP (.obj)", "pt": "Abrir ZIP Baixado (.obj)", "it": "Apri ZIP Scaricato (.obj)", "zh": "打开已下载 ZIP (.obj)"},
    # --- Material Maker ---
    "Import .mhmat...": {"fr": "Importer .mhmat...", "es": "Importar .mhmat...", "de": ".mhmat importieren...", "pt": "Importar .mhmat...", "it": "Importa .mhmat...", "zh": "导入 .mhmat..."},
    "Sync MH2 Materials": {"fr": "Sync. matériaux MH2", "es": "Sinc. materiales MH2", "de": "MH2-Materialien synchr.", "pt": "Sinc. Materiais MH2", "it": "Sinc. Materiali MH2", "zh": "同步 MH2 材质"},
    "Upgrade to PBR": {"fr": "Convertir en PBR", "es": "Actualizar a PBR", "de": "Auf PBR aktualisieren", "pt": "Atualizar para PBR", "it": "Aggiorna a PBR", "zh": "升级为 PBR"},
    "Generate Normal Map": {"fr": "Générer carte normale", "es": "Generar mapa normal", "de": "Normal-Map erstellen", "pt": "Gerar Mapa Normal", "it": "Genera Normal Map", "zh": "生成法线贴图"},
    "Generate PBR Maps": {"fr": "Générer cartes PBR", "es": "Generar mapas PBR", "de": "PBR-Maps erstellen", "pt": "Gerar Mapas PBR", "it": "Genera Mappe PBR", "zh": "生成 PBR 贴图组"},
    "Save .mhmat...": {"fr": "Enregistrer .mhmat...", "es": "Guardar .mhmat...", "de": ".mhmat speichern...", "pt": "Salvar .mhmat...", "it": "Salva .mhmat...", "zh": "保存 .mhmat..."},
    "Export Blender Nodes (.py)": {"fr": "Exporter nœuds Blender (.py)", "es": "Exportar nodos Blender (.py)", "de": "Blender-Nodes exportieren (.py)", "pt": "Exportar Nós Blender (.py)", "it": "Esporta Nodi Blender (.py)", "zh": "导出 Blender 节点 (.py)"},
    "Export Unreal Engine 5": {"fr": "Exporter Unreal Engine 5", "es": "Exportar Unreal Engine 5", "de": "Unreal Engine 5 exportieren", "pt": "Exportar Unreal Engine 5", "it": "Esporta Unreal Engine 5", "zh": "导出虚幻引擎 5"},
    "Export .MTL": {"fr": "Exporter .MTL", "es": "Exportar .MTL", "de": ".MTL exportieren", "pt": "Exportar .MTL", "it": "Esporta .MTL", "zh": "导出 .MTL"},
    "Synced .mhmat Library": {"fr": "Bibliothèque .mhmat", "es": "Biblioteca .mhmat", "de": ".mhmat-Bibliothek", "pt": "Biblioteca .mhmat", "it": "Libreria .mhmat", "zh": "已同步 .mhmat 材质库"},
    "Material Identity & Shader": {"fr": "Identité et Shader", "es": "Identidad y Shader", "de": "Material-Identität & Shader", "pt": "Identidade e Shader", "it": "Identità e Shader", "zh": "材质信息与着色器"},
    "Material Name:": {"fr": "Nom du matériau :", "es": "Nombre del material:", "de": "Materialname:", "pt": "Nome do Material:", "it": "Nome Materiale:", "zh": "材质名称:"},
    "Description:": {"fr": "Description :", "es": "Descripción:", "de": "Beschreibung:", "pt": "Descrição:", "it": "Descrizione:", "zh": "描述:"},
    "Live 3D Material Preview": {"fr": "Aperçu 3D du matériau", "es": "Vista previa 3D del material", "de": "3D-Materialvorschau", "pt": "Prévia 3D do Material", "it": "Anteprima 3D Materiale", "zh": "实时 3D 材质预览"},
    "Load Preview .OBJ...": {"fr": "Charger aperçu .OBJ...", "es": "Cargar .OBJ de vista previa...", "de": "Vorschau-.OBJ laden...", "pt": "Carregar .OBJ de Prévia...", "it": "Carica .OBJ Anteprima...", "zh": "加载预览 .OBJ..."},

    # --- Asset Purger ---
    "🗑️ Asset Inventory & Recycle Bin Purger": {
        "fr": "🗑️ Inventaire et Corbeille",
        "es": "🗑️ Inventario y Papelera",
        "de": "🗑️ Inventar & Papierkorb",
        "pt": "🗑️ Inventário e Lixeira",
        "it": "🗑️ Inventario e Cestino",
        "zh": "🗑️ 资源清单与回收站清理",
    },
    "☑️ Select All Visible": {"fr": "☑️ Tout sélectionner", "es": "☑️ Seleccionar todo", "de": "☑️ Alle auswählen", "pt": "☑️ Selecionar Todos", "it": "☑️ Seleziona Tutti", "zh": "☑️ 全选当前可见"},
    "⬜ Clear Selection": {"fr": "⬜ Désélectionner", "es": "⬜ Limpiar selección", "de": "⬜ Auswahl aufheben", "pt": "⬜ Limpar Seleção", "it": "⬜ Annulla Selezione", "zh": "⬜ 取消全选"},
    "Asset Visual Inspector": {"fr": "Aperçu visuel", "es": "Visor visual", "de": "Visuelle Vorschau", "pt": "Visualizador", "it": "Anteprima Visiva", "zh": "资源视觉查看器"},
    "Force drop items from active 3D view before wipe": {
        "fr": "Décharger les objets de la vue 3D avant suppression",
        "es": "Quitar elementos de la vista 3D antes de borrar",
        "de": "Objekte vor dem Löschen aus 3D-Ansicht entfernen",
        "pt": "Remover itens da vista 3D antes de apagar",
        "it": "Rimuovi elementi dalla vista 3D prima di eliminare",
        "zh": "清理前强制从 3D 视图卸载资源",
    },
    "🔄 Sync Inventory": {"fr": "🔄 Sync. inventaire", "es": "🔄 Sinc. inventario", "de": "🔄 Inventar synchr.", "pt": "🔄 Sinc. Inventário", "it": "🔄 Sinc. Inventario", "zh": "🔄 同步资源清单"},
    # --- Creator Upload Studio ---
    "3D & Multi-View Mesh Pre-Flight Check": {"fr": "Vérification 3D Multi-Vue", "es": "Comprobación 3D Multivista", "de": "3D-Mehrfachansicht-Prüfung", "pt": "Verificação 3D Multivista", "it": "Controllo 3D Multivista", "zh": "3D 多视图网格预检"},
    "MakeHuman 2 Asset Sharing Studio": {"fr": "Studio de partage de ressources MH2", "es": "Estudio para compartir recursos MH2", "de": "MakeHuman 2 Asset-Upload-Studio", "pt": "Estúdio de Compartilhamento MH2", "it": "Studio Condivisione Risorse MH2", "zh": "MakeHuman 2 资源分享工作室"},
    "1. Connect to Community Repository": {"fr": "1. Connexion au dépôt communautaire", "es": "1. Conectar al repositorio comunitario", "de": "1. Mit Community-Repo verbinden", "pt": "1. Conectar ao Repositório", "it": "1. Connetti al Repository", "zh": "1. 连接到社区仓库"},
    "🔑 Generate Token Upload Key": {"fr": "🔑 Générer un jeton d'accès", "es": "🔑 Generar clave de subida", "de": "🔑 Upload-Token erstellen", "pt": "🔑 Gerar Chave de Envio", "it": "🔑 Genera Chiave Token", "zh": "🔑 生成上传令牌密钥"},
    "Remember Artist Identity Safely": {"fr": "Mémoriser l'identité créateur", "es": "Recordar identidad del creador", "de": "Ersteller-Identität speichern", "pt": "Lembrar Identidade do Artista", "it": "Ricorda Identità Artista", "zh": "安全记住创作者身份"},
    "Connect Authentication Gateway": {"fr": "Connecter la passerelle", "es": "Conectar pasarela de acceso", "de": "Authentifizierung verbinden", "pt": "Conectar Autenticação", "it": "Connetti Autenticazione", "zh": "连接身份验证网关"},
    "2. Asset Selection Staging": {"fr": "2. Sélection du dossier de ressource", "es": "2. Selección de carpeta del recurso", "de": "2. Asset-Ordner auswählen", "pt": "2. Seleção de Pasta do Recurso", "it": "2. Selezione Cartella Risorsa", "zh": "2. 资源目录暂存选择"},
    "Change Folder": {"fr": "Changer dossier", "es": "Cambiar carpeta", "de": "Ordner ändern", "pt": "Alterar Pasta", "it": "Cambia Cartella", "zh": "更改目录"},
    "🔄 Sync Folder": {"fr": "🔄 Sync. dossier", "es": "🔄 Sinc. carpeta", "de": "🔄 Ordner synchr.", "pt": "🔄 Sinc. Pasta", "it": "🔄 Sinc. Cartella", "zh": "🔄 同步目录"},
    "Asset Thumbnail Preview": {"fr": "Aperçu de la miniature", "es": "Vista previa de miniatura", "de": "Vorschaubild", "pt": "Prévia da Miniatura", "it": "Anteprima Miniatura", "zh": "资源缩略图预览"},
    "3. Asset Metadata & Automated Validation": {"fr": "3. Métadonnées et validation auto", "es": "3. Metadatos y validación automática", "de": "3. Metadaten & Auto-Prüfung", "pt": "3. Metadados e Validação Auto", "it": "3. Metadati e Validazione Auto", "zh": "3. 资源元数据与自动校验"},
    "Submit to Moderation Queue": {"fr": "Soumettre à la modération", "es": "Enviar a cola de moderación", "de": "Zur Prüfung einreichen", "pt": "Enviar para Moderação", "it": "Invia a Moderazione", "zh": "提交至审核队列"},
}
class MH2LanguageManager:
    def __init__(self, target_window=None):
        self.target_window = target_window
        self.cfg_path = os.path.join(get_app_folder(), "mh2_studio_config.json")
        self.lang_code = self._load_saved_lang()

    def _load_saved_lang(self):
        if os.path.isfile(self.cfg_path):
            try:
                with open(self.cfg_path, "r", encoding="utf-8") as f:
                    return json.load(f).get("language", "en")
            except Exception:
                pass
        return "en"

    def set_language_by_label(self, label):
        code = LANGUAGES.get(label, "en")
        self.lang_code = code
        cfg = {}
        if os.path.isfile(self.cfg_path):
            try:
                with open(self.cfg_path, "r", encoding="utf-8") as f:
                    cfg = json.load(f)
            except Exception:
                cfg = {}
        cfg["language"] = code
        try:
            with open(self.cfg_path, "w", encoding="utf-8") as f:
                json.dump(cfg, f, indent=4)
        except Exception:
            pass
        self.apply()

    def tr(self, text):
        if not text:
            return text
        if self.lang_code == "en":
            return text
        stripped = text.strip()
        entry = TRANSLATIONS.get(stripped)
        if entry and self.lang_code in entry:
            return text.replace(stripped, entry[self.lang_code])
        return text

    def apply(self, root=None):
        target = root or self.target_window or QApplication.activeWindow()
        if not target:
            return

        # 1. Translate QLabel, QPushButton, QCheckBox, QRadioButton
        for w in target.findChildren(QWidget):
            if isinstance(w, (QLabel, QPushButton, QCheckBox, QRadioButton)):
                if not hasattr(w, "_orig_en_text"):
                    w._orig_en_text = w.text()
                w.setText(self.tr(w._orig_en_text))

        # 2. Translate QGroupBox titles
        for gb in target.findChildren(QGroupBox):
            if not hasattr(gb, "_orig_en_title"):
                gb._orig_en_title = gb.title()
            gb.setTitle(self.tr(gb._orig_en_title))

        # 3. Translate QTabWidget & QTabBar tab labels
        for tb in target.findChildren(QTabBar):
            if not hasattr(tb, "_orig_en_tabs"):
                tb._orig_en_tabs = [tb.tabText(i) for i in range(tb.count())]
            for i in range(min(tb.count(), len(tb._orig_en_tabs))):
                tb.setTabText(i, self.tr(tb._orig_en_tabs[i]))


class LanguageSelectorBar(QWidget):
    """Compact top-bar dropdown to switch interface languages live."""

    def __init__(self, lang_mgr):
        super().__init__()
        self.lang_mgr = lang_mgr
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)

        lay.addWidget(QLabel("🌐"))
        self.combo = QComboBox()
        self.combo.addItems(list(LANGUAGES.keys()))
        rev = {v: k for k, v in LANGUAGES.items()}
        self.combo.setCurrentText(rev.get(self.lang_mgr.lang_code, "English"))
        self.combo.setToolTip("Switch Interface Language (English / Français / Español / Deutsch / Português / Italiano / 简体中文)")
        self.combo.currentTextChanged.connect(self.lang_mgr.set_language_by_label)
        lay.addWidget(self.combo)
