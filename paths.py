from pathlib import Path
from .errors import UnsafePathError


def expand_target(raw: str, home: Path) -> Path:
    text = raw.strip()
    if not text:
        raise UnsafePathError("destino vazio no manifesto")

    norm_home = Path(_normalize(str(home)))

    if text == "~":
        candidate = norm_home
    elif text.startswith("~/"):
        candidate = norm_home / text[2:]
    elif text.startswith("/"):
        candidate = Path(text)
    else:
        candidate = norm_home / text

    resolved = Path(_normalize(str(candidate)))

    if not is_inside(resolved, norm_home):
        raise UnsafePathError(f"destino '{raw}' sai do diretório home ({home})")
    if resolved == norm_home:
        raise UnsafePathError("o destino não pode ser o próprio HOME")
    return resolved


def _normalize(path_str: str) -> str:
    parts = []
    for piece in path_str.split("/"):
        if piece in ("", "."):
            continue
        if piece == "..":
            if parts:
                parts.pop()
            continue
        parts.append(piece)
    return "/" + "/".join(parts)


def is_inside(path: Path, base: Path) -> bool:
    base_parts = Path(_normalize(str(base))).parts
    path_parts = Path(_normalize(str(path))).parts
    return path_parts[: len(base_parts)] == base_parts