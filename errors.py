class Dm4lError(Exception):
    """Classe base de todos os erros previstos pelo programa."""


class ManifestError(Dm4lError):
    """Manifesto do perfil ausente, corrompido ou com campos inválidos."""


class ProfileNotFoundError(Dm4lError):
    """O perfil pedido não existe na pasta de perfis."""


class StateError(Dm4lError):
    """O arquivo de estado está corrompido ou ilegível."""


class UnsafePathError(Dm4lError):
    """Caminho de destino fora do HOME (tentativa de escapar do diretório)."""


class ImportRepoError(Dm4lError):
    """Falha ao clonar repositório ou mapear dotfiles para um perfil válido."""
    """Falha ao clonar repositório ou mapear dotfiles para um perfil válido."""