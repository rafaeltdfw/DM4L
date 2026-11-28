"""Suíte de testes automatizados do dm4l (Dotfile Manager 4 Linux).

Cobre cenários normais, casos limite, entradas inválidas, inferência e
importação offline de repositórios Git, detecção léxica de pacotes e
execução via linha de comando / menu interativo. Todos os testes rodam
100% offline em diretórios temporários, sem modificar o sistema real.

Uso:
    python tests/test_dm4l.py
    python -m unittest discover -s tests -v
"""

import contextlib
import csv
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

_THIS_DIR = Path(__file__).resolve().parent
_CANDIDATE_ROOTS = [_THIS_DIR, _THIS_DIR.parent]
for _root in _CANDIDATE_ROOTS:
    if (_root / "dm4l").is_dir() and str(_root) not in sys.path:
        sys.path.insert(0, str(_root))
        break

from dm4l import cli
from dm4l.erro import (
    Dm4lError,
    ImportRepoError,
    ManifestError,
    ProfileNotFoundError,
)
from dm4l.importer import (
    discover_mappings,
    import_from_git,
    infer_profile_name,
    infer_target,
)
from dm4l.manifest import (
    MANIFEST_NAME,
    delete_profile,
    get_profiles_summary,
    list_profiles,
    load_manifest,
    validate_manifest,
    validate_profile_name,
)
from dm4l.pacotes import extract_packages_from_files


def _create_simulated_profiles(base_dir: Path) -> Path:
    """Cria perfis simulados isolados (minimal e dev) para testes determinísticos."""
    profiles_dir = base_dir / "profiles"

    # Perfil minimal (2 arquivos)
    min_files = profiles_dir / "minimal" / "files"
    min_files.mkdir(parents=True, exist_ok=True)
    (min_files / "bashrc").write_text(
        '# perfil minimal simulado\nexport PS1="[\\u@\\h \\W]\\$ "\n',
        encoding="utf-8",
    )
    (min_files / "kitty.conf").write_text(
        "# perfil minimal simulado\nfont_size 11.0\n",
        encoding="utf-8",
    )
    (profiles_dir / "minimal" / MANIFEST_NAME).write_text(
        json.dumps(
            {
                "name": "minimal",
                "description": "Configuração enxuta simulada para testes",
                "packages": ["kitty"],
                "files": [
                    {"source": "files/bashrc", "target": "~/.bashrc"},
                    {
                        "source": "files/kitty.conf",
                        "target": "~/.config/kitty/kitty.conf",
                    },
                ],
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    # Perfil dev (4 arquivos)
    dev_files = profiles_dir / "dev" / "files"
    dev_files.mkdir(parents=True, exist_ok=True)
    (dev_files / "bashrc").write_text(
        '# perfil dev simulado\nexport EDITOR="nvim"\n',
        encoding="utf-8",
    )
    (dev_files / "kitty.conf").write_text(
        "# perfil dev simulado\nfont_size 12.0\n",
        encoding="utf-8",
    )
    (dev_files / "gitconfig").write_text(
        "[user]\n    name = Usuario Simulado\n    email = teste@exemplo.local\n",
        encoding="utf-8",
    )
    (dev_files / "init.vim").write_text(
        '" perfil dev simulado\nset number\n',
        encoding="utf-8",
    )
    (profiles_dir / "dev" / MANIFEST_NAME).write_text(
        json.dumps(
            {
                "name": "dev",
                "description": "Ambiente de desenvolvimento simulado para testes",
                "packages": ["kitty", "nvim", "waybar"],
                "files": [
                    {"source": "files/bashrc", "target": "~/.bashrc"},
                    {
                        "source": "files/kitty.conf",
                        "target": "~/.config/kitty/kitty.conf",
                    },
                    {"source": "files/gitconfig", "target": "~/.gitconfig"},
                    {
                        "source": "files/init.vim",
                        "target": "~/.config/nvim/init.vim",
                    },
                ],
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    return profiles_dir


def _init_local_git_repo(repo_dir: Path, files: dict[str, str] | None = None) -> Path:
    """Inicializa um repositório Git local temporário para testes 100% offline."""
    repo_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init"], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(
        ["git", "config", "user.name", "Teste DM4L"],
        cwd=repo_dir,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "config", "user.email", "teste@exemplo.local"],
        cwd=repo_dir,
        check=True,
        capture_output=True,
    )

    if files:
        for rel_path, content in files.items():
            full = repo_dir / rel_path
            full.parent.mkdir(parents=True, exist_ok=True)
            full.write_text(content, encoding="utf-8")
        subprocess.run(["git", "add", "."], cwd=repo_dir, check=True, capture_output=True)
        subprocess.run(
            ["git", "commit", "-m", "commit inicial simulado"],
            cwd=repo_dir,
            check=True,
            capture_output=True,
        )
    else:
        subprocess.run(
            ["git", "commit", "--allow-empty", "-m", "repositorio vazio"],
            cwd=repo_dir,
            check=True,
            capture_output=True,
        )
    return repo_dir


class BaseCase(unittest.TestCase):
    """Classe base que isola cada teste em uma pasta temporária de perfis."""

    def setUp(self):
        self.tmp_root = Path(tempfile.mkdtemp(prefix="dm4l_test_"))
        self.profiles = _create_simulated_profiles(self.tmp_root)

    def tearDown(self):
        shutil.rmtree(self.tmp_root, ignore_errors=True)


class TestManifestNormal(BaseCase):
    """Cenários normais de listagem, leitura, resumo e exclusão de perfis."""

    def test_list_profiles_returns_sorted_names(self):
        names = list_profiles(self.profiles)
        self.assertEqual(names, ["dev", "minimal"])

    def test_load_manifest_returns_valid_data(self):
        data = load_manifest(self.profiles, "dev")
        self.assertEqual(data["name"], "dev")
        self.assertEqual(len(data["files"]), 4)
        self.assertEqual(data["packages"], ["kitty", "nvim", "waybar"])

    def test_get_profiles_summary_loads_all_profiles(self):
        summaries = get_profiles_summary(self.profiles)
        self.assertEqual([p["name"] for p in summaries], ["dev", "minimal"])
        self.assertEqual(len(summaries[0]["files"]), 4)
        self.assertEqual(len(summaries[1]["files"]), 2)

    def test_delete_profile_removes_directory(self):
        delete_profile(self.profiles, "minimal")
        self.assertFalse((self.profiles / "minimal").exists())
        self.assertEqual(list_profiles(self.profiles), ["dev"])


class TestManifestLimit(BaseCase):
    """Casos limite no gerenciamento de diretórios e nomes de perfis."""

    def test_list_profiles_missing_directory_returns_empty(self):
        missing_dir = self.tmp_root / "nao_existe"
        self.assertEqual(list_profiles(missing_dir), [])

    def test_list_profiles_ignores_folders_without_manifest(self):
        (self.profiles / "pasta_sem_manifesto").mkdir()
        (self.profiles / "arquivo_solto.txt").write_text("ignorar", encoding="utf-8")
        self.assertEqual(list_profiles(self.profiles), ["dev", "minimal"])

    def test_validate_profile_name_trims_whitespace(self):
        self.assertEqual(validate_profile_name("  rice-minimal  "), "rice-minimal")

    def test_get_profiles_summary_empty_directory(self):
        empty_dir = self.tmp_root / "vazio"
        empty_dir.mkdir()
        self.assertEqual(get_profiles_summary(empty_dir), [])


class TestManifestInvalid(BaseCase):
    """Entradas inválidas e proteção contra manifestos ou nomes incorretos."""

    def test_load_unknown_profile_raises_not_found(self):
        with self.assertRaises(ProfileNotFoundError):
            load_manifest(self.profiles, "inexistente")

    def test_delete_unknown_profile_raises_not_found(self):
        with self.assertRaises(ProfileNotFoundError):
            delete_profile(self.profiles, "inexistente")

    def test_invalid_profile_names_rejected(self):
        for bad_name in ("", "   ", "a/b", "a\\b", ".", ".."):
            with self.subTest(name=bad_name):
                with self.assertRaises(ManifestError):
                    validate_profile_name(bad_name)

    def test_malformed_json_manifest_rejected(self):
        bad = self.profiles / "broken"
        bad.mkdir()
        (bad / MANIFEST_NAME).write_text("{json invalido", encoding="utf-8")
        with self.assertRaises(ManifestError):
            load_manifest(self.profiles, "broken")

    def test_missing_required_fields_rejected(self):
        bad_dir = self.profiles / "incompleto"
        bad_dir.mkdir()
        with self.assertRaises(ManifestError):
            validate_manifest({"name": "incompleto"}, bad_dir)
        with self.assertRaises(ManifestError):
            validate_manifest({"name": "incompleto", "files": []}, bad_dir)
        with self.assertRaises(ManifestError):
            validate_manifest(["nao-eh-objeto"], bad_dir)

    def test_missing_source_file_rejected(self):
        bad = self.profiles / "missing_src"
        bad.mkdir()
        (bad / MANIFEST_NAME).write_text(
            json.dumps(
                {
                    "name": "missing_src",
                    "files": [{"source": "files/nao_existe", "target": "~/.bashrc"}],
                }
            ),
            encoding="utf-8",
        )
        with self.assertRaises(ManifestError):
            load_manifest(self.profiles, "missing_src")

    def test_duplicate_target_rejected(self):
        bad = self.profiles / "dup"
        (bad / "files").mkdir(parents=True)
        (bad / "files" / "a").write_text("a", encoding="utf-8")
        (bad / "files" / "b").write_text("b", encoding="utf-8")
        (bad / MANIFEST_NAME).write_text(
            json.dumps(
                {
                    "name": "dup",
                    "files": [
                        {"source": "files/a", "target": "~/.bashrc"},
                        {"source": "files/b", "target": "~/.bashrc"},
                    ],
                }
            ),
            encoding="utf-8",
        )
        with self.assertRaises(ManifestError):
            load_manifest(self.profiles, "dup")


class TestImporter(BaseCase):
    """Testes offline de inferência de caminhos, nomes e importação via Git local."""

    def test_infer_profile_name_variants(self):
        self.assertEqual(
            infer_profile_name("https://github.com/greed-d/.dotfiles.git"),
            "greed-d-dotfiles",
        )
        self.assertEqual(
            infer_profile_name("git@github.com:usuario/rice.git"),
            "rice",
        )
        self.assertEqual(
            infer_profile_name("https://github.com/User.Name/My Rice!.git"),
            "user-name-my-rice",
        )

    def test_infer_profile_name_invalid_url_rejected(self):
        for bad_url in ("///", ".git", "..."):
            with self.subTest(url=bad_url):
                with self.assertRaises(ImportRepoError):
                    infer_profile_name(bad_url)

    def test_infer_target_all_conventions(self):
        self.assertEqual(
            infer_target((".config", "hypr", "hyprland.conf")),
            "~/.config/hypr/hyprland.conf",
        )
        self.assertEqual(
            infer_target(("config", "kitty", "kitty.conf")),
            "~/.config/kitty/kitty.conf",
        )
        self.assertEqual(infer_target(("zsh", ".zshrc")), "~/.zshrc")
        self.assertEqual(
            infer_target(("hypr", "hyprland.conf")),
            "~/.config/hypr/hyprland.conf",
        )
        self.assertEqual(infer_target(("bashrc",)), "~/.bashrc")
        self.assertEqual(infer_target(("scripts", "run.sh")), "~/scripts/run.sh")

    def test_discover_mappings_deduplicates_and_ignores_symlinks(self):
        files_dir = self.tmp_root / "repo_files"
        (files_dir / ".config" / "kitty").mkdir(parents=True)
        (files_dir / "config" / "kitty").mkdir(parents=True)
        real_cfg = files_dir / ".config" / "kitty" / "kitty.conf"
        real_cfg.write_text("font_size 11\n", encoding="utf-8")
        (files_dir / "config" / "kitty" / "kitty.conf").write_text(
            "font_size 12\n", encoding="utf-8"
        )
        (files_dir / "link_cfg").symlink_to(real_cfg)

        mappings = discover_mappings(files_dir)
        self.assertEqual(len(mappings), 1)
        self.assertEqual(mappings[0]["source"], "files/.config/kitty/kitty.conf")
        self.assertEqual(mappings[0]["target"], "~/.config/kitty/kitty.conf")

    def test_import_from_local_git_repo_success(self):
        if shutil.which("git") is None:
            self.skipTest("comando 'git' não está disponível no ambiente")

        repo = _init_local_git_repo(
            self.tmp_root / "repo_rice",
            {
                "hypr/hyprland.conf": "exec-once = waybar &\nexec-once = dunst\n",
                "kitty/kitty.conf": "font_size 11.5\n",
                "bashrc": 'export EDITOR="nvim"\n',
            },
        )
        manifest = import_from_git(str(repo), self.profiles, name="meu-rice")
        self.assertEqual(manifest["name"], "meu-rice")
        self.assertEqual(len(manifest["files"]), 3)
        self.assertEqual(manifest["packages"], ["dunst", "kitty", "nvim", "waybar"])
        self.assertTrue((self.profiles / "meu-rice" / MANIFEST_NAME).is_file())
        self.assertFalse((self.profiles / "meu-rice" / "files" / ".git").exists())

    def test_import_duplicate_profile_rejected(self):
        if shutil.which("git") is None:
            self.skipTest("comando 'git' não está disponível no ambiente")

        repo = _init_local_git_repo(
            self.tmp_root / "repo_dup", {"bashrc": "echo oi\n"}
        )
        with self.assertRaises(ImportRepoError):
            import_from_git(str(repo), self.profiles, name="minimal")
        # Perfil original permanece intacto
        self.assertEqual(len(load_manifest(self.profiles, "minimal")["files"]), 2)

    def test_import_failed_or_empty_repo_cleans_up(self):
        if shutil.which("git") is None:
            self.skipTest("comando 'git' não está disponível no ambiente")

        # 1) Repositório inexistente falha e não deixa pasta residual
        with self.assertRaises(ImportRepoError):
            import_from_git(
                str(self.tmp_root / "repo_inexistente"),
                self.profiles,
                name="falha-clone",
            )
        self.assertFalse((self.profiles / "falha-clone").exists())

        # 2) Repositório Git vazio falha e remove a pasta criada
        empty_repo = _init_local_git_repo(self.tmp_root / "repo_vazio", files=None)
        with self.assertRaises(ImportRepoError):
            import_from_git(str(empty_repo), self.profiles, name="repo-vazio")
        self.assertFalse((self.profiles / "repo-vazio").exists())


class TestPacotes(BaseCase):
    """Testes da detecção léxica de ferramentas e pacotes em dotfiles."""

    def test_extract_packages_from_config_path_and_content(self):
        files_dir = self.tmp_root / "pkg_files"
        files_dir.mkdir()
        (files_dir / "kitty.conf").write_text("font_size 11.0\n", encoding="utf-8")
        (files_dir / "hyprland.conf").write_text(
            "exec-once = waybar &\n"
            "exec-once = dunst\n"
            "exec = nm_applet\n"
            "bind = SUPER, D, exec, rofi -show drun\n",
            encoding="utf-8",
        )
        (files_dir / "bashrc").write_text('export EDITOR="nvim"\n', encoding="utf-8")

        mappings = [
            {"source": "files/kitty.conf", "target": "~/.config/kitty/kitty.conf"},
            {"source": "files/hyprland.conf", "target": "~/.config/hypr/hyprland.conf"},
            {"source": "files/bashrc", "target": "~/.bashrc"},
        ]
        pkgs = extract_packages_from_files(files_dir, mappings)
        self.assertEqual(pkgs, ["dunst", "kitty", "nm_applet", "nvim", "rofi", "waybar"])

    def test_extract_packages_ignores_comments_and_duplicates(self):
        files_dir = self.tmp_root / "pkg_comments"
        files_dir.mkdir()
        (files_dir / "bashrc").write_text(
            "# kitty rofi polybar\n"
            "// dunst waybar\n"
            "; alacritty\n"
            'export EDITOR="nvim"\n'
            'alias v="nvim"\n',
            encoding="utf-8",
        )
        mappings = [{"source": "files/bashrc", "target": "~/.bashrc"}]
        self.assertEqual(extract_packages_from_files(files_dir, mappings), ["nvim"])

    def test_extract_packages_skips_missing_files(self):
        files_dir = self.tmp_root / "pkg_missing"
        files_dir.mkdir()
        mappings = [{"source": "files/nao_existe.conf", "target": "~/.config/kitty/kitty.conf"}]
        self.assertEqual(extract_packages_from_files(files_dir, mappings), [])


class TestCLI(BaseCase):
    """Testes da interface de linha de comando (subcomandos e menu interativo)."""

    def test_cli_list_details_and_delete(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code_list = cli.main(["--profiles-dir", str(self.profiles), "list"])
            code_det = cli.main(["--profiles-dir", str(self.profiles), "list", "-d"])
            code_del = cli.main(
                ["--profiles-dir", str(self.profiles), "delete", "minimal"]
            )

        output = out.getvalue()
        self.assertEqual((code_list, code_det, code_del), (0, 0, 0))
        self.assertIn("[dev] (4 arquivo(s)) | pacotes: kitty, nvim, waybar", output)
        self.assertIn("perfil 'minimal' removido", output)
        self.assertEqual(list_profiles(self.profiles), ["dev"])

    def test_cli_error_returns_nonzero_exit_code(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = cli.main(
                ["--profiles-dir", str(self.profiles), "delete", "inexistente"]
            )
        self.assertEqual(code, 1)
        self.assertIn("erro: perfil 'inexistente' não encontrado", err.getvalue())
        self.assertTrue(issubclass(ProfileNotFoundError, Dm4lError))

    def test_cli_interactive_menu_flow(self):
        out = io.StringIO()
        inputs = ["1", "2", "9", "4", "minimal", "0"]
        with patch("builtins.input", side_effect=inputs):
            with contextlib.redirect_stdout(out):
                code = cli.main(["--profiles-dir", str(self.profiles), "menu"])

        output = out.getvalue()
        self.assertEqual(code, 0)
        self.assertIn("Opção inválida.", output)
        self.assertIn("Perfil 'minimal' removido.", output)
        self.assertEqual(list_profiles(self.profiles), ["dev"])


TEST_CATALOG = {
    "test_list_profiles_returns_sorted_names": (
        "Normal",
        "Diretório com perfis minimal e dev",
        "Lista ordenada ['dev', 'minimal']",
    ),
    "test_load_manifest_returns_valid_data": (
        "Normal",
        "Leitura do manifesto do perfil dev",
        "Manifesto válido com 4 arquivos e 3 pacotes",
    ),
    "test_get_profiles_summary_loads_all_profiles": (
        "Normal",
        "Resumo consolidado da pasta de perfis",
        "2 manifestos carregados em ordem alfabética",
    ),
    "test_delete_profile_removes_directory": (
        "Normal",
        "Exclusão do perfil minimal",
        "Pasta minimal removida e apenas dev restante",
    ),
    "test_list_profiles_missing_directory_returns_empty": (
        "Limite",
        "Diretório de perfis inexistente",
        "Retorna lista vazia [] sem erro",
    ),
    "test_list_profiles_ignores_folders_without_manifest": (
        "Limite",
        "Subpasta sem manifest.json e arquivo solto",
        "Itens inválidos ignorados na listagem",
    ),
    "test_validate_profile_name_trims_whitespace": (
        "Limite",
        "Nome com espaços laterais '  rice-minimal  '",
        "Normalizado para 'rice-minimal'",
    ),
    "test_get_profiles_summary_empty_directory": (
        "Limite",
        "Pasta de perfis vazia",
        "Retorna lista vazia []",
    ),
    "test_load_unknown_profile_raises_not_found": (
        "Inválido",
        "Carregar perfil 'inexistente'",
        "ProfileNotFoundError disparada",
    ),
    "test_delete_unknown_profile_raises_not_found": (
        "Inválido",
        "Excluir perfil 'inexistente'",
        "ProfileNotFoundError disparada",
    ),
    "test_invalid_profile_names_rejected": (
        "Inválido",
        "Nomes vazio, espaços, '/', '\\\\', '.' e '..'",
        "ManifestError disparada para todos os casos",
    ),
    "test_malformed_json_manifest_rejected": (
        "Inválido",
        "manifest.json com JSON malformado",
        "ManifestError disparada",
    ),
    "test_missing_required_fields_rejected": (
        "Inválido",
        "Manifesto sem 'files', 'files' vazio ou tipo não-dict",
        "ManifestError disparada",
    ),
    "test_missing_source_file_rejected": (
        "Inválido",
        "Manifesto apontando para origem inexistente",
        "ManifestError disparada",
    ),
    "test_duplicate_target_rejected": (
        "Inválido",
        "Duas origens mapeadas para ~/.bashrc",
        "ManifestError disparada via verificação por set",
    ),
    "test_infer_profile_name_variants": (
        "Importer",
        "URL GitHub .git, URL SSH e caracteres especiais",
        "Nomes sanitizados corretamente",
    ),
    "test_infer_profile_name_invalid_url_rejected": (
        "Importer",
        "Entradas '///', '.git' e '...'",
        "ImportRepoError disparada",
    ),
    "test_infer_target_all_conventions": (
        "Importer",
        "Caminhos .config, config, Stow, XDG, raiz e genérico",
        "Todos os destinos inferidos segundo as 5 regras",
    ),
    "test_discover_mappings_deduplicates_and_ignores_symlinks": (
        "Importer",
        "Destinos colidentes (.config e config) + symlink",
        "1 mapeamento único mantido e symlink ignorado",
    ),
    "test_import_from_local_git_repo_success": (
        "Importer",
        "Repositório Git local com hypr, kitty e bashrc",
        "Perfil importado, .git removido e 4 pacotes detectados",
    ),
    "test_import_duplicate_profile_rejected": (
        "Importer",
        "Importação usando nome de perfil já existente ('minimal')",
        "ImportRepoError disparada e perfil original preservado",
    ),
    "test_import_failed_or_empty_repo_cleans_up": (
        "Importer",
        "Repositório inexistente e repositório Git vazio",
        "ImportRepoError disparada sem deixar pastas residuais",
    ),
    "test_extract_packages_from_config_path_and_content": (
        "Pacotes",
        "Arquivos kitty.conf, hyprland.conf e bashrc",
        "6 ferramentas detectadas e ordenadas alfabeticamente",
    ),
    "test_extract_packages_ignores_comments_and_duplicates": (
        "Pacotes",
        "Linhas comentadas (#, //, ;) e referências repetidas",
        "Comentários ignorados e lista sem duplicatas",
    ),
    "test_extract_packages_skips_missing_files": (
        "Pacotes",
        "Mapeamento para arquivo ausente no disco",
        "Retorna lista vazia [] sem interromper execução",
    ),
    "test_cli_list_details_and_delete": (
        "CLI",
        "Subcomandos list, list -d e delete minimal",
        "Código de saída 0 e saída formatada corretamente",
    ),
    "test_cli_error_returns_nonzero_exit_code": (
        "CLI",
        "Subcomando delete inexistente",
        "Código de saída 1 e mensagem de erro em stderr",
    ),
    "test_cli_interactive_menu_flow": (
        "CLI",
        "Sequência interativa 1 -> 2 -> 9 -> 4 (minimal) -> 0",
        "Menu trata opção inválida, exclui minimal e encerra com 0",
    ),
}


def run_suite_and_export_report(report_path: Path | None = None) -> bool:
    """Executa todos os testes e grava um CSV com entrada, esperado, obtido e conclusão."""
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromModule(sys.modules[__name__])
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    failed_ids = {t._testMethodName: msg for t, msg in result.failures}
    error_ids = {t._testMethodName: msg for t, msg in result.errors}
    skipped_ids = {t._testMethodName: reason for t, reason in result.skipped}

    out_path = report_path or (_THIS_DIR / "test_results.csv")
    with open(out_path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(
            [
                "Categoria",
                "Caso de Teste",
                "Entrada",
                "Resultado Esperado",
                "Resultado Obtido",
                "Conclusão",
            ]
        )
        for test_name, (cat, inp, expected) in TEST_CATALOG.items():
            if test_name in failed_ids:
                obtained = f"FALHA: {failed_ids[test_name].splitlines()[-1]}"
                conclusion = "Reprovado (FAIL)"
            elif test_name in error_ids:
                obtained = f"ERRO: {error_ids[test_name].splitlines()[-1]}"
                conclusion = "Erro (ERROR)"
            elif test_name in skipped_ids:
                obtained = f"IGNORADO: {skipped_ids[test_name]}"
                conclusion = "Ignorado (SKIP)"
            else:
                obtained = expected
                conclusion = "Aprovado (PASS)"
            writer.writerow([cat, test_name, inp, expected, obtained, conclusion])

    print(f"\nRelatório de evidências salvo em: {out_path}")
    return result.wasSuccessful()


if __name__ == "__main__":
    ok = run_suite_and_export_report()
    sys.exit(0 if ok else 1)