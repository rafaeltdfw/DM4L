import json
import os
from pathlib import Path
from .errors import StateError


def data_dir(home: Path) -> Path:
    return home / ".local" / "share" / "dotswitch"


def state_path(home: Path) -> Path:
    return data_dir(home) / "state.json"


def empty_state() -> dict:
    return {"active_profile": None, "links": [], "backup": None}


def load_state(home: Path) -> dict:
    path = state_path(home)
    if not path.is_file():
        return empty_state()

    try:
        with open(path, "r", encoding="utf-8") as fh:
            state = json.load(fh)
    except json.JSONDecodeError as exc:
        raise StateError(f"state.json corrompido: {exc}") from exc

    if not isinstance(state, dict) or not isinstance(state.get("links"), list):
        raise StateError("state.json com estrutura inesperada")

    state.setdefault("active_profile", None)
    state.setdefault("backup", None)
    return state


def save_state(home: Path, state: dict) -> None:
    path = state_path(home)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")

    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(state, fh, indent=2, ensure_ascii=False)
        fh.write("\n")

    os.replace(tmp, path)