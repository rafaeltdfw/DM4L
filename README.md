DM4L — Dotfile Manager 4 Linux

Gerenciador modular de perfis de dotfiles (personalizações/rices para Linux) desenvolvido em Python 3 utilizando apenas a biblioteca padrão.

Projeto final da disciplina de Programação Estruturada (Semestre 2026.2) do curso de Graduação em Inteligência Artificial da Universidade Federal do Piauí (UFPI).

Sobre o Projeto

Personalizar ambientes Linux envolve organizar dezenas de arquivos de configuração (como ~/.bashrc, ~/.gitconfig, ~/.config/kitty/kitty.conf e ~/.config/hypr/hyprland.conf) espalhados pelo sistema. Ao coletar diferentes rices de repositórios públicos no GitHub, cada projeto segue uma organização própria de pastas e raramente informa de maneira estruturada quais ferramentas do sistema são necessárias.

O DM4L resolve esse problema funcionando como um organizador local de perfis: ele importa repositórios Git para pastas isoladas, infere automaticamente os caminhos de destino no padrão Linux/XDG, detecta de forma estática os pacotes referenciados nos arquivos e valida toda a estrutura em um arquivo manifest.json.

Escopo desta entrega: Por decisão de projeto, o DM4L não modifica o diretório $HOME real do usuário, não cria links simbólicos no sistema e não instala pacotes automaticamente. Todo o gerenciamento ocorre de forma segura dentro da pasta de perfis (./profiles por padrão).

Funcionalidades

Importação via Git (import-git): realiza clone raso (--depth 1), remove os metadados .git, mapeia os arquivos encontrados e gera um manifest.json validado. Em caso de falha no clone ou repositório vazio, remove automaticamente a pasta parcial.

Inferência automática de destinos: reconhece cinco padrões comuns de repositórios de dotfiles (.config/ ou config/, estilo GNU Stow, 21 pastas de aplicativos XDG, 10 dotfiles raiz sem ponto inicial e fallback em ~/), deduplicando destinos repetidos e ignorando symlinks internos.

Detecção estática de pacotes: analisa os caminhos de destino e o conteúdo dos arquivos (ignorando comentários com #, // e ;) para identificar ferramentas Linux conhecidas (hyprland, waybar, kitty, nvim, rofi, dunst, entre outras) e comandos em diretivas exec / exec-once.

Validação de perfis e manifestos: impede nomes inválidos ou tentativas de path traversal (., .., /, \), valida a sintaxe JSON, verifica a existência física de todos os arquivos de origem e rejeita destinos duplicados.

Duas formas de uso: subcomandos diretos via linha de comando (argparse) ou menu interativo no terminal.

Estrutura do Repositório

.
├── dm4l/
│   ├── __init__.py      # Versão do pacote (0.3.0)
│   ├── __main__.py      # Ponto de entrada para `python -m dm4l`
│   ├── cli.py           # Parser de subcomandos e menu interativo
│   ├── erro.py          # Hierarquia de exceções próprias (Dm4lError)
│   ├── importer.py      # Clone Git, inferência de nomes/destinos e criação do perfil
│   ├── manifest.py      # Listagem, carregamento, validação e exclusão de perfis
│   └── pacotes.py       # Detecção léxica estática de ferramentas/pacotes
├── tests/
│   ├── test_dm4l.py     # Suíte com 22 testes automatizados 100% offline
│   └── test_results.csv # Evidências geradas automaticamente pela suíte de testes
├── profiles/            # Pasta padrão onde os perfis locais são armazenados
└── README.md


Requisitos

Python 3.10 ou superior (não requer nenhuma biblioteca externa; utiliza apenas a biblioteca padrão).

Git instalado no sistema (PATH), necessário apenas ao executar o comando import-git.

Como Executar

A partir da raiz do projeto, execute o pacote como módulo Python:

Menu interativo

python -m dm4l
# ou explicitamente:
python -m dm4l menu


O menu oferece as seguintes opções:

Listar perfis

Ver detalhes dos perfis (arquivos mapeados e pacotes detectados)

Importar dotfile do Git

Excluir perfil

Sair

Subcomandos CLI

# Listar nomes dos perfis disponíveis
python -m dm4l list

# Listar perfis com arquivos mapeados e pacotes detectados
python -m dm4l list --details
# ou: python -m dm4l list -d

# Importar um repositório Git como novo perfil (nome automático ou personalizado)
python -m dm4l import-git https://github.com/usuario/dotfiles.git
python -m dm4l import-git https://github.com/usuario/dotfiles.git --name meu-rice

# Excluir um perfil salvo
python -m dm4l delete meu-rice

# Usar uma pasta de perfis diferente de ./profiles
python -m dm4l --profiles-dir ./meus_perfis list


Formato do manifest.json

Cada perfil fica isolado em profiles/<nome>/ com seus arquivos dentro de files/ e um manifesto validado no seguinte formato:

{
  "name": "dev",
  "description": "Ambiente de desenvolvimento simulado para testes",
  "packages": ["kitty", "nvim", "waybar"],
  "files": [
    {"source": "files/bashrc", "target": "~/.bashrc"},
    {"source": "files/kitty.conf", "target": "~/.config/kitty/kitty.conf"},
    {"source": "files/gitconfig", "target": "~/.gitconfig"},
    {"source": "files/init.vim", "target": "~/.config/nvim/init.vim"}
  ]
}


Testes Automatizados

O projeto conta com uma suíte de 22 testes unitários automatizados e 100% offline em tests/test_dm4l.py, utilizando diretórios temporários (tempfile), perfis simulados anonimizados (minimal e dev) e simulação local de chamadas Git (unittest.mock).

Categorias cobertas:

Normal (4 testes): listagem ordenada, leitura/resumo de manifestos, exclusão isolada e subcomandos CLI.

Limite (4 testes): pastas ausentes/vazias, itens sem manifesto ignorados, remoção de espaços em nomes e deduplicação de destinos/symlinks.

Inválido (6 testes): perfis inexistentes, nomes com path traversal, JSON malformado, campos obrigatórios ausentes, arquivos de origem inexistentes, destinos duplicados e código de saída 1 na CLI.

Importer (6 testes): inferência de nomes e 7 padrões de destino, importação completa simulada, bloqueio de duplicatas, limpeza automática em falhas e ausência do binário git.

Pacotes e Menu (2 testes): extração léxica ignorando comentários (#, //, ;) e fluxo completo do menu interativo com recuperação de erros.

Para rodar os testes e gerar/atualizar o relatório de evidências em tests/test_results.csv:

python tests/test_dm4l.py


Ou via unittest:

python -m unittest discover -s tests -v


Limitações Conhecidas

Não aplica os arquivos ao $HOME real nem executa instalação de pacotes do sistema operacional (fora do escopo desta entrega).

Na importação via Git, arquivos auxiliares do repositório (como README.md) também são incluídos no mapeamento padrão (~/README.md) por ainda não haver filtro de exclusão de documentação/imagens.

A detecção de pacotes baseia-se em um conjunto fixo de 28 ferramentas comuns e em comandos de exec / exec-once, sem consultar o gerenciador de pacotes da distribuição.

Aviso sobre o Uso de Inteligência Artificial

Em conformidade com as diretrizes de autoria e transparência da disciplina de Programação Estruturada, informo que ferramentas de Inteligência Artificial generativa foram utilizadas como apoio durante o desenvolvimento deste projeto nas seguintes frentes:

Apoio na organização modular do código e revisão de casos de borda no tratamento de erros;

Adaptação e ampliação da suíte de testes unitários offline (tests/test_dm4l.py);

Revisão da escrita acadêmica em inglês do resumo expandido no padrão SBC e elaboração inicial deste README.md.

A concepção do problema, a delimitação do escopo, as decisões de arquitetura, a integração final do código e a verificação de todos os resultados foram realizadas e validadas pelo autor por meio de revisão manual, execução local da CLI e aprovação integral na suíte de testes automatizados.

Autor

Rafael Carvalho dos Santos

Curso de Graduação em Inteligência Artificial — Universidade Federal do Piauí (UFPI)

Contato: rafael.dos.rd@ufpi.edu.br
