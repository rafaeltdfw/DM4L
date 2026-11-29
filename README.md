DM4L — Dotfile Manager 4 LinuxGerenciador transacional de perfis de dotfiles e instaladores de shell para Linux, escrito em Python 3 puro (sem dependências externas).O DM4L transforma a troca de configurações visuais e de terminal (ricing em Arch Linux, Hyprland, Sway, Kitty, Neovim, Bash/Zsh etc.) em uma operação previsível, auditável e reversível. Cada configuração é tratada como um perfil isolado descrito por um manifest.json, com simulação prévia (--dry-run), backup automático de arquivos conflitantes, gravação atômica de estado e restauração completa (rollback).[!NOTE]Aviso sobre o Uso de Inteligência ArtificialEste projeto foi desenvolvido como Trabalho Final da disciplina de Programação Estruturada (2026.2) do Curso de Graduação em Inteligência Artificial da Universidade Federal do Piauí (UFPI).Ferramentas de Inteligência Artificial generativa foram utilizadas como apoio durante o desenvolvimento para auxiliar na organização modular da arquitetura, revisão de tratamento de exceções, estruturação de casos de teste e revisão da documentação e redação técnica em inglês.Toda a concepção do problema, as regras de negócio, a integração dos módulos e a validação final foram conduzidas e verificadas pelo autor por meio de execução isolada no terminal (--home), testes manuais em repositórios reais e pela suíte de 24 testes automatizados (tests/test_dm4l.py).Principais FuncionalidadesPerfis declarativos em JSON: organize múltiplos setups (ex.: minimal para estudo, dev para programação) em pastas independentes dentro de profiles/.Planejamento antes da execução (--dry-run): classifica cada destino em free (livre), ours (já vinculado) ou conflict (arquivo do usuário) antes de alterar o disco.Backup automático e Rollback determinístico: arquivos reais conflitantes são movidos para ~/.local/share/dm4l/backups/<timestamp>/ e restaurados intactos ao rodar rollback. O programa nunca apaga arquivos reais do usuário — apenas links simbólicos registrados no state.json.Proteção contra Path Traversal: normalização manual de caminhos com pilha (list com append/pop) que bloqueia destinos fora do $HOME (como ~/../../etc/passwd).Gravação atômica de estado: persistência em state.json via arquivo temporário + os.replace(), evitando corrupção em interrupções abruptas.Comparação de perfis (diff): usa operações de conjuntos (- e &) para exibir destinos exclusivos e em comum entre dois perfis.Importação do GitHub (import-git): clona repositórios Git, remove o histórico .git, filtra ruídos (README.md, imagens), infere destinos (.config/, GNU Stow, XDG e dotfiles na raiz), detecta scripts (install.sh) e extrai pacotes referenciados.Auditoria estática de instaladores remotos (import-script): aceita URLs ou comandos curl -fsSL <url> | bash, baixa o script sem executar, analisa riscos (sudo, rm -rf, chsh, systemctl, pipes aninhados), detecta pacotes e arquivos tocados, e só executa com confirmação explícita (--run-script) após backup preventivo.Detecção de pacotes agnóstica à distro: verifica binários no $PATH via shutil.which(), com instalação opcional via pacman ou apt-get (--install-packages).Modo seguro para testes (--home): permite simular qualquer operação em um diretório temporário (ex.: /tmp/teste_dm4l) sem tocar no $HOME real.RequisitosSistema Operacional: Linux (POSIX com suporte a symlinks).Python: 3.10 ou superior.Dependências Python: Nenhuma (requirements.txt vazio — apenas biblioteca padrão).Opcional: git instalado apenas para usar o comando import-git.Estrutura do Projetodm4l/
├── README.md
├── requirements.txt          # Sem dependências externas
├── dm4l/
│   ├── __init__.py           # Metadados do pacote
│   ├── __main__.py           # Entrada para `python -m dm4l`
│   ├── errors.py             # Exceções próprias (Dm4lError)
│   ├── paths.py              # Pilha de normalização e confinamento ao HOME
│   ├── manifest.py           # Leitura e validação de manifest.json
│   ├── state.py              # Persistência atômica de state.json
│   ├── backup.py             # Backup por timestamp e restauração
│   ├── engine.py             # Núcleo: build_plan, classify, activate, diff, rollback
│   ├── packages.py           # Extração de pacotes e checagem via shutil.which()
│   ├── importer.py           # Importação de repositórios Git e scripts remotos
│   ├── script_auditor.py     # Download e auditoria estática de scripts shell
│   └── cli.py                # CLI (argparse) e menu interativo
├── profiles/                 # Perfis simulados (sem dados pessoais)
│   ├── minimal/
│   └── dev/
└── tests/
    ├── test_dm4l.py          # 24 testes automatizados offline
    ├── benchmark.py          # Medição de desempenho apply vs. rollback
    └── test_results.csv      # Relatório gerado pela suíte de testes
Início RápidoClone o repositório e teste primeiro em um diretório temporário para conhecer o fluxo com segurança total:git clone https://github.com/<seu-usuario>/dm4l.git
cd dm4l

# Cria um HOME simulado com um .bashrc preexistente
mkdir -p /tmp/demo_dm4l
echo "meu bashrc original" > /tmp/demo_dm4l/.bashrc

# Abre o menu interativo apontando para o HOME de teste
python -m dm4l --home /tmp/demo_dm4l
Exemplos via Linha de Comando (CLI)# 1. Listar perfis disponíveis (use --details para ver arquivos e pacotes)
python -m dm4l list
python -m dm4l list --details

# 2. Simular aplicação sem alterar o disco (--dry-run)
python -m dm4l --home /tmp/demo_dm4l apply dev --dry-run

# 3. Aplicar perfil com backup automático de arquivos conflitantes
python -m dm4l --home /tmp/demo_dm4l apply dev

# 4. Verificar perfil ativo e integridade dos links simbólicos
python -m dm4l --home /tmp/demo_dm4l status

# 5. Comparar dois perfis
python -m dm4l --home /tmp/demo_dm4l diff minimal dev

# 6. Importar dotfiles de um repositório GitHub
python -m dm4l import-git https://github.com/usuario/dotfiles.git --name meu_rice

# 7. Baixar e auditar um instalador remoto sem executá-lo
python -m dm4l import-script "curl -fsSL https://exemplo.dev/install.sh | bash" --name meu_shell

# 8. Desfazer tudo e restaurar o .bashrc original
python -m dm4l --home /tmp/demo_dm4l rollback
cat /tmp/demo_dm4l/.bashrc
Referência de Subcomandos e FlagsComando / FlagDescriçãopython -m dm4l ou menuAbre o menu interativo no terminallist [--details]Lista os perfis disponíveis (ou exibe arquivos e pacotes com --details)apply <perfil> [--dry-run]Aplica (ou simula) um perfil criando backups e symlinks--install-packages (no apply)Instala pacotes ausentes via pacman/apt-get (desativado por padrão)--run-script (no apply)Executa o install_script do perfil após backup preventivo (desativado por padrão)statusMostra o perfil ativo e identifica eventuais links quebradosdiff <perfil_a> <perfil_b>Exibe arquivos exclusivos de cada perfil e arquivos em comumrollbackRemove os links criados pelo DM4L e restaura os arquivos do backupimport-git <url> [--name <nome>]Clona um repositório Git e gera o manifest.json automaticamenteimport-script "<cmd|url>" [--name <nome>]Baixa e audita estaticamente um script remoto de instalação--home <caminho> (flag global)Redireciona todas as operações para um diretório HOME alternativo--profiles-dir <caminho> (flag global)Define uma pasta alternativa de perfisTestes Automatizados e BenchmarkOs perfis incluídos em profiles/ (minimal e dev) são dados simulados sem credenciais ou informações pessoais. Toda a suíte roda 100% offline em pastas temporárias (tempfile.mkdtemp).# Rodar os 24 testes e gerar tests/test_results.csv
python tests/test_dm4l.py

# Ou rodar via descoberta padrão do unittest
python -m unittest discover -s tests -v

# Rodar o benchmark de desempenho (5 execuções por tamanho)
python tests/benchmark.py
Resultados ObtidosSuíte de testes: 24 / 24 testes aprovados (0,057 s) cobrindo cenários normais (3), limite (5), entradas inválidas (7), ciclo completo de rollback (1) e extensões de importação/auditoria (8).Teste com repositório público real: a importação de greed-d/.dotfiles.git mapeou automaticamente 277 arquivos de configuração em um único comando.Benchmark de escalabilidade linear $O(N)$ (tests/benchmark.py):Tamanho do PerfilApply Médio (ms)Rollback Médio (ms)Ciclo Completo (ms)5 arquivos2,30,62,925 arquivos5,91,06,950 arquivos10,21,611,8100 arquivos25,93,329,2277 arquivos71,48,279,6Limitações ConhecidasLinux/POSIX apenas: depende da semântica de links simbólicos POSIX e da convenção $HOME/~/.config/ (sem suporte nativo ao Windows).Dependência do state.json: se o usuário apagar ~/.local/share/dm4l/state.json manualmente, o DM4L perde o rastreamento de posse dos links anteriores e passa a tratá-los conservadoramente como conflitos (movendo-os para backup sem apagar nada).Scripts de terceiros (--run-script): embora recebam auditoria estática e backup preventivo, alterações internas feitas por scripts Bash externos não são revertidas automaticamente pelo rollback de symlinks.
