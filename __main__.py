import sys
from pathlib import Path

if __package__ in (None, ""):
    _pkg_dir = Path(__file__).resolve().parent
    sys.path.insert(0, str(_pkg_dir.parent))
    __package__ = _pkg_dir.name

from .cli import main

if __name__ == "__main__":
    sys.exit(main())