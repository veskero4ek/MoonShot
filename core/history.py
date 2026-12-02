import sqlite3
import time
from contextlib import contextmanager, closing
from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import QIODevice, QSaveFile

from core.preferences import data_directory, preference


IMAGE_FORMATS = {
    "PNG": (".png", "PNG (*.png)"),
    "JPEG": (".jpg", "JPEG (*.jpg *.jpeg)"),
    "WebP": (".webp", "WebP (*.webp)"),
}


def write_pixmap(pixmap, path, format_name):
    output = QSaveFile(str(path))
    if not output.open(QIODevice.OpenModeFlag.WriteOnly):
        raise OSError(output.errorString())
    if not pixmap.save(output, format_name):
        output.cancelWriting()
        raise OSError("Unable to save the image.")
    if not output.commit():
        raise OSError(output.errorString())


class CaptureHistory:
    def __init__(self):
        root = data_directory()
        self.files = root / "captures"
        self.files.mkdir(exist_ok=True)
        self.database = root / "history.sqlite3"
        with self.connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS captures (
                    id INTEGER PRIMARY KEY,
                    path TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    name TEXT NOT NULL COLLATE NOCASE,
                    kind TEXT NOT NULL,
                    created REAL NOT NULL,
                    bytes INTEGER NOT NULL,
                    width INTEGER NOT NULL DEFAULT 0,
                    height INTEGER NOT NULL DEFAULT 0,
                    duration REAL,
                    favorite INTEGER NOT NULL DEFAULT 0,
                    managed INTEGER NOT NULL DEFAULT 0
                )
            """)
            db.execute("CREATE INDEX IF NOT EXISTS capture_date ON captures(created)")

    @contextmanager
    def connect(self):
        with closing(sqlite3.connect(self.database)) as db, db:
            db.row_factory = sqlite3.Row
            db.create_function("casefold", 1, str.casefold, deterministic=True)
            yield db

    def remember_image(self, pixmap, path=None):
        if not preference("history/enabled"):
            return
        managed = path is None
        if managed:
            filename = time.strftime("MoonShot_%Y-%m-%d_%H-%M-%S")
            path = self.files / f"{filename}_{uuid4().hex[:6]}.png"
            write_pixmap(pixmap, path, "PNG")
        try:
            self.remember_file(path, "image", pixmap.width(), pixmap.height(), managed=managed)
        except (OSError, sqlite3.Error):
            if managed:
                path.unlink(missing_ok=True)
            raise

    def remember_file(self, path, kind, width=0, height=0, duration=None, managed=False):
        if not preference("history/enabled"):
            return
        path = Path(path).resolve()
        info = path.stat()
        with self.connect() as db:
            db.execute("""
                INSERT INTO captures(path,name,kind,created,bytes,width,height,duration,managed)
                VALUES(?,?,?,?,?,?,?,?,?)
                ON CONFLICT(path) DO UPDATE SET kind=excluded.kind, created=excluded.created,
                bytes=excluded.bytes, width=excluded.width, height=excluded.height,
                duration=excluded.duration
            """, (str(path), path.name, kind, time.time(), info.st_size,
                  width, height, duration, managed))
        self.prune()

    def query(self, search="", kind="", since=None, sort="date", favorites=False):
        clauses = ["instr(casefold(name), ?) > 0"]
        args = [search.casefold()]
        if kind:
            clauses.append("kind = ?")
            args.append(kind)
        if since is not None:
            clauses.append("created >= ?")
            args.append(since)
        if favorites:
            clauses.append("favorite = 1")
        order = {"date": "created DESC", "name": "casefold(name)", "size": "bytes DESC"}[sort]
        with self.connect() as db:
            rows = db.execute(
                f"SELECT * FROM captures WHERE {' AND '.join(clauses)} ORDER BY {order}, id DESC", args
            ).fetchall()
        return rows

    def mark_favorite(self, entry):
        with self.connect() as db:
            db.execute("UPDATE captures SET favorite = ? WHERE id = ?",
                       (not entry["favorite"], entry["id"]))

    def set_metadata(self, entry, width, height, duration):
        with self.connect() as db:
            db.execute("""
                UPDATE captures SET width=?, height=?, duration=COALESCE(?, duration)
                WHERE id=? AND path=? AND created=?
            """, (width, height, duration, entry["id"], entry["path"], entry["created"]))

    def rename(self, entry, name):
        source = Path(entry["path"])
        target = source.with_name(name)
        if target == source and target.name == source.name:
            return
        if target.exists() and not target.samefile(source):
            raise FileExistsError(str(target))
        with self.connect() as db:
            if db.execute("SELECT id FROM captures WHERE path=? AND id<>?",
                          (str(target), entry["id"])).fetchone():
                raise FileExistsError(str(target))
            source.rename(target)
            try:
                db.execute("UPDATE captures SET path=?, name=? WHERE id=?",
                           (str(target), target.name, entry["id"]))
                db.commit()
            except sqlite3.Error:
                target.rename(source)
                raise

    def remove(self, entry, delete_file=False):
        path = Path(entry["path"])
        if delete_file:
            path.unlink(missing_ok=True)
        with self.connect() as db:
            db.execute("DELETE FROM captures WHERE id=?", (entry["id"],))

    def clear(self):
        for entry in self.query():
            self.remove(entry, self.is_managed(entry))

    def is_managed(self, entry):
        return entry["managed"] and Path(entry["path"]).parent == self.files

    def prune(self):
        days = max(0, preference("history/days"))
        limit = max(0, preference("history/limit_mb")) * 1024 ** 2
        if not days and not limit:
            return 0
        now = time.time()
        total = 0
        removed = 0
        for entry in self.query():
            if entry["favorite"]:
                continue
            managed = self.is_managed(entry)
            size = entry["bytes"] if managed else 0
            if (days and entry["created"] < now - days * 86400) or (limit and total + size > limit and managed):
                self.remove(entry, managed)
                removed += 1
            else:
                total += size
        return removed
