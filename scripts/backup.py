"""Резервное копирование SQLite-базы и медиа PartyQuiz.

Использование:
    python scripts/backup.py
    python scripts/backup.py --keep 14
    python scripts/backup.py --output-dir D:/backups --no-media

Копия БД создаётся через sqlite3 backup API, поэтому её можно запускать
даже при работающем backend (WAL-журнал учитывается корректно).
"""
from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA_DIR = PROJECT_ROOT / "data"
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "backups"
DB_FILENAME = "partyquiz.db"
BACKUP_PREFIX = "partyquiz-"


def create_backup(data_dir: Path, output_dir: Path, include_media: bool) -> Path:
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    backup_dir = output_dir / f"{BACKUP_PREFIX}{timestamp}"
    suffix = 1
    while backup_dir.exists():
        suffix += 1
        backup_dir = output_dir / f"{BACKUP_PREFIX}{timestamp}-{suffix}"
    backup_dir.mkdir(parents=True)

    db_source = data_dir / DB_FILENAME
    copied: list[str] = []
    if db_source.exists():
        db_target = backup_dir / DB_FILENAME
        source_conn = sqlite3.connect(str(db_source), timeout=30)
        try:
            target_conn = sqlite3.connect(db_target)
            try:
                source_conn.backup(target_conn)
            finally:
                target_conn.close()
        finally:
            source_conn.close()
        copied.append(DB_FILENAME)
    else:
        print(f"Предупреждение: база {db_source} не найдена — копирую только медиа.")

    media_source = data_dir / "media"
    if include_media and media_source.exists():
        shutil.copytree(media_source, backup_dir / "media")
        copied.append("media/")

    manifest = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "db_source": str(db_source),
        "media_included": include_media and media_source.exists(),
        "items": copied,
    }
    (backup_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return backup_dir


def rotate_backups(output_dir: Path, keep: int) -> list[Path]:
    if keep <= 0:
        return []
    backups = sorted(
        (path for path in output_dir.iterdir() if path.is_dir() and path.name.startswith(BACKUP_PREFIX)),
        key=lambda path: path.name,
    )
    stale = backups[:-keep] if len(backups) > keep else []
    for path in stale:
        shutil.rmtree(path, ignore_errors=True)
    return stale


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Резервная копия PartyQuiz (SQLite + медиа)")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR, help="Каталог с partyquiz.db и media/")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR, help="Куда сохранять резервные копии")
    parser.add_argument("--keep", type=int, default=7, help="Сколько последних копий хранить (0 — не удалять старые)")
    parser.add_argument("--no-media", action="store_true", help="Не копировать каталог media")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    data_dir: Path = args.data_dir.resolve()
    output_dir: Path = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    backup_dir = create_backup(data_dir, output_dir, include_media=not args.no_media)
    removed = rotate_backups(output_dir, args.keep)

    total_bytes = sum(path.stat().st_size for path in backup_dir.rglob("*") if path.is_file())
    print(f"Резервная копия создана: {backup_dir} ({total_bytes / 1024:.1f} КБ)")
    if removed:
        print(f"Удалены старые копии: {', '.join(path.name for path in removed)}")
    print("Восстановление: остановить backend, заменить data/partyquiz.db и data/media/, запустить backend.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
