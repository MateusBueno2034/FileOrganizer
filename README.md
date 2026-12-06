# FileOrganizer

Aplicação desktop e CLI para organizar arquivos locais por categoria, extensão ou data de modificação. A análise mostra o que será movimentado e o histórico permite restaurar arquivos que ainda estejam íntegros e tenham o caminho original disponível.

## Demonstração

![Prévia da organização de arquivos fictícios no FileOrganizer](docs/screenshot.webp)

A captura mostra um conflito resolvido na prévia com o destino `Documentos\leitura (1).pdf`.

## Funcionalidades

- Análise de quantidade, tamanho, categorias e arquivos sem regra.
- Organização por categoria, extensão ou ano e mês da última modificação. Subpastas são opcionais.
- Prévia com destino, categoria, tamanho e situação. Arquivos específicos podem ser excluídos da seleção.
- Política de conflitos configurável para ignorar, renomear com um sufixo incremental ou perguntar.
- Categorias e extensões personalizáveis. Arquivos sem regra entram em **Outros** no modo categoria.
- Histórico local com itens movimentados, ignorados e falhas. Restauração individual por arquivo dentro de cada operação.
- Relatório com totais, categorias criadas e duração. A exportação CSV inclui os indicadores da operação, sem caminhos ou nomes de arquivos.
- Interface gráfica em português com temas escuro e claro.

## Executável para Windows x64

Pré-requisito: [Microsoft Visual C++ Redistributable v14 x64 oficial](https://learn.microsoft.com/pt-br/cpp/windows/latest-supported-vc-redist/).

1. No repositório do FileOrganizer, abra **Releases → v0.1.0 → Assets** e baixe `FileOrganizer-0.1.0-windows-x64.zip`. O arquivo `.zip.sha256` correspondente permite conferir a integridade do download.
2. Extraia todo o ZIP para uma pasta de sua escolha.
3. Abra a pasta `FileOrganizer` e dê dois cliques em `FileOrganizer.exe`. O pacote inclui Python, Tcl/Tk e os recursos do CustomTkinter. Mantenha `_internal` ao lado do executável.
4. Para criar um atalho sem privilégios administrativos, clique com o botão direito no executável e selecione **Enviar para > Área de trabalho (criar atalho)**. No Windows 11, abra **Mostrar mais opções** para acessar esse menu.

O executável abre diretamente na interface gráfica e está sem assinatura digital.

## Pré-requisitos e instalação pelo código-fonte

Python 3.11 ou superior, Tk para a interface gráfica e um volume com suporte a links físicos. A instalação foi validada no Windows com Python 3.14 e CustomTkinter 5.2.2.

No PowerShell, a partir da pasta do projeto:

```powershell
py -m venv .venv
.\.venv\Scripts\python -m pip install .
.\.venv\Scripts\python -m fileorganizer gui
```

Em ambientes onde o comando é `python` ou `python3`, use-o para criar o ambiente virtual. Em Linux e macOS, o interpretador do ambiente fica em `.venv/bin/python`. A CLI usa a biblioteca padrão durante a execução. O pacote instala CustomTkinter para disponibilizar também a interface gráfica.

## Compilação do executável

Use Windows x64 com a distribuição oficial do CPython **3.14.10 x64**, correspondente aos avisos dos componentes nativos. Na raiz do projeto, execute no PowerShell:

```powershell
py -3.14 -m venv .venv-build
.\.venv-build\Scripts\python -m pip install -r scripts/windows-build-requirements.txt
.\.venv-build\Scripts\python scripts/build_windows.py
```

O build gera `dist/FileOrganizer/FileOrganizer.exe` com suas dependências na mesma pasta. A configuração `onedir` do PyInstaller permite que o programa abra sem extrair os componentes a cada execução. Os anexos da Release são `dist/FileOrganizer-<versão>-windows-x64.zip` e o arquivo `.zip.sha256` correspondente. A versão vem do `pyproject.toml` e as versões das dependências do build estão fixadas. O pacote usa a implementação nativa do SHA-256 do CPython e dispensa o OpenSSL.

## Interface gráfica

1. Em **Visão geral**, selecione a pasta, escolha o modo e clique em **Analisar pasta**. Volte a essa área para consultar as estatísticas e os arquivos sem regra.
2. Em **Organização**, revise os destinos. Selecione linhas com Ctrl ou Shift e use **Alternar inclusão** para excluir ou reincluir arquivos.
3. Clique em **Organizar arquivos** e confirme a execução. Use **Exportar CSV** para salvar o resumo após a conclusão.
4. Em **Histórico**, selecione a operação para consultar detalhes ou desfazê-la.
5. Em **Configurações**, edite as categorias, a política de conflitos e o tema.

## Linha de comando

Execute com o Python do ambiente virtual. O pacote também instala o comando `fileorganizer`.

```text
python -m fileorganizer --help
python -m fileorganizer scan "CAMINHO"
python -m fileorganizer organize "CAMINHO" --mode category --dry-run
python -m fileorganizer organize "CAMINHO" --mode extension --recursive --exclude "manter.txt"
python -m fileorganizer organize "CAMINHO" --mode date --conflict ask --apply --csv "relatorio.csv"
python -m fileorganizer history
python -m fileorganizer undo IDENTIFICADOR
```

O comando `organize` mostra a prévia por padrão. `--apply` autoriza a movimentação. `undo` pede confirmação, que também pode ser fornecida com `--apply`. Os códigos de saída são 0 para conclusão sem erros, 1 para falhas operacionais e 2 para argumentos inválidos. Conflitos ignorados aparecem no relatório.

## Estrutura e decisões técnicas

| Caminho | Responsabilidade |
| --- | --- |
| `fileorganizer/cli.py` | Argumentos, prévia textual e autorização |
| `fileorganizer/gui/` | Interface CustomTkinter e comunicação com tarefas em segundo plano |
| `fileorganizer/rules.py` e `planner.py` | Validação de regras, análise e prévia |
| `fileorganizer/paths.py` | Validação de caminhos, integridade e movimentação sem sobrescrita |
| `fileorganizer/operations.py` e `storage.py` | Execução da prévia, restauração, relatórios e persistência JSON |
| `tests/` | Testes pytest com pastas temporárias |
| `docs/screenshot.webp` | Captura da aplicação com arquivos fictícios |

A GUI e a CLI usam o mesmo plano de movimentação. O executor verifica novamente os caminhos e a identidade da origem antes de agir. A criação exclusiva do destino protege o arquivo existente se o nome for ocupado após a prévia. O histórico grava a intenção antes de cada movimentação e o resultado depois. A próxima operação de escrita verifica eventuais registros pendentes. A restauração confere identidade, metadados e SHA-256 antes de tentar devolver cada arquivo à origem.

## Segurança e limitações

- A movimentação cria um link físico no destino e remove o nome anterior somente após verificar a origem e o destino. O volume precisa suportar links físicos. Movimentações entre volumes, arquivos bloqueados e destinos indisponíveis podem gerar falhas por arquivo.
- Links simbólicos, junctions e outras entradas de redirecionamento são ignorados ou rejeitados. Raízes de volumes, pasta pessoal inteira, diretórios críticos conhecidos e dados do aplicativo são protegidos.
- Uma interrupção entre a criação do link e a remoção do nome anterior pode deixar ambos os caminhos presentes. O histórico pede conferência manual nesse caso. Pastas criadas permanecem após a restauração.
- Evite alterações externas simultâneas na árvore selecionada. A validação de caminhos e o bloqueio entre instâncias do programa não substituem acesso exclusivo ao sistema de arquivos.
- Configurações e histórico ficam em `%LOCALAPPDATA%\FileOrganizer` no Windows ou em `$XDG_DATA_HOME/FileOrganizer` no Linux e macOS, com `~/.local/share/FileOrganizer` como padrão. Use `FILEORGANIZER_DATA_DIR` para escolher outra pasta. O histórico contém caminhos locais. A aplicação funciona sem conexão externa.

## Testes

```powershell
.\.venv\Scripts\python -m pip install -e ".[test]"
.\.venv\Scripts\python -m pytest
```

## Licenciamento e créditos

O código do FileOrganizer é distribuído sob a [licença MIT](LICENSE). Copyright © 2026 Mateus Henrique Bueno de Carvalho.

A interface usa [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter). O pacote portátil inclui os [avisos e atribuições de terceiros](scripts/licenses/Avisos.md) na pasta `Licencas/`, separados da licença do FileOrganizer.

## Autor

**Mateus Bueno**  
Estudante de Engenharia de Software — UniEVANGÉLICA  
[GitHub](https://github.com/MateusBueno2034) · [Portfólio](https://mateusbueno2034.github.io/mateus-portfolio/)
