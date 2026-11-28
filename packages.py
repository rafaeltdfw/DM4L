import shutil
import subprocess
from pathlib import Path
from .errors import Dm4lError 

KNOWN_TOOLS = {
    "alacritty",
    "btop",
    "dunst",
    "fastfetch",
    "feh",
    "fish",
    "foot",
    "grim",
    "hyprland",
    "hyprlock",
    "hyprpaper",
    "i3",
    "kitty",
    "mako",
    "neofetch",
    "nvim",
    "picom",
    "polybar",
    "ranger",
    "rofi",
    "slurp",
    "sway",
    "swww",
    "tmux",
    "waybar",
    "wofi",
    "zellij",
    "zsh",
}


class PackageInstallError(Dm4lError):
    """Falha ao instalar pacotes do sistema."""


def extract_packages_from_files(files_dir: Path, mappings: list[dict]) -> list[str]:
    """Analisa os arquivos mapeados e extrai nomes de programas/pacotes usados."""
    detected: set[str] = set()

    for item in mappings:
        rel_source = item["source"].removeprefix("files/")
        file_path = files_dir / rel_source
        if not file_path.is_file():
            continue

        target_parts = Path(item["target"]).parts
        if ".config" in target_parts:
            idx = target_parts.index(".config")
            if idx + 1 < len(target_parts):
                app_dir = target_parts[idx + 1].lower()
                if app_dir in KNOWN_TOOLS:
                    detected.add(app_dir)

        try:
            content = file_path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue

        for raw_line in content.splitlines():
            line = raw_line.strip()
            if not line or line.startswith(("#", "//", ";")):
                continue

            if line.startswith(("exec-once", "exec ")) and "=" in line:
                cmd_part = line.split("=", 1)[1].strip()
                first_word = cmd_part.split()[0].lstrip("&|;") if cmd_part else ""
                if first_word and first_word.isidentifier():
                    detected.add(first_word)

            tokens = {
                tok.strip(" ;&|()'\"")
                for tok in line.replace("=", " ").split()
            }
            detected.update(tokens & KNOWN_TOOLS)

    return sorted(detected)


def check_packages(packages: list[str]) -> dict[str, list[str]]:
    required = set(packages)
    installed = {pkg for pkg in required if shutil.which(pkg) is not None}
    missing = required - installed

    return {
        "installed": sorted(installed),
        "missing": sorted(missing),
    }


def install_missing_packages(missing: list[str], dry_run: bool = False) -> list[str]:
    if not missing:
        return []

    if shutil.which("pacman") is not None:
        cmd = ["sudo", "pacman", "-S", "--needed", "--noconfirm", *missing]
    elif shutil.which("apt-get") is not None:
        cmd = ["sudo", "apt-get", "install", "-y", *missing]
    else:
        raise PackageInstallError(
            "nenhum gerenciador suportado (pacman/apt) encontrado neste sistema"
        )

    if dry_run:
        return cmd

    try:
        subprocess.run(cmd, check=True)
    except subprocess.CalledProcessError as exc:
        raise PackageInstallError(
            f"falha ao executar '{' '.join(cmd)}' (código {exc.returncode})"
        ) from exc

    return cmd