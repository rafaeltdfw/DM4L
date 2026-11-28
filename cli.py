import argparse
import os
import subprocess
import sys
from pathlib import Path
from . import engine
from .errors import Dm4lError
from .importer import import_from_git
from .manifest import get_profiles_summary, list_profiles, load_manifest
from .packages import check_packages, install_missing_packages

DEFAULT_PROFILES = Path(__file__).resolve().parent.parent / "profiles"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dm4l",
        description="Dotfile Manager 4 Linux — gerenciador transacional de perfis.",
    )
    parser.add_argument(
        "--profiles-dir",
        type=Path,
        default=DEFAULT_PROFILES,
        help="pasta com os perfis (padrão: ./profiles)",
    )
    parser.add_argument(
        "--home",
        type=Path,
        default=None,
        help="HOME alternativo para testes sem tocar no sistema real",
    )

    sub = parser.add_subparsers(dest="command", required=False)

    p_list = sub.add_parser("list", help="lista os perfis disponíveis")
    p_list.add_argument(
        "-d", "--details", action="store_true", help="mostra arquivos e pacotes"
    )

    sub.add_parser("status", help="mostra o perfil ativo")

    p_apply = sub.add_parser("apply", help="ativa um perfil")
    p_apply.add_argument("name", help="nome do perfil")
    p_apply.add_argument(
        "--dry-run", action="store_true", help="simula sem alterar o disco"
    )
    p_apply.add_argument(
        "--install-packages",
        action="store_true",
        help="instala automaticamente pacotes ausentes via pacman/apt",
    )
    p_apply.add_argument(
        "--run-script",
        action="store_true",
        help="executa o script de instalação do perfil (se existir)",
    )

    p_diff = sub.add_parser("diff", help="compara dois perfis")
    p_diff.add_argument("name_a", help="primeiro perfil")
    p_diff.add_argument("name_b", help="segundo perfil")

    sub.add_parser("rollback", help="remove links e restaura o backup")

    p_import = sub.add_parser("import-git", help="importa dotfiles de um repositório Git")
    p_import.add_argument("url", help="URL ou caminho local do repositório Git")
    p_import.add_argument("--name", default=None, help="nome do perfil")

    sub.add_parser("menu", help="abre o modo interativo no terminal")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    home = (args.home or Path(os.path.expanduser("~"))).resolve()
    try:
        if args.command is None or args.command == "menu":
            return _interactive_menu(args.profiles_dir, home)
        return _dispatch(args, home)
    except Dm4lError as exc:
        print(f"erro: {exc}", file=sys.stderr)
        return 1


def _run_profile_script(
    profiles_dir: Path, profile_name: str, script_rel: str, home: Path
) -> None:
    profile_dir = (profiles_dir / profile_name).resolve()
    script_path = (profile_dir / script_rel).resolve()

    if not script_path.is_file():
        print(f"aviso: script '{script_rel}' não encontrado no perfil.")
        return

    env = os.environ.copy()
    env["HOME"] = str(home)
    print(f"executando script de instalação: {script_rel} ...")
    subprocess.run(["bash", str(script_path)], cwd=str(profile_dir / "files"), env=env, check=True)


def _apply_workflow(
    profiles_dir: Path,
    name: str,
    home: Path,
    dry_run: bool = False,
    install_packages: bool = False,
    run_script: bool = False,
) -> None:
    manifest = load_manifest(profiles_dir, name)
    packages = manifest.get("packages", [])

    if packages:
        pkg_status = check_packages(packages)
        print(f"pacotes detectados ({len(packages)}): {', '.join(packages)}")
        if pkg_status["missing"]:
            print(f"pacotes ausentes no sistema: {', '.join(pkg_status['missing'])}")
            if install_packages:
                cmd = install_missing_packages(pkg_status["missing"], dry_run=dry_run)
                prefix = "[simulação] executaria:" if dry_run else "executado:"
                print(f"  {prefix} {' '.join(cmd)}")
            else:
                print("  dica: use --install-packages para instalá-los automaticamente.")
        else:
            print("  todos os pacotes necessários já estão instalados.")

    report = engine.activate(profiles_dir, name, home, dry_run=dry_run)
    if dry_run:
        print("(simulação, nada foi alterado no sistema)")
    for action in report["plan"]:
        print(f"  {action['kind']:<9} {action['target']}")
    print(
        f"perfil '{report['profile']}': "
        f"{report['linked']} link(s) criado(s), "
        f"{report['backed_up']} backup(s), "
        f"{report['unchanged']} sem mudança, "
        f"{report['removed']} removido(s) do perfil anterior"
    )

    script_rel = manifest.get("install_script")
    if script_rel:
        if dry_run:
            print(f"[simulação] perfil possui script de instalação: {script_rel}")
        elif run_script:
            _run_profile_script(profiles_dir, name, script_rel, home)
        else:
            print(
                f"aviso: este perfil possui '{script_rel}'. "
                "Use --run-script se quiser executá-lo."
            )


def _interactive_menu(profiles_dir: Path, home: Path) -> int:
    while True:
        print(f"\n=== DM4L (HOME alvo: {home}) ===")
        print("1. Listar perfis")
        print("2. Revisar mudanças de um perfil (dry-run e pacotes)")
        print("3. Instalar um perfil (com backup automático)")
        print("4. Importar dotfile do GitHub")
        print("5. Ver status atual")
        print("6. Desfazer alterações (rollback)")
        print("0. Sair")

        choice = input("Escolha uma opção: ").strip()

        if choice == "0":
            return 0
        elif choice == "1":
            names = list_profiles(profiles_dir)
            if not names:
                print("\nNenhum perfil encontrado.")
            else:
                print("\nPerfis disponíveis:")
                for name in names:
                    print(f"  - {name}")
        elif choice in ("2", "3"):
            names = list_profiles(profiles_dir)
            if not names:
                print("Nenhum perfil disponível.")
                continue
            print("Perfis disponíveis:", ", ".join(names))
            chosen = input("Digite o nome do perfil: ").strip()
            if choice == "2":
                _apply_workflow(profiles_dir, chosen, home, dry_run=True)
            else:
                inst = input("Instalar pacotes ausentes via pacman? [s/N]: ").strip().lower() == "s"
                scr = input("Executar script de instalação se houver? [s/N]: ").strip().lower() == "s"
                _apply_workflow(
                    profiles_dir, chosen, home, dry_run=False,
                    install_packages=inst, run_script=scr
                )
        elif choice == "4":
            url = input("URL do repositório Git: ").strip()
            custom_name = input("Nome do perfil (Enter para automático): ").strip() or None
            manifest = import_from_git(url, profiles_dir, custom_name)
            print(f"Perfil '{manifest['name']}' importado ({len(manifest['files'])} arquivos).")
        elif choice == "5":
            info = engine.status(home)
            print(f"Perfil ativo: {info['active_profile'] or '(nenhum)'}")
            for link in info["links"]:
                mark = "QUEBRADO" if link in info["broken"] else "ok"
                print(f"  [{mark}] {link}")
        elif choice == "6":
            res = engine.rollback(home)
            print(f"Rollback: {res['removed']} link(s) removido(s), {res['restored']} restaurado(s).")
        else:
            print("Opção inválida.")


def _dispatch(args, home: Path) -> int:
    if args.command == "list":
        if not args.details:
            names = list_profiles(args.profiles_dir)
            if not names:
                print("nenhum perfil encontrado")
            for name in names:
                print(name)
            return 0

        for prof in get_profiles_summary(args.profiles_dir):
            pkgs = ", ".join(prof.get("packages", [])) or "nenhum"
            print(f"[{prof['name']}] ({len(prof['files'])} arquivo(s)) | pacotes: {pkgs}")
            for item in prof["files"]:
                print(f"  {item['target']}  <-  {item['source']}")
        return 0

    if args.command == "status":
        info = engine.status(home)
        print(f"perfil ativo: {info['active_profile'] or '(nenhum)'}")
        for link in info["links"]:
            mark = "QUEBRADO" if link in info["broken"] else "ok"
            print(f"  [{mark}] {link}")
        return 0

    if args.command == "apply":
        _apply_workflow(
            args.profiles_dir,
            args.name,
            home,
            dry_run=args.dry_run,
            install_packages=args.install_packages,
            run_script=args.run_script,
        )
        return 0

    if args.command == "diff":
        result = engine.diff_profiles(
            args.profiles_dir, args.name_a, args.name_b, home
        )
        print(f"só em {args.name_a}: {len(result['only_a'])}")
        for t in result["only_a"]:
            print(f"  {t}")
        print(f"só em {args.name_b}: {len(result['only_b'])}")
        for t in result["only_b"]:
            print(f"  {t}")
        print(f"em comum: {len(result['common'])}")
        return 0

    if args.command == "rollback":
        result = engine.rollback(home)
        print(
            f"rollback: {result['removed']} link(s) removido(s), "
            f"{result['restored']} arquivo(s) restaurado(s)"
        )
        return 0

    if args.command == "import-git":
        manifest = import_from_git(args.url, args.profiles_dir, args.name)
        print(
            f"perfil '{manifest['name']}' importado com "
            f"{len(manifest['files'])} arquivo(s), "
            f"{len(manifest['packages'])} pacote(s) detectado(s) "
            f"e script: {manifest['install_script'] or 'nenhum'}."
        )
        return 0

    return 2