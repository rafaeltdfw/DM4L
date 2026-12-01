import argparse # modulo de linha de comando
import sys
from pathlib import Path

if __package__ in (None, ""):
    _pkg_dir = Path(__file__).resolve().parent
    sys.path.insert(0, str(_pkg_dir.parent))
    __package__ = _pkg_dir.name

from .erro import Dm4lError
from .importer import import_from_git
from .manifest import delete_profile, get_profiles_summary, list_profiles

DEFAULT_PROFILES = Path.cwd() / "profiles" # salva tudo na pasta profiles

# definir argumentos para ser usados no terminal
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dm4l",
        description="Dotfile Manager 4 Linux",
    )
    parser.add_argument(
        "--profiles-dir", type=Path, default=DEFAULT_PROFILES,
        help="pasta com os perfis (padrão: ./profiles)",
    )
    sub = parser.add_subparsers(dest="command", required=False)

    p_list = sub.add_parser("list", help="lista os perfis disponíveis")
    p_list.add_argument("-d", "--details", action="store_true", help="mostra arquivos e pacotes")

    p_import = sub.add_parser("import-git", help="importa dotfiles de um repositório Git")
    p_import.add_argument("url", help="URL ou caminho local do repositório Git")
    p_import.add_argument("--name", default=None, help="nome do perfil")

    p_del = sub.add_parser("delete", help="remove um perfil")
    p_del.add_argument("name", help="nome do perfil")

    sub.add_parser("menu", help="abre o modo interativo no terminal")
    return parser

# lê os argumentos
def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command is None or args.command == "menu":
            return _interactive_menu(args.profiles_dir)
        return _dispatch(args)
    except Dm4lError as exc:
        print(f"erro: {exc}", file=sys.stderr)
        return 1


# mostra perfil disponivel
def _print_profiles(profiles_dir: Path, details: bool) -> None:
    if not details:
        names = list_profiles(profiles_dir)
        if not names:
            print("Nenhum perfil encontrado.")
            return
        for name in names:
            print(name)
        return

    summaries = get_profiles_summary(profiles_dir)
    if not summaries:
        print("Nenhum perfil encontrado.")
        return
    for prof in summaries:
        pkgs = ", ".join(prof.get("packages", [])) or "nenhum"
        print(f"[{prof['name']}] ({len(prof['files'])} arquivo(s)) | pacotes: {pkgs}")
        for item in prof["files"]:
            print(f"  {item['target']}  <-  {item['source']}")


# proprio nome diz, menu
def _interactive_menu(profiles_dir: Path) -> int:
    while True:
        print("\n== DM4L ==")
        print("1. Listar perfis")
        print("2. Ver detalhes dos perfis")
        print("3. Importar dotfile do Git")
        print("4. Excluir perfil")
        print("0. Sair")

        choice = input("Escolha uma opção: ").strip()
        try:
            if choice == "0":
                return 0
            elif choice == "1":
                _print_profiles(profiles_dir, details=False)
            elif choice == "2":
                _print_profiles(profiles_dir, details=True)
            elif choice == "3":
                url = input("URL do repositório Git: ").strip()
                custom = input("Nome do perfil (Enter para automático): ").strip() or None
                manifest = import_from_git(url, profiles_dir, custom)
                print(
                    f"Perfil '{manifest['name']}' importado "
                    f"({len(manifest['files'])} arquivos, {len(manifest['packages'])} pacotes)."
                )
            elif choice == "4":
                name = input("Nome do perfil para excluir: ").strip()
                delete_profile(profiles_dir, name)
                print(f"Perfil '{name}' removido.")
            else:
                print("Opção inválida.")
        except Dm4lError as exc:
            print(f"Erro: {exc}")


# gerencia comando fora do menu
def _dispatch(args) -> int:
    if args.command == "list":
        _print_profiles(args.profiles_dir, args.details)
    elif args.command == "import-git":
        manifest = import_from_git(args.url, args.profiles_dir, args.name)
        print(
            f"perfil '{manifest['name']}' importado com "
            f"{len(manifest['files'])} arquivo(s) e "
            f"{len(manifest['packages'])} pacote(s) detectado(s)."
        )
    elif args.command == "delete":
        delete_profile(args.profiles_dir, args.name)
        print(f"perfil '{args.name}' removido")
    return 0


if __name__ == "__main__":
    sys.exit(main())
