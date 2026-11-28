import re
import urllib.error
import urllib.request
from pathlib import Path
from .errors import ImportRepoError

PKG_MANAGERS = ("pacman", "yay", "paru", "apt", "apt-get", "dnf", "zypper", "brew")


INSTALL_FLAGS = {
    "-S", "-Sy", "-Syu", "--needed", "--noconfirm",
    "install", "-y", "--yes", "-q", "--quiet",
}


RISK_RULES = [
    ("usa sudo (privilégios de administrador)", re.compile(r"\bsudo\b")),
    ("remove arquivos recursivamente (rm -rf)", re.compile(r"\brm\s+-[a-zA-Z]*r[a-zA-Z]*f|\brm\s+-[a-zA-Z]*f[a-zA-Z]*r")),
    ("altera o shell padrão do usuário (chsh)", re.compile(r"\bchsh\b")),
    ("baixa e executa outro script remoto (curl/wget | sh)", re.compile(r"(curl|wget)\b.*\|\s*(ba)?sh\b")),
    ("altera serviços do sistema (systemctl)", re.compile(r"\bsystemctl\b")),
]

#
DOTFILE_PATTERN = re.compile(
    r"(?:~|\$HOME|\$\{HOME\})/(\.[a-zA-Z0-9._-]+(?:/[a-zA-Z0-9._-]+)*)"
)


def extract_url_from_input(raw_input: str) -> str:
    text = raw_input.strip()
    if not text:
        raise ImportRepoError("URL ou comando de instalação vazio")

    before_pipe = text.split("|", 1)[0].strip()
    tokens = [tok.strip("\"'") for tok in before_pipe.split()]

    candidate = ""
    for tok in tokens:
        if tok in ("curl", "wget") or tok.startswith("-"):
            continue
        if "." in tok or tok.startswith(("http://", "https://")):
            candidate = tok
            break

    if not candidate:
        raise ImportRepoError(f"não foi possível identificar uma URL válida em: '{raw_input}'")

    if not candidate.startswith(("http://", "https://")):
        candidate = f"https://{candidate}"

    return candidate


def fetch_remote_script(url: str, timeout: int = 15) -> str:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "dm4l-dotfile-manager/0.1 (Linux)"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw_bytes = resp.read()
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise ImportRepoError(f"falha ao baixar script de '{url}': {exc}") from exc

    if b"\x00" in raw_bytes[:1024]:
        raise ImportRepoError("o arquivo baixado parece ser binário, não um script shell")

    content = raw_bytes.decode("utf-8", errors="replace").strip()
    if not content:
        raise ImportRepoError("o script remoto está vazio")

    lower_head = content[:300].lower()
    if "<!doctype html" in lower_head or "<html" in lower_head:
        raise ImportRepoError("a URL retornou uma página HTML em vez de um script shell")

    return content + "\n"


def audit_shell_script(script_text: str) -> dict:
    packages: set[str] = set()
    touched_targets: set[str] = set()
    risks: list[str] = []
    seen_risk_labels: set[str] = set()

    for raw_line in script_text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        # 1. Detecta alertas de risco
        for label, pattern in RISK_RULES:
            if label not in seen_risk_labels and pattern.search(line):
                seen_risk_labels.add(label)
                risks.append(label)

        # 2. Detecta dotfiles/diretórios em $HOME citados no script
        for match in DOTFILE_PATTERN.finditer(line):
            rel_target = match.group(1).rstrip("\"'`;)")
            touched_targets.add(f"~/{rel_target}")

        # 3. Extrai pacotes de comandos como "sudo pacman -S --needed zsh git"
        clean_line = line.replace("&&", ";").replace("||", ";")
        for segment in clean_line.split(";"):
            words = [w.strip("\"'") for w in segment.split()]
            for idx, word in enumerate(words):
                if word in PKG_MANAGERS:
                    for arg in words[idx + 1 :]:
                        if arg in INSTALL_FLAGS or arg.startswith("-"):
                            continue
                        if arg.startswith(("$", "/", "~")):
                            break
                        if re.match(r"^[a-zA-Z0-9._+-]+$", arg):
                            packages.add(arg)

    return {
        "packages": sorted(packages),
        "touched_targets": sorted(touched_targets),
        "risks": risks,
    }