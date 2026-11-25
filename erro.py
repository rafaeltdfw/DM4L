class Dm4lError(Exception):
    """Classe base de todos os erros previstos pelo programa."""


class ManifestError(Dm4lError):
    """Manifesto do perfil ausente, corrompido ou com campos inválidos."""


class ProfileNotFoundError(Dm4lError):
    """O perfil pedido não existe na pasta de perfis."""


class ImportRepoError(Dm4lError):
    """Falha ao clonar repositório ou mapear dotfiles para um perfil válido."""