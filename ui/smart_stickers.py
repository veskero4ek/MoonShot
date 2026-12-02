from ui.localization import display_text, set_source_text, tr
import json
import re
import uuid

from pathlib import Path

from PySide6.QtCore import Qt, QSize

from PySide6.QtGui import (
    QFont, QIcon, QPixmap, QImageReader,
    QShortcut, QKeySequence
)

from PySide6.QtWidgets import (
    QWidget, QFrame, QLabel, QPushButton,
    QToolButton, QLineEdit, QComboBox,
    QVBoxLayout, QHBoxLayout, QGridLayout,
    QScrollArea, QFileDialog, QMessageBox
)

from core.preferences import data_directory, settings
from ui.icons import icon_label, make_icon, set_button_icon
from ui.presentation import tool_header, fade_out
from ui.smart_text import SmartTextMixin


EMOJIS = {
    "Faces": [
        ("😂", "Laugh"),
        ("🤣", "Rolling laugh"),
        ("😎", "Cool"),
        ("🤔", "Thinking"),
        ("🤡", "Clown"),
        ("😡", "Angry"),
        ("😭", "Crying"),
        ("😱", "Scream"),
        ("😍", "Love"),
        ("🥺", "Pleading"),
        ("🙄", "Eye roll"),
        ("😴", "Sleep"),
        ("🤯", "Mind blown"),
        ("💀", "Skull"),
        ("👀", "Eyes"),
        ("👻", "Ghost"),
        ("🤖", "Robot"),
        ("🗿", "Moai")
    ],

    "Symbols": [
        ("🔥", "Fire"),
        ("❤️", "Heart"),
        ("💜", "Purple heart"),
        ("✅", "Check"),
        ("❌", "Cross"),
        ("⚠️", "Warning"),
        ("⭐", "Star"),
        ("💯", "Perfect"),
        ("✨", "Sparkles"),
        ("💥", "Explosion"),
        ("⚡", "Lightning"),
        ("❗", "Exclamation"),
        ("❓", "Question"),
        ("💎", "Diamond"),
        ("🏆", "Trophy"),
        ("🎉", "Party"),
        ("👍", "Like"),
        ("👎", "Dislike"),
        ("👏", "Applause"),
        ("🤝", "Handshake")
    ],

    "Objects": [
        ("🚀", "Rocket"),
        ("🎯", "Target"),
        ("🌙", "Moon"),
        ("☀️", "Sun"),
        ("🌍", "Earth"),
        ("🎮", "Gaming"),
        ("💻", "Computer"),
        ("🖥️", "Monitor"),
        ("⌨️", "Keyboard"),
        ("🖱️", "Mouse"),
        ("📷", "Camera"),
        ("🎧", "Headphones"),
        ("🔒", "Lock"),
        ("🔑", "Key"),
        ("💡", "Idea"),
        ("💣", "Bomb"),
        ("🛠️", "Tools"),
        ("📌", "Pin")
    ],

    "Animals": [
        ("🐇", "Rabbit"),
        ("🐱", "Cat"),
        ("🐶", "Dog"),
        ("🦊", "Fox"),
        ("🐺", "Wolf"),
        ("🐼", "Panda"),
        ("🐸", "Frog"),
        ("🐧", "Penguin"),
        ("🦉", "Owl"),
        ("🦋", "Butterfly"),
        ("🐉", "Dragon"),
        ("🦄", "Unicorn")
    ]
}



class SmartStickersMixin(SmartTextMixin):

    def __init__(self, *args, **kwargs):

        self._gallery = None
        self._gallery_active = None
        self._gallery_entries = []

        self._sticker_settings = settings()

        self._favorites = self.load_sticker_list(
            "stickers/favorites"
        )

        self._recent = self.load_sticker_list(
            "stickers/recent"
        )

        self._sticker_dir = data_directory() / "stickers"

        super().__init__(*args, **kwargs)

    # ----------------------------------------
    # STORAGE
    # ----------------------------------------

    def load_sticker_list(self, key):

        try:

            raw = self._sticker_settings.value(
                key, "[]"
            )

            values = json.loads(str(raw))

            if isinstance(values, list):

                return [
                    value for value in values
                    if isinstance(value, str)
                ]

        except Exception:
            pass

        return []

    def save_sticker_lists(self):

        self._sticker_settings.setValue(
            "stickers/favorites",
            json.dumps(self._favorites)
        )

        self._sticker_settings.setValue(
            "stickers/recent",
            json.dumps(self._recent)
        )

        self._sticker_settings.sync()

    # ----------------------------------------
    # TOOLBAR INTEGRATION
    # ----------------------------------------

    def build_toolbar(self):

        super().build_toolbar()

        old = self.tool_buttons["sticker"]

        first_row = self.toolbar_tools_layout

        index = first_row.indexOf(old)

        button = QToolButton(self.toolbar)

        button.setIcon(old.icon())
        button.setIconSize(QSize(19, 19))
        button.setFixedSize(34, 34)
        button.setCheckable(True)

        button.setToolTip("Sticker Studio")

        button.setAccessibleName(
            "Sticker Studio"
        )

        button.setFocusPolicy(
            Qt.FocusPolicy.NoFocus
        )

        button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )

        button.clicked.connect(
            self.toggle_sticker_gallery
        )

        first_row.removeWidget(old)
        old.hide()
        old.deleteLater()

        first_row.insertWidget(index, button)

        self.tool_buttons["sticker"] = button

        self.build_sticker_gallery()

    # ----------------------------------------
    # GALLERY INTERFACE
    # ----------------------------------------

    def build_sticker_gallery(self):

        panel = QFrame(self)

        panel.setObjectName("stickerStudio")
        panel.setProperty("animatedPanel", True)
        panel.setFixedWidth(448)

        self._gallery = panel

        layout = QVBoxLayout(panel)

        layout.setContentsMargins(
            12, 12, 12, 12
        )

        layout.setSpacing(9)

        # Header

        header = QHBoxLayout()

        titles = QVBoxLayout()
        titles.setSpacing(2)

        title = QLabel("Sticker Studio")
        title.setObjectName("galleryTitle")

        titles.addWidget(icon_label(title, "sticker_face", size=18))

        titles.addWidget(
            QLabel("Find your perfect reaction")
        )

        header.addLayout(titles)
        header.addStretch()

        close = QToolButton()

        set_button_icon(close, "close")
        close.setAccessibleName("Close Sticker Studio")
        close.setFixedSize(28, 28)
        close.setToolTip("Close sticker gallery")

        close.clicked.connect(
            self.close_sticker_gallery
        )

        header.addWidget(close)

        layout.addWidget(tool_header(header))

        # Search

        self.sticker_search = QLineEdit()

        self.sticker_search.setPlaceholderText(
            "Search stickers..."
        )

        self.sticker_search.addAction(
            make_icon("search"), QLineEdit.ActionPosition.LeadingPosition
        )

        self.sticker_search.setClearButtonEnabled(
            True
        )

        self.sticker_search.textChanged.connect(
            self.refresh_sticker_grid
        )

        layout.addWidget(self.sticker_search)

        # Categories

        category_row = QHBoxLayout()

        self.sticker_category = QComboBox()

        for name, icon in [
            ("All", "pixelate"),
            ("Faces", "smile"),
            ("Symbols", "sparkles"),
            ("Objects", "layers"),
            ("Animals", "paw"),
            ("Custom", "folder"),
            ("Favorites", "star"),
            ("Recent", "history")
        ]:
            self.sticker_category.addItem(make_icon(icon), name, name)

        self.sticker_category.currentIndexChanged.connect(
            self.refresh_sticker_grid
        )

        category_row.addWidget(
            self.sticker_category, 1
        )

        self.sticker_count = QLabel("0 stickers")

        category_row.addWidget(
            self.sticker_count
        )

        layout.addLayout(category_row)

        # Scrollable sticker grid

        scroll = QScrollArea()

        scroll.setWidgetResizable(True)
        scroll.setFixedHeight(260)

        scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )

        content = QWidget()

        content.setStyleSheet(
            "background: transparent;"
        )

        self.sticker_grid = QGridLayout(content)

        self.sticker_grid.setContentsMargins(
            0, 0, 5, 0
        )

        self.sticker_grid.setSpacing(6)

        self.sticker_grid.setAlignment(
            Qt.AlignmentFlag.AlignTop
            | Qt.AlignmentFlag.AlignLeft
        )

        scroll.setWidget(content)

        layout.addWidget(scroll)

        # Footer

        self.sticker_status = QLabel(
            "Add stickers to your favorites"
        )

        self.sticker_status.setObjectName(
            "galleryAccent"
        )

        layout.addWidget(self.sticker_status)

        import_button = QPushButton(
            "Import PNG stickers"
        )
        set_button_icon(import_button, "upload")

        import_button.clicked.connect(
            self.import_sticker_collection
        )

        layout.addWidget(import_button)

        shortcut = QShortcut(
            QKeySequence("Escape"), panel
        )

        shortcut.setContext(
            Qt.ShortcutContext.WidgetWithChildrenShortcut
        )

        shortcut.activated.connect(
            self.close_sticker_gallery
        )

        self.load_sticker_entries()
        self.refresh_sticker_grid()

        panel.adjustSize()
        panel.hide()

    # ----------------------------------------
    # COLLECTION
    # ----------------------------------------

    def load_sticker_entries(self):

        entries = []

        for category, stickers in EMOJIS.items():

            for emoji, name in stickers:

                entries.append({
                    "key": "emoji:" + emoji,
                    "kind": "emoji",
                    "content": emoji,
                    "name": name,
                    "category": category
                })

        if self._sticker_dir.is_dir():

            for path in sorted(
                self._sticker_dir.glob("*.png")
            ):

                name = path.stem.rsplit(
                    "__", 1
                )[0]

                entries.append({
                    "key": "custom:" + path.name,
                    "kind": "image",
                    "content": path,
                    "name": name,
                    "category": "Custom"
                })

        self._gallery_entries = entries

    def filtered_stickers(self):

        category = (
            self.sticker_category.currentData()
        )

        query = (
            self.sticker_search.text()
            .strip().casefold()
        )

        results = []

        for entry in self._gallery_entries:

            key = entry["key"]

            if category == "Favorites":

                if key not in self._favorites:
                    continue

            elif category == "Recent":

                if key not in self._recent:
                    continue

            elif category != "All":

                if entry["category"] != category:
                    continue

            searchable = (
                entry["name"] + " "
                + (tr(entry["name"]) if entry["kind"] == "emoji" else "") + " "
                + entry["category"] + " " + tr(entry["category"]) + " "
                + str(entry["content"])
            ).casefold()

            if query not in searchable:
                continue

            results.append(entry)

        if category == "Recent":

            results.sort(
                key=lambda entry:
                self._recent.index(entry["key"])
            )

        return results

    # ----------------------------------------
    # STICKER CARDS
    # ----------------------------------------

    def refresh_sticker_grid(self, *args):

        while self.sticker_grid.count():

            item = self.sticker_grid.takeAt(0)

            widget = item.widget()

            if widget is not None:

                widget.hide()
                widget.deleteLater()

        entries = self.filtered_stickers()

        display_text(self.sticker_count, "{count} stickers", count=len(entries))

        if not entries:

            empty = QLabel("No stickers found")

            empty.setContentsMargins(
                10, 25, 10, 10
            )

            self.sticker_grid.addWidget(
                empty, 0, 0, 1, 5
            )

            return

        for index, entry in enumerate(entries):

            card = self.create_sticker_card(entry)

            self.sticker_grid.addWidget(
                card,
                index // 5,
                index % 5
            )

    def create_sticker_card(self, entry):

        key = entry["key"]

        card = QFrame()

        card.setObjectName("stickerCard")
        card.setFixedSize(74, 88)

        layout = QVBoxLayout(card)

        layout.setContentsMargins(
            3, 3, 3, 3
        )

        layout.setSpacing(0)

        # Favorite star

        star_row = QHBoxLayout()

        star_row.setContentsMargins(
            0, 0, 0, 0
        )

        star_row.addStretch()

        star = QToolButton()

        favorite = key in self._favorites

        set_button_icon(
            star, "star_filled" if favorite else "star",
            "#A78BFA" if favorite else "#98A3B9"
        )

        star.setFixedSize(20, 18)

        star.setToolTip(
            "Remove from favorites"
            if favorite
            else "Add to favorites"
        )

        star.clicked.connect(
            lambda checked=False, k=key:
                self.toggle_favorite(k)
        )

        star_row.addWidget(star)

        layout.addLayout(star_row)

        # Sticker preview

        preview = QToolButton()

        preview.setFixedSize(66, 42)

        preview.setCheckable(True)

        preview.setChecked(
            key == self._gallery_active
        )

        preview.setCursor(
            Qt.CursorShape.PointingHandCursor
        )

        preview.setToolTip(entry["name"])
        if entry["kind"] == "image":
            preview.setProperty("literalText", True)

        preview.setAccessibleName(
            entry["name"]
        )

        if entry["kind"] == "emoji":

            font = QFont("Segoe UI Emoji")
            font.setPixelSize(28)

            preview.setFont(font)
            preview.setText(entry["content"])

        else:

            pixmap = QPixmap(
                str(entry["content"])
            )

            preview.setIcon(QIcon(pixmap))
            preview.setIconSize(QSize(38, 38))

        preview.clicked.connect(
            lambda checked=False, e=entry:
                self.select_gallery_sticker(e)
        )

        layout.addWidget(
            preview,
            alignment=Qt.AlignmentFlag.AlignCenter
        )

        label = QLabel()

        label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        label.setStyleSheet(
            "font-size: 10px;"
        )

        label.setText(
            label.fontMetrics().elidedText(
                entry["name"],
                Qt.TextElideMode.ElideRight,
                65
            )
        )

        label.setToolTip(entry["name"])
        label.setProperty("literalText", True)

        layout.addWidget(label)

        return card

    # ----------------------------------------
    # FAVORITES
    # ----------------------------------------

    def toggle_favorite(self, key):

        if key in self._favorites:

            self._favorites.remove(key)

        else:

            self._favorites.insert(0, key)

        self.save_sticker_lists()
        self.refresh_sticker_grid()

    # ----------------------------------------
    # SELECT AND PLACE STICKERS
    # ----------------------------------------

    def select_gallery_sticker(self, entry):

        if entry["kind"] == "emoji":

            self._sticker = (
                "emoji", entry["content"]
            )

        else:

            reader = QImageReader(
                str(entry["content"])
            )

            size = reader.size()

            if (
                not size.isValid()
                or size.width() > 512
                or size.height() > 512
            ):

                QMessageBox.warning(
                    self,
                    tr("Sticker error"),
                    tr("Invalid custom sticker.")
                )

                return

            image = reader.read()

            if image.isNull():

                QMessageBox.warning(
                    self,
                    tr("Sticker error"),
                    tr("Unable to load this sticker.")
                )

                return

            self._sticker = ("image", image)

        self._gallery_active = entry["key"]

        self.close_sticker_gallery()

        self.set_tool("sticker")

        self.setFocus()

    def mousePressEvent(self, event):

        if (
            self._gallery is not None
            and self._gallery.isVisible()
        ):

            self.close_sticker_gallery()
            return

        previous_count = len(self.marks)

        super().mousePressEvent(event)

        if (
            self.tool == "sticker"
            and self._gallery_active is not None
            and len(self.marks) > previous_count
        ):

            key = self._gallery_active

            self._recent = [
                key,
                *[
                    item for item in self._recent
                    if item != key
                ]
            ][:30]

            self.save_sticker_lists()

    # ----------------------------------------
    # IMPORT PNG COLLECTION
    # ----------------------------------------

    def import_sticker_collection(self):

        paths, _ = QFileDialog.getOpenFileNames(
            self,
            tr("Import PNG stickers"),
            "",
            tr("PNG images (*.png)")
        )

        if not paths:
            return

        imported = 0
        skipped = 0

        try:

            self._sticker_dir.mkdir(
                parents=True, exist_ok=True
            )

        except OSError as error:

            QMessageBox.warning(
                self,
                tr("Import error"),
                tr(str(error))
            )

            return

        for filename in paths:

            try:

                path = Path(filename)

                if path.stat().st_size > 25_000_000:

                    skipped += 1
                    continue

                reader = QImageReader(
                    str(path)
                )

                size = reader.size()

                if (
                    not size.isValid()
                    or size.width() > 4096
                    or size.height() > 4096
                ):

                    skipped += 1
                    continue

                image = reader.read()

                if image.isNull():

                    skipped += 1
                    continue

                if max(
                    image.width(),
                    image.height()
                ) > 512:

                    image = image.scaled(
                        512,
                        512,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation
                    )

                name = re.sub(
                    r'[<>:"/\\|?*\x00-\x1f]',
                    "_",
                    path.stem
                ).strip(" .")[:60]

                if not name:
                    name = "Sticker"

                destination = (
                    self._sticker_dir
                    / (
                        name
                        + "__"
                        + uuid.uuid4().hex[:12]
                        + ".png"
                    )
                )

                if image.save(
                    str(destination), "PNG"
                ):

                    imported += 1

                else:

                    skipped += 1

            except Exception:

                skipped += 1

        self.load_sticker_entries()

        self.sticker_search.clear()

        self.sticker_category.setCurrentIndex(self.sticker_category.findData("Custom"))

        self.refresh_sticker_grid()

        display_text(self.sticker_status, "Imported: {imported} · Skipped: {skipped}",
                     imported=imported, skipped=skipped)

    # ----------------------------------------
    # PANEL POSITION
    # ----------------------------------------

    def toggle_sticker_gallery(
        self, checked=False
    ):

        if self._gallery.isVisible():

            self.close_sticker_gallery()

            return

        if self.selection.isEmpty():
            return

        self.finish_text()

        if self._text_panel is not None:

            self._text_panel.hide()

        self.load_sticker_entries()

        self.refresh_sticker_grid()

        set_source_text(self.sticker_status, "Add stickers to your favorites")

        panel = self._gallery

        panel.adjustSize()

        width = panel.width()
        height = panel.height()

        toolbar = self.toolbar.geometry()

        x = max(
            4,
            min(
                toolbar.right() - width + 1,
                self.width() - width - 4
            )
        )

        candidates = [
            toolbar.bottom() + 8,
            toolbar.top() - height - 8
        ]

        y = next(
            (
                value for value in candidates
                if value >= 4
                and value + height
                <= self.height() - 4
            ),
            max(
                4,
                min(
                    toolbar.top() - height - 8,
                    self.height() - height - 4
                )
            )
        )

        panel.move(x, y)

        panel.show()
        panel.raise_()

        self.tool_buttons[
            "sticker"
        ].setChecked(True)

        self.sticker_search.setFocus()

    def close_sticker_gallery(self, *, after=None):

        if self._gallery is None:
            return

        def finish():
            self.tool_buttons["sticker"].setChecked(self.tool == "sticker")
            self.setFocus()
            self.refresh_text_panel()
            if after is not None:
                after()

        fade_out(self._gallery, finish)

    def set_tool(self, tool):

        if self._gallery is not None:

            self._gallery.hide()

        super().set_tool(tool)

    def reset_selection(self):

        if self._gallery is not None:

            self._gallery.hide()

        super().reset_selection()

    def complete(self, result):

        if self._gallery is not None:

            self._gallery.hide()

        super().complete(result)
