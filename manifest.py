import json
from pathlib import Path
from .errors import ManifestError, ProfileNotFoundError

MANIFEST_NAME = "manifest.json"


def list_profiles(profiles_dir: Path) -> list[str]:
    if not profiles_dir.is_dir():
        return []
    names = []
    for entry in profiles_dir.iterdir():
        if entry.is_dir() and (entry / MANIFEST_NAME).is_file():
            names.append(entry.name)
    return sorted(names)


def load_manifest(profiles_dir: Path, name: str) -> dict:
    profile_dir = profiles_dir / name
    manifest_path = profile_dir / MANIFEST_NAME

    if not manifest_path.is_file():
        raise ProfileNotFoundError(f"perfil '{name}' não encontrado")

    try:
        with open(manifest_path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except json.JSONDecodeError as exc:
        raise ManifestError(
            f"manifesto de '{name}' não é um JSON válido: {exc}"
        ) from exc

    validate_manifest(data, profile_dir)
    return data


def get_profiles_summary(profiles_dir: Path) -> list[dict]:
    summaries = []
    for name in list_profiles(profiles_dir):
        data = load_manifest(profiles_dir, name)
        summaries.append(
            {
                "name": data["name"],
                "description": data.get("description", ""),
                "packages": data.get("packages", []),
                "install_script": data.get("install_script"),
                "files": data["files"],
            }
        )
    return summaries


def validate_manifest(data, profile_dir: Path) -> None:
    if not isinstance(data, dict):
        raise ManifestError("o manifesto deve ser um objeto JSON")

    for key in ("name", "files"):
        if key not in data:
            raise ManifestError(f"campo obrigatório ausente: '{key}'")

    if not isinstance(data["name"], str) or not data["name"].strip():
        raise ManifestError("'name' deve ser um texto não vazio")

    files = data["files"]
    if not isinstance(files, list):
        raise ManifestError("'files' deve ser uma lista")

    if len(files) == 0 and not data.get("install_script"):
        raise ManifestError(
            "'files' deve ter ao menos um item quando não há 'install_script'"
        )

    seen_targets = set()
    for index, item in enumerate(files, start=1):
        if not isinstance(item, dict):
            raise ManifestError(f"item {index} de 'files' não é um objeto")

        for key in ("source", "target"):
            value = item.get(key)
            if not isinstance(value, str) or not value.strip():
                raise ManifestError(f"item {index}: '{key}' ausente ou vazio")

        source = profile_dir / item["source"]
        if not source.is_file():
            raise ManifestError(
                f"item {index}: arquivo de origem não existe: {item['source']}"
            )

        target = item["target"].strip()
        if target in seen_targets:
            raise ManifestError(f"item {index}: destino duplicado: {target}")
        seen_targets.add(target)