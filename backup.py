import shutil
from datetime import datetime
from pathlib import Path
from .state import data_dir


def new_backup_dir(home: Path) -> Path:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    return data_dir(home) / "backups" / stamp


def backup_file(target: Path, backup_dir: Path, home: Path) -> str:
    relative = target.relative_to(home)
    saved = backup_dir / relative
    saved.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(target), str(saved))
    return str(relative)


def restore_backup(backup_dir: Path, home: Path, relatives: list[str]) -> int:
    restored = 0
    for rel in relatives:
        saved = backup_dir / rel
        if not saved.exists() and not saved.is_symlink():
            continue
        destination = home / rel
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(saved), str(destination))
        restored += 1
    return restored