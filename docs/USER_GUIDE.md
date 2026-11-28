# Guia do usuário

Este guia apresenta o fluxo mínimo para instalar o NeuralLinkGame, abrir as ferramentas e trabalhar com fases e experimentos. O projeto ainda é uma versão experimental: recursos avançados podem estar implementados sem validação empírica final.

## Requisitos

- Python 3.11 ou superior.
- Sistema operacional com suporte a Python.
- Tkinter para abrir o editor visual e o painel do laboratório.
- Espaço em disco para fases, experimentos, checkpoints e pacotes exportados.

No Linux, algumas distribuições empacotam Tkinter separadamente. Instale o pacote Tcl/Tk correspondente à sua distribuição se o Python informar que o módulo `tkinter` não está disponível.

## Instalação a partir do repositório

Na pasta raiz do projeto:

```bash
python -m pip install .
```

Para instalação editável durante desenvolvimento:

```bash
python -m pip install -e .
```

A instalação declara os comandos de terminal do projeto. O backend de build é setuptools; as ferramentas gráficas usam Tkinter da biblioteca padrão do Python.

## Primeiro projeto

Inicialize a estrutura local e instale nela as quatro fases demonstrativas:

```bash
neural-link-game init --project-dir ./meu-projeto --examples
```

O comando cria as pastas de fases, experimentos, checkpoints, conhecimento, templates e prefabs, além dos metadados locais do projeto. Ele preserva metadados existentes e não sobrescreve fases de exemplo. Para criar somente a estrutura, remova `--examples`. O comando `neural-link-game examples --project-dir ./meu-projeto` também pode ser usado depois para adicionar as fases.

Confira as fases pela galeria em modo somente leitura:

```bash
neural-link-game gallery --project-dir ./meu-projeto
```

Valide um documento específico:

```bash
neural-link-game validate-phase ./meu-projeto/phases/reference-simple-route.json
```

Abra o editor:

```bash
neural-link-game editor --project-dir ./meu-projeto
```

A galeria visual também está disponível pelo botão **Biblioteca** no editor. Ela permite visualizar miniaturas, consultar metadados, organizar fases e importar/exportar documentos individuais. O comando `gallery` apenas lista e valida os documentos, sem modificá-los.

Abra o laboratório de experimentos:

```bash
neural-link-game lab --project-dir ./meu-projeto
```

## Pacotes portáteis

Exporte fases, experimentos e os dados globais de conhecimento, gerações e checkpoints:

```bash
neural-link-game bundle export --project-dir ./meu-projeto --output ./meu-projeto.nlgbundle
```

Os bancos SQLite dentro de `knowledge/` são copiados por snapshot consistente. Para transportar apenas fases e experimentos, sem os dados globais, use `--no-project-data`.

Selecione somente alguns itens usando opções repetíveis:

```bash
neural-link-game bundle export --project-dir ./meu-projeto --output ./amostra.nlgbundle --phase reference-simple-route --experiment experimento-01 --no-project-data
```

Verifique o pacote antes de importar:

```bash
neural-link-game bundle verify --source ./meu-projeto.nlgbundle
```

Importe o pacote em outro projeto:

```bash
neural-link-game bundle import --project-dir ./outro-projeto --source ./meu-projeto.nlgbundle
```

A importação valida o manifesto, os caminhos e os hashes SHA-256 antes de gravar os arquivos. O pacote inclui `generations/`, `knowledge/` e `checkpoints/` quando presentes, salvo quando `--no-project-data` é usado. Ela não sobrescreve dados existentes. Se houver conflito de IDs ou arquivos, importe em uma pasta de projeto vazia ou resolva o conflito manualmente.

## Atualização, migração e backup

Planeje a atualização sem modificar o projeto:

```bash
neural-link-game update-check --project-dir ./meu-projeto
```

A saída lista os documentos elegíveis para migração e eventuais bloqueios. Migre somente os arquivos selecionados:

```bash
neural-link-game migrate --project-dir ./meu-projeto --file checkpoints/checkpoint.json
```

Os arquivos originais permanecem intactos. As versões migradas são gravadas em `.neural_link_game/migrations/`; um backup é criado antes da gravação.

Crie e verifique um backup completo:

```bash
neural-link-game backup create --project-dir ./meu-projeto --output ./meu-projeto.nlgbak
neural-link-game backup verify --source ./meu-projeto.nlgbak
```

Restaure o backup em uma nova pasta, sem mesclar nem sobrescrever um projeto existente:

```bash
neural-link-game restore-backup --source ./meu-projeto.nlgbak --destination ./meu-projeto-restaurado
```

O backup inclui fases, experimentos, checkpoints, gerações, conhecimento, prefabs, templates e metadados do projeto. Bancos SQLite são copiados por snapshot consistente. Guarde o backup fora da pasta original.

## Comandos disponíveis

| Comando | Finalidade |
|---|---|
| `neural-link-game --version` | Exibe a versão instalada |
| `neural-link-game init` | Inicializa a estrutura de um projeto |
| `neural-link-game init --examples` | Inicializa o projeto e instala exemplos |
| `neural-link-game gallery` | Lista fases locais sem modificá-las |
| `neural-link-game validate-phase` | Valida um documento de fase |
| `neural-link-game bundle verify` | Verifica um pacote sem importá-lo |
| `neural-link-game editor` | Abre o editor visual |
| `neural-link-game lab` | Abre o painel de experimentos |
| `neural-link-game examples` | Instala fases demonstrativas |
| `neural-link-game bundle export` | Cria pacote portátil |
| `neural-link-game bundle import` | Importa pacote portátil |
| `neural-link-game update-check` | Planeja migrações sem alterar dados |
| `neural-link-game migrate` | Migra cópias de documentos selecionados |
| `neural-link-game backup create/verify` | Cria/verifica backup completo |
| `neural-link-game restore-backup` | Restaura em uma nova pasta |

Todos os comandos que operam sobre um projeto aceitam `--project-dir`. O padrão é o diretório atual. O atalho `nlg` oferece a mesma interface do comando `neural-link-game`.

## Preservação de dados

- Não remova manualmente `experiments/`, `phases/`, `checkpoints/` ou bancos de memória sem backup.
- Pacotes portáteis são cópias de transporte, não substituem o backup operacional.
- Guarde o manifesto e os checksums junto do pacote.
- A importação recusa caminhos inseguros, links simbólicos, arquivos duplicados e versões de pacote desconhecidas.

## Limitações conhecidas da versão experimental

- A estabilidade de aprendizado, especialização cooperativa e transferência entre corpos depende de experimentos ainda não executados.
- A galeria e as ferramentas visuais dependem de Tkinter disponível no sistema.
- O formato de pacote portátil está na versão 1; futuras versões poderão exigir migrações explícitas.
- Não há promessa de compatibilidade binária entre versões experimentais.
