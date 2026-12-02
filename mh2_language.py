"""
MakeHuman 2 Language conversion V1 by Elvaerwyn_MH2 2026
Adds language packs to the tool-french/english/spanish thusfar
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
}

TRANSLATIONS = {
    # --- Main Top Bar & Tabs ---
    "MakeHuman 2 Standalone Studio": {
        "fr": "Studio Autonome MakeHuman 2",
        "es": "Estudio Independiente MakeHuman 2",
        "de": "MakeHuman 2 Eigenständiges Studio",
        "pt": "Estúdio Autônomo MakeHuman 2",
        "it": "Studio Autonomo MakeHuman 2",
    },
    "Target Mesh:": {"fr": "Maillage cible :", "es": "Malla objetivo:", "de": "Ziel-Mesh:", "pt": "Malha alvo:", "it": "Mesh target:"},
    "Storage:": {"fr": "Stockage :", "es": "Almacenamiento:", "de": "Speicher:", "pt": "Armazenamento:", "it": "Archiviazione:"},
    "Sync Legacy Thumbnails": {"fr": "Sync. miniatures", "es": "Sinc. miniaturas", "de": "Vorschaubilder synchr.", "pt": "Sinc. miniaturas", "it": "Sinc. miniature"},
    "Open MH2 Data Folder": {"fr": "Ouvrir dossier MH2", "es": "Abrir carpeta MH2", "de": "MH2-Datenordner öffnen", "pt": "Abrir pasta MH2", "it": "Apri cartella MH2"},
    "Convert Folder to PBR...": {"fr": "Convertir dossier en PBR...", "es": "Convertir carpeta a PBR...", "de": "Ordner zu PBR konvertieren...", "pt": "Converter pasta para PBR...", "it": "Converti cartella in PBR..."},
    "Theme:": {"fr": "Thème :", "es": "Tema:", "de": "Design:", "pt": "Tema:", "it": "Tema:"},
    "Reload INI": {"fr": "Recharger INI", "es": "Recargar INI", "de": "INI neu laden", "pt": "Recarregar INI", "it": "Ricarica INI"},
    "Credits, License & Links ▾": {"fr": "Crédits, Licence & Liens ▾", "es": "Créditos, Licencia y Enlaces ▾", "de": "Credits, Lizenz & Links ▾", "pt": "Créditos, Licença e Links ▾", "it": "Crediti, Licenza e Link ▾"},
    "Official MH2 Hubs:": {"fr": "Centres officiels MH2 :", "es": "Centros oficiales MH2:", "de": "Offizielle MH2-Hubs:", "pt": "Centros oficiais MH2:", "it": "Hub ufficiali MH2:"},
    "GitHub Repositories": {"fr": "Dépôts GitHub", "es": "Repositorios GitHub", "de": "GitHub-Repositories", "pt": "Repositórios GitHub", "it": "Repository GitHub"},
    "Patreon Free Legacy Full Zips": {"fr": "Archives ZIP gratuites Patreon", "es": "ZIPs gratuitos en Patreon", "de": "Kostenlose Patreon-ZIPs", "pt": "ZIPs gratuitos no Patreon", "it": "ZIP gratuiti su Patreon"},

    # --- Master Suite Tabs ---
    "Community Archive": {"fr": "Archives Communautaires", "es": "Archivo Comunitario", "de": "Community-Archiv", "pt": "Arquivo Comunitário", "it": "Archivio Comunitario"},
    "Vault & Cart Downloader": {"fr": "Téléchargeur Coffre & Panier", "es": "Descargador Bóveda y Carrito", "de": "Tresor & Warenkorb", "pt": "Cofre e Carrinho", "it": "Cassaforte e Carrello"},
    "Material Maker": {"fr": "Créateur de Matériaux", "es": "Creador de Materiales", "de": "Material-Editor", "pt": "Criador de Materiais", "it": "Creatore Materiali"},
    "Asset Purger": {"fr": "Nettoyeur d'Actifs", "es": "Purgador de Recursos", "de": "Asset-Bereinigung", "pt": "Limpador de Recursos", "it": "Pulizia Risorse"},
    "Creator Upload Studio": {"fr": "Studio de Publication", "es": "Estudio de Subida", "de": "Creator-Upload-Studio", "pt": "Estúdio de Envio", "it": "Studio Caricamento"},
    "3D Multi-View Inspector": {"fr": "Inspecteur 3D Multi-Vues", "es": "Inspector 3D Multivista", "de": "3D-Mehrfachansicht", "pt": "Inspetor 3D Multivista", "it": "Ispettore 3D Multivista"},

    # --- Community Archive ---
    "Repository:": {"fr": "Dépôt :", "es": "Repositorio:", "de": "Repository:", "pt": "Repositório:", "it": "Repository:"},
    "🔄 Refresh": {"fr": "🔄 Actualiser", "es": "🔄 Actualizar", "de": "🔄 Aktualisieren", "pt": "🔄 Atualizar", "it": "🔄 Aggiorna"},
    "🛠️ Dev Mode": {"fr": "🛠️ Mode Dév.", "es": "🛠️ Modo Dev", "de": "🛠️ Entwicklermodus", "pt": "🛠️ Modo Dev", "it": "🛠️ Modalità Dev"},
    "🗂️ All Packs": {"fr": "🗂️ Tous les packs", "es": "🗂️ Todos los packs", "de": "🗂️ Alle Pakete", "pt": "🗂️ Todos os pacotes", "it": "🗂️ Tutti i pacchetti"},
    "★ Favorites": {"fr": "★ Favoris", "es": "★ Favoritos", "de": "★ Favoriten", "pt": "★ Favoritos", "it": "★ Preferiti"},
    "Target Package Deep Inspector Matrix": {"fr": "Inspecteur détaillé du paquet", "es": "Inspector detallado del paquete", "de": "Paket-Detailinspektor", "pt": "Inspetor Detalhado do Pacote", "it": "Ispettore Dettagliato Pacchetto"},
    "🔍 Inspection Image": {"fr": "🔍 Aperçu image", "es": "🔍 Imagen de inspección", "de": "🔍 Vorschaubild", "pt": "🔍 Imagem de Inspeção", "it": "🔍 Immagine Ispezione"},
    "3D & Multi-View": {"fr": "3D & Multi-Vues", "es": "3D y Multivista", "de": "3D & Mehrfachansicht", "pt": "3D e Multivista", "it": "3D e Multivista"},
    "📄 Asset Profile Logs": {"fr": "📄 Journaux du profil", "es": "📄 Registros del perfil", "de": "📄 Profil-Protokolle", "pt": "📄 Logs do Perfil", "it": "📄 Log Profilo"},
    "📖 Internal Readme Guide": {"fr": "📖 Guide Readme interne", "es": "📖 Guía Readme interna", "de": "📖 Interne Readme-Anleitung", "pt": "📖 Guia Readme Interno", "it": "📖 Guida Readme Interna"},
    "Batch Repository Actions": {"fr": "Actions groupées du dépôt", "es": "Acciones por lotes del repositorio", "de": "Stapelaktionen", "pt": "Ações em Lote", "it": "Azioni di Gruppo"},
    "📥 Download Selected": {"fr": "📥 Télécharger la sélection", "es": "📥 Descargar selección", "de": "📥 Auswahl herunterladen", "pt": "📥 Baixar Selecionado", "it": "📥 Scarica Selezionato"},
    "🌐 Download All Visible": {"fr": "🌐 Tout télécharger (visible)", "es": "🌐 Descargar todo visible", "de": "🌐 Alle sichtbaren laden", "pt": "🌐 Baixar Todos Visíveis", "it": "🌐 Scarica Tutti Visibili"},
    "📦 Unpack & Sort Files": {"fr": "📦 Extraire et trier", "es": "📦 Descomprimir y ordenar", "de": "📦 Entpacken & Sortieren", "pt": "📦 Extrair e Organizar", "it": "📦 Estrai e Ordina"},
    "🎨 Convert Folder PBR...": {"fr": "🎨 Convertir dossier PBR...", "es": "🎨 Convertir carpeta PBR...", "de": "🎨 Ordner zu PBR...", "pt": "🎨 Converter Pasta PBR...", "it": "🎨 Converti Cartella PBR..."},
    "✨ Auto-PBR on Unpack": {"fr": "✨ Auto-PBR à l'extraction", "es": "✨ Auto-PBR al extraer", "de": "✨ Auto-PBR beim Entpacken", "pt": "✨ Auto-PBR ao Extrair", "it": "✨ Auto-PBR all'Estrazione"},
    "🧹 Clear Temp Cache": {"fr": "🧹 Vider le cache temp.", "es": "🧹 Limpiar caché temporal", "de": "🧹 Temp-Cache leeren", "pt": "🧹 Limpar Cache Temp.", "it": "🧹 Svuota Cache Temp."},
    "Inspect": {"fr": "Inspecter", "es": "Inspeccionar", "de": "Prüfen", "pt": "Inspecionar", "it": "Ispeziona"},
    "+ Cart": {"fr": "+ Panier", "es": "+ Carrito", "de": "+ Warenkorb", "pt": "+ Carrinho", "it": "+ Carrello"},
    "In Cart ✓": {"fr": "Dans le panier ✓", "es": "En carrito ✓", "de": "Im Warenkorb ✓", "pt": "No Carrinho ✓", "it": "Nel Carrello ✓"},

    # --- Vault & Cart Downloader ---
    "Sync Legacy Vault Lists": {"fr": "Sync. listes du Coffre", "es": "Sinc. listas de Bóveda", "de": "Tresor-Listen synchr.", "pt": "Sinc. Listas do Cofre", "it": "Sinc. Liste Cassaforte"},
    "Set MH2 Data Folder...": {"fr": "Dossier données MH2...", "es": "Carpeta de datos MH2...", "de": "MH2-Datenordner wählen...", "pt": "Pasta de Dados MH2...", "it": "Cartella Dati MH2..."},
    "Filter:": {"fr": "Filtre :", "es": "Filtro:", "de": "Filter:", "pt": "Filtro:", "it": "Filtro:"},
    "Selected Asset": {"fr": "Actif sélectionné", "es": "Recurso seleccionado", "de": "Ausgewähltes Asset", "pt": "Recurso Selecionado", "it": "Risorsa Selezionata"},
    "2D Thumbnail": {"fr": "Miniature 2D", "es": "Miniatura 2D", "de": "2D-Vorschau", "pt": "Miniatura 2D", "it": "Miniatura 2D"},
    "Single Download": {"fr": "Téléchargement unique", "es": "Descarga individual", "de": "Einzel-Download", "pt": "Download Único", "it": "Download Singolo"},
    "☆ Bookmark": {"fr": "☆ Favori", "es": "☆ Marcador", "de": "☆ Lesezeichen", "pt": "☆ Favorito", "it": "☆ Segnalibro"},
    "★ Bookmarked": {"fr": "★ En favoris", "es": "★ Guardado", "de": "★ Gespeichert", "pt": "★ Salvo", "it": "★ Salvato"},
    "Favorites / Bookmarks": {"fr": "Favoris / Signets", "es": "Favoritos / Marcadores", "de": "Favoriten / Lesezeichen", "pt": "Favoritos / Marcadores", "it": "Preferiti / Segnalibri"},
    "+ Add to Cart": {"fr": "+ Ajouter au panier", "es": "+ Añadir al carrito", "de": "+ In den Warenkorb", "pt": "+ Adicionar ao Carrinho", "it": "+ Aggiungi al Carrello"},
    "Remove": {"fr": "Retirer", "es": "Quitar", "de": "Entfernen", "pt": "Remover", "it": "Rimuovi"},
    "Clear": {"fr": "Vider", "es": "Limpiar", "de": "Leeren", "pt": "Limpar", "it": "Svuota"},
    "Batch Asset Cart": {"fr": "Panier d'actifs groupé", "es": "Carrito por lotes", "de": "Stapel-Warenkorb", "pt": "Carrinho em Lote", "it": "Carrello Multiplo"},
    "+ Add Selected Asset to Cart": {"fr": "+ Ajouter la sélection au panier", "es": "+ Añadir selección al carrito", "de": "+ Auswahl in Warenkorb", "pt": "+ Adicionar Seleção", "it": "+ Aggiungi Selezione"},
    "Asset Pack URL / Local ZIP Extractor": {"fr": "Extracteur URL / ZIP local", "es": "Extractor de URL / ZIP local", "de": "URL / Lokaler ZIP-Extraktor", "pt": "Extrator URL / ZIP Local", "it": "Estrattore URL / ZIP Locale"},
    "Browse...": {"fr": "Parcourir...", "es": "Examinar...", "de": "Durchsuchen...", "pt": "Procurar...", "it": "Sfoglia..."},
    "Download & Extract ZIP": {"fr": "Télécharger et extraire ZIP", "es": "Descargar y extraer ZIP", "de": "ZIP laden & entpacken", "pt": "Baixar e Extrair ZIP", "it": "Scarica ed Estrai ZIP"},

    # --- 3D & UV Inspector ---
    "Scan Repo .OBJs": {"fr": "Scanner .OBJ du dépôt", "es": "Escanear .OBJ del repo", "de": "Repo-.OBJs scannen", "pt": "Escanear .OBJs do Repo", "it": "Scansiona .OBJ Repo"},
    "Pack:": {"fr": "Paquet :", "es": "Paquete:", "de": "Paket:", "pt": "Pacote:", "it": "Pacchetto:"},
    "Item:": {"fr": "Élément :", "es": "Elemento:", "de": "Element:", "pt": "Item:", "it": "Elemento:"},
    "Front": {"fr": "Face", "es": "Frente", "de": "Vorne", "pt": "Frente", "it": "Fronte"},
    "Side": {"fr": "Profil", "es": "Lado", "de": "Seite", "pt": "Lado", "it": "Lato"},
    "Back": {"fr": "Dos", "es": "Atrás", "de": "Hinten", "pt": "Costas", "it": "Retro"},
    "Textured": {"fr": "Texturé", "es": "Texturizado", "de": "Texturiert", "pt": "Texturizado", "it": "Texturizzato"},
    "Wireframe": {"fr": "Filaire", "es": "Alambre", "de": "Drahtgitter", "pt": "Aramado", "it": "Wireframe"},
    "4-View": {"fr": "4 Vues", "es": "4 Vistas", "de": "4-Ansicht", "pt": "4 Vistas", "it": "4 Viste"},
    "Smooth": {"fr": "Lissé", "es": "Suavizado", "de": "Glatt", "pt": "Suave", "it": "Smussato"},
    "Body:": {"fr": "Corps :", "es": "Cuerpo:", "de": "Körper:", "pt": "Corpo:", "it": "Corpo:"},
    "Pop-Up Preview": {"fr": "Aperçu fenêtre", "es": "Vista previa emergente", "de": "Pop-up-Vorschau", "pt": "Prévia Pop-up", "it": "Anteprima Pop-up"},
    "View UV Map": {"fr": "Voir carte UV", "es": "Ver mapa UV", "de": "UV-Map anzeigen", "pt": "Ver Mapa UV", "it": "Mostra Mappa UV"},
    "Fast Mode": {"fr": "Mode rapide", "es": "Modo rápido", "de": "Schnellmodus", "pt": "Modo Rápido", "it": "Modalità Rapida"},

    # --- Material Maker ---
    "Import .mhmat...": {"fr": "Importer .mhmat...", "es": "Importar .mhmat...", "de": ".mhmat importieren...", "pt": "Importar .mhmat...", "it": "Importa .mhmat..."},
    "Sync MH2 Materials": {"fr": "Sync. matériaux MH2", "es": "Sinc. materiales MH2", "de": "MH2-Materialien synchr.", "pt": "Sinc. Materiais MH2", "it": "Sinc. Materiali MH2"},
    "Upgrade to PBR": {"fr": "Convertir en PBR", "es": "Actualizar a PBR", "de": "Auf PBR aktualisieren", "pt": "Atualizar para PBR", "it": "Aggiorna a PBR"},
    "Generate Normal Map": {"fr": "Générer carte normale", "es": "Generar mapa normal", "de": "Normal-Map erstellen", "pt": "Gerar Mapa Normal", "it": "Genera Normal Map"},
    "Save .mhmat...": {"fr": "Enregistrer .mhmat...", "es": "Guardar .mhmat...", "de": ".mhmat speichern...", "pt": "Salvar .mhmat...", "it": "Salva .mhmat..."},
    "Export Blender Nodes (.py)": {"fr": "Exporter nœuds Blender (.py)", "es": "Exportar nodos Blender (.py)", "de": "Blender-Nodes exportieren (.py)", "pt": "Exportar Nós Blender (.py)", "it": "Esporta Nodi Blender (.py)"},
    "Export Unreal Engine 5": {"fr": "Exporter Unreal Engine 5", "es": "Exportar Unreal Engine 5", "de": "Unreal Engine 5 exportieren", "pt": "Exportar Unreal Engine 5", "it": "Esporta Unreal Engine 5"},
    "Export .MTL": {"fr": "Exporter .MTL", "es": "Exportar .MTL", "de": ".MTL exportieren", "pt": "Exportar .MTL", "it": "Esporta .MTL"},
    "Synced .mhmat Library": {"fr": "Bibliothèque .mhmat", "es": "Biblioteca .mhmat", "de": ".mhmat-Bibliothek", "pt": "Biblioteca .mhmat", "it": "Libreria .mhmat"},
    "Live 3D Material Preview": {"fr": "Aperçu 3D du matériau", "es": "Vista previa 3D del material", "de": "3D-Materialvorschau", "pt": "Prévia 3D do Material", "it": "Anteprima 3D Materiale"},
    "Load Preview .OBJ...": {"fr": "Charger aperçu .OBJ...", "es": "Cargar .OBJ de prueba...", "de": "Vorschau-.OBJ laden...", "pt": "Carregar .OBJ de Prévia...", "it": "Carica .OBJ Anteprima..."},

    # --- Asset Purger ---
    "Asset Purger & Recycle Bin Unloader": {"fr": "Nettoyeur d'actifs & Corbeille", "es": "Purgador de recursos y papelera", "de": "Asset-Bereinigung & Papierkorb", "pt": "Limpador de Recursos e Lixeira", "it": "Pulizia Risorse e Cestino"},
    "Force drop items from active 3D view before wipe": {
        "fr": "Retirer les objets de la vue 3D avant suppression",
        "es": "Quitar elementos de la vista 3D antes de borrar",
        "de": "Objekte vor dem Löschen aus 3D-Ansicht entfernen",
        "pt": "Remover itens da vista 3D antes de apagar",
        "it": "Rimuovi elementi dalla vista 3D prima di eliminare",
    },
    "🔄 Sync Inventory": {"fr": "🔄 Sync. inventaire", "es": "🔄 Sinc. inventario", "de": "🔄 Inventar synchr.", "pt": "🔄 Sinc. Inventário", "it": "🔄 Sinc. Inventario"},
    "🗑️ Move to Trash": {"fr": "🗑️ Mettre à la corbeille", "es": "🗑️ Mover a la papelera", "de": "🗑️ In den Papierkorb", "pt": "🗑️ Mover para Lixeira", "it": "🗑️ Sposta nel Cestino"},

    # --- Creator Upload Studio ---
    "MakeHuman 2 Asset Sharing Studio": {"fr": "Studio de partage d'actifs MH2", "es": "Estudio para compartir recursos MH2", "de": "MakeHuman 2 Asset-Upload-Studio", "pt": "Estúdio de Compartilhamento MH2", "it": "Studio Condivisione Risorse MH2"},
    "1. Connect to Community Repository": {"fr": "1. Connexion au dépôt communautaire", "es": "1. Conectar al repositorio comunitario", "de": "1. Mit Community-Repo verbinden", "pt": "1. Conectar ao Repositório", "it": "1. Connetti al Repository"},
    "🔑 Generate Token Upload Key": {"fr": "🔑 Générer un jeton d'accès", "es": "🔑 Generar clave de subida", "de": "🔑 Upload-Token erstellen", "pt": "🔑 Gerar Chave de Envio", "it": "🔑 Genera Chiave Token"},
    "Remember Artist Identity Safely": {"fr": "Mémoriser l'identité créateur", "es": "Recordar identidad del creador", "de": "Ersteller-Identität speichern", "pt": "Lembrar Identidade do Artista", "it": "Ricorda Identità Artista"},
    "Connect Authentication Gateway": {"fr": "Connecter la passerelle", "es": "Conectar pasarela de acceso", "de": "Authentifizierung verbinden", "pt": "Conectar Autenticação", "it": "Connetti Autenticazione"},
    "2. Asset Selection Staging": {"fr": "2. Sélection du dossier d'actif", "es": "2. Selección de carpeta del recurso", "de": "2. Asset-Ordner auswählen", "pt": "2. Seleção de Pasta do Recurso", "it": "2. Selezione Cartella Risorsa"},
    "Change Folder": {"fr": "Changer dossier", "es": "Cambiar carpeta", "de": "Ordner ändern", "pt": "Alterar Pasta", "it": "Cambia Cartella"},
    "🔄 Sync Folder": {"fr": "🔄 Sync. dossier", "es": "🔄 Sinc. carpeta", "de": "🔄 Ordner synchr.", "pt": "🔄 Sinc. Pasta", "it": "🔄 Sinc. Cartella"},
    "Asset Thumbnail Preview": {"fr": "Aperçu de la miniature", "es": "Vista previa de miniatura", "de": "Vorschaubild", "pt": "Prévia da Miniatura", "it": "Anteprima Miniatura"},
    "3. Asset Metadata & Automated Validation": {"fr": "3. Métadonnées et validation auto", "es": "3. Metadatos y validación automática", "de": "3. Metadaten & Auto-Prüfung", "pt": "3. Metadados e Validação Auto", "it": "3. Metadati e Validazione Auto"},
    "Submit to Moderation Queue": {"fr": "Soumettre à la modération", "es": "Enviar a cola de moderación", "de": "Zur Prüfung einreichen", "pt": "Enviar para Moderação", "it": "Invia a Moderazione"},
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
    """Compact top-bar dropdown to switch English / Français / Español live."""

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
        self.combo.setToolTip("Switch Interface Language (English / Français / Español)")
        self.combo.currentTextChanged.connect(self.lang_mgr.set_language_by_label)
        lay.addWidget(self.combo)
