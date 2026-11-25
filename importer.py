import json
import shutil
import subprocess
from pathlib import Path
from .erro import ImportRepoError
from .manifest import MANIFEST_NAME, validate_manifest, validate_profile_name
from .pacotes import extract_packages_from_files

IGNORED_DIRS = {
    ".git", ".github", "screenshots", "screenshot",
    "assets", "wallpapers", "docs", "__pycache__",
}
IGNORED_FILES = {"readme.md", "readme", "license", "license.md", ".gitignore", ".gitmodules"}
IGNORED_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".md"}
ROOT_DOTFILES = {
    "bashrc", "bash_profile", "zshrc", "zprofile", "vimrc",
    "gitconfig", "xinitrc", "xprofile", "profile", "tmux.conf",
}
XDG_CONFIG_DIRS = {
    "alacritty", "bspwm", "dunst", "fastfetch", "fish", "foot", "hypr",
    "i3", "kitty", "mako", "neofetch", "nvim", "picom", "polybar",
    "ranger", "rofi", "sway", "sxhkd", "waybar", "wofi", "zellij",
}


def infer_profile_name(repo_url: str) -> str:
    cleaned = repo_url.rstrip("/").removesuffix(".git")
    parts = [p for p in cleaned.split("/") if p]
    if not parts:
        raise ImportRepoError(f"URL de repositório inválida: '{repo_url}'")

    repo_name = parts[-1].lstrip(".")
    owner = parts[-2] if len(parts) >= 2 and ":" not in parts[-2] else ""
    raw_name = f"{owner}-{repo_name}" if owner else repo_name
    safe = "".join(ch if (ch.isalnum() or ch in ("-", "_")) else "-" for ch in raw_name.lower()).strip("-")
    if not safe:
        raise ImportRepoError("não foi possível deduzir um nome válido para o perfil")
    return safe


def infer_target(rel_parts: tuple[str, ...]) -> str | None:
    if any(part in IGNORED_DIRS for part in rel_parts[:-1]):
        return None

    lower_name = rel_parts[-1].lower()
    if lower_name in IGNORED_FILES or Path(lower_name).suffix in IGNORED_EXTS:
        return None

    first = rel_parts[0]
    if first in (".config", "config") and len(rel_parts) >= 2:
        return f"~/.config/{'/'.join(rel_parts[1:])}"
    if len(rel_parts) >= 2 and rel_parts[1].startswith("."):
        return f"~/{'/'.join(rel_parts[1:])}"
    if first in XDG_CONFIG_DIRS and len(rel_parts) >= 2:
        return f"~/.config/{'/'.join(rel_parts)}"
    if len(rel_parts) == 1 and first.startswith("."):
        return f"~/{first}"
    if len(rel_parts) == 1 and lower_name in ROOT_DOTFILES:
        return f"~/.{first}"
    return None


def discover_mappings(files_dir: Path) -> list[dict[str, str]]:
    mappings: list[dict[str, str]] = []
    seen_targets: set[str] = set()

    for path in sorted(files_dir.rglob("*")):
        if not path.is_file() or path.is_symlink():
            continue
        rel_path = path.relative_to(files_dir)
        target = infer_target(rel_path.parts)
        if target is None or target in seen_targets:
            continue
        seen_targets.add(target)
        mappings.append({"source": f"files/{rel_path.as_posix()}", "target": target})

    return mappings


def import_from_git(repo_url: str, profiles_dir: Path, name: str | None = None) -> dict:
    if shutil.which("git") is None:
        raise ImportRepoError("o comando 'git' não está disponível no sistema")

    profile_name = validate_profile_name(name) if name else infer_profile_name(repo_url)
    profile_dir = profiles_dir / profile_name
    if profile_dir.exists():
        raise ImportRepoError(f"o perfil '{profile_name}' já existe")

    files_dir = profile_dir / "files"
    profiles_dir.mkdir(parents=True, exist_ok=True)

    try:
        subprocess.run(
            ["git", "clone", "--depth", "1", repo_url, str(files_dir)],
            check=True, capture_output=True, text=True,
        )
        shutil.rmtree(files_dir / ".git", ignore_errors=True)

        mappings = discover_mappings(files_dir)
        if not mappings:
            raise ImportRepoError("nenhum dotfile reconhecível foi encontrado no repositório")

        manifest_data = {
            "name": profile_name,
            "description": f"Importado de {repo_url}",
            "packages": extract_packages_from_files(files_dir, mappings),
            "files": mappings,
        }
        (profile_dir / MANIFEST_NAME).write_text(
            json.dumps(manifest_data, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        validate_manifest(manifest_data, profile_dir)
        return manifest_data
    except subprocess.CalledProcessError as exc:
        shutil.rmtree(profile_dir, ignore_errors=True)
        raise ImportRepoError(f"erro ao clonar repositório: {exc.stderr.strip() or exc}") from exc
    except Exception:
        shutil.rmtree(profile_dir, ignore_errors=True)
        raise