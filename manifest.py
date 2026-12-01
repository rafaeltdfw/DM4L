import json
import shutil
from pathlib import Path
from .erro import ManifestError, ProfileNotFoundError

MANIFEST_NAME = "manifest.json"


#limpa o nome do perfil para evitar erros
def validate_profile_name(name: str) -> str:
    clean = name.strip()
    if not clean or "/" in clean or "\\" in clean or clean in (".", ".."):
        raise ManifestError(f"nome de perfil inválido: '{name}'")
    return clean


# lista os perfis com json
def list_profiles(profiles_dir: Path) -> list[str]:
    if not profiles_dir.is_dir():
        return []
    return sorted(
        entry.name
        for entry in profiles_dir.iterdir()
        if entry.is_dir() and (entry / MANIFEST_NAME).is_file()
    )


# pega json e devolve como dicionario
def load_manifest(profiles_dir: Path, name: str) -> dict:
    profile_dir = profiles_dir / name
    manifest_path = profile_dir / MANIFEST_NAME
    if not manifest_path.is_file():
        raise ProfileNotFoundError(f"perfil '{name}' não encontrado")

    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ManifestError(f"manifesto de '{name}' não é um JSON válido: {exc}") from exc

    validate_manifest(data, profile_dir)
    return data

# reune os manifest ja validados de todos os perfis
def get_profiles_summary(profiles_dir: Path) -> list[dict]:
    return [load_manifest(profiles_dir, name) for name in list_profiles(profiles_dir)]

# deleta um perfil
def delete_profile(profiles_dir: Path, name: str) -> None:
    clean_name = validate_profile_name(name)
    profile_dir = profiles_dir / clean_name
    if not (profile_dir / MANIFEST_NAME).is_file():
        raise ProfileNotFoundError(f"perfil '{clean_name}' não encontrado")
    shutil.rmtree(profile_dir)

#validar um perfil e ve se ta tudo certo com o conteudo e pasta
def validate_manifest(data, profile_dir: Path) -> None:
    if not isinstance(data, dict):
        raise ManifestError("o manifesto deve ser um objeto JSON")
    if "name" not in data or "files" not in data:
        raise ManifestError("campos obrigatórios ausentes: 'name' e 'files'")
    if not isinstance(data["name"], str) or not data["name"].strip():
        raise ManifestError("'name' deve ser um texto não vazio")
    if not isinstance(data["files"], list) or len(data["files"]) == 0:
        raise ManifestError("'files' deve ser uma lista não vazia")

    seen_targets = set()
    for idx, item in enumerate(data["files"], start=1):
        if not isinstance(item, dict):
            raise ManifestError(f"item {idx} de 'files' não é um objeto")
        for key in ("source", "target"):
            val = item.get(key)
            if not isinstance(val, str) or not val.strip():
                raise ManifestError(f"item {idx}: '{key}' ausente ou vazio")
        if not (profile_dir / item["source"]).is_file():
            raise ManifestError(f"item {idx}: origem não existe: {item['source']}")
        target = item["target"].strip()
        if target in seen_targets:
            raise ManifestError(f"item {idx}: destino duplicado: {target}")
        seen_targets.add(target)
