# Distribuição e pacotes portáteis

## Identidade e versão

Nome do produto: **NeuralLinkGame**. A versão atual do pacote Python é obtida de `neural_link_game.__version__`. A linha de distribuição é experimental e não promete compatibilidade binária entre versões.

## Instalação

A distribuição inicial é feita a partir do código-fonte:

```bash
python -m pip install .
neural-link-game init --project-dir ./meu-projeto --examples
```

O pacote registra os comandos `nlg`, `neural-link-game`, `neural-link-game-editor`, `neural-link-game-lab` e `neural-link-game-examples`. A CLI também oferece `gallery`, `validate-phase` e `bundle verify`. Consulte [Guia do usuário](USER_GUIDE.md).

## Pacote portátil NLGBundle

O formato de transporte usa ZIP UTF-8 com um arquivo `neural_link_game_bundle.json` na raiz. O manifesto declara:

- `kind`: `neural-link-game-portable-bundle`.
- `schema_version`: versão do formato do pacote.
- Versão da aplicação e instante de criação.
- Lista de arquivos com caminho relativo, tamanho em bytes e SHA-256.

As áreas permitidas são `phases/<phase_id>.json`, `experiments/<experiment_id>/...`, `generations/...`, `knowledge/...` e `checkpoints/...`. Por padrão, o pacote preserva fases, experimentos e dados globais nessas três últimas áreas. A opção `--no-project-data` limita o pacote a fases e experimentos. Bases e arquivos configurados fora das áreas do projeto não são descobertos automaticamente. Para transportar arquivos externos de forma explícita, repita `--external-file NOME=CAMINHO`; o conteúdo é copiado para `knowledge/external/NOME` dentro do pacote e, na importação, para a mesma área relativa do projeto de destino. O caminho de origem pode estar fora do projeto, mas precisa apontar para um arquivo regular e não pode conter links simbólicos. Diretórios externos não são varridos implicitamente.

Bancos SQLite com extensão `.db`, `.sqlite` ou `.sqlite3` são copiados pelo mecanismo de snapshot da API SQLite, incluindo transações confirmadas ainda presentes no WAL. Arquivos auxiliares `-wal`, `-shm` e `-journal` não são transportados separadamente. O manifesto registra tamanho e SHA-256 do snapshot resultante.

## Segurança da importação

Antes de escrever arquivos, o importador:
1. Confere o tipo e a versão do manifesto.
2. Rejeita caminhos absolutos, traversal, separadores não canônicos e áreas desconhecidas.
3. Rejeita links simbólicos, entradas duplicadas e diretórios ZIP explícitos.
4. Impõe limites de quantidade e tamanho dos arquivos.
5. Confere tamanho e SHA-256 de cada entrada.
6. Valida semanticamente os documentos de fase, manifestos/JSONs de experimento e cabeçalhos SQLite dos bancos transportados.
7. Confere conflitos com os arquivos existentes.

A importação nunca sobrescreve dados. Em caso de conflito, o operador deve escolher outro projeto de destino ou resolver manualmente a colisão. O pacote não deve ser considerado um backup completo de bancos de dados externos, arquivos fora das áreas permitidas ou arquivos que estejam fora das pastas selecionadas. Arquivos externos adicionados com `--external-file` são cópias de transporte com destino relativo explícito, não sincronização nem vínculo com a localização original.

## Compatibilidade e migração

- A versão do pacote é independente da versão do schema de fase e do schema de experimento.
- Versões de pacote desconhecidas são recusadas.
- Fases devem passar pelo registro de migrações antes de serem persistidas.
- Dados de experimento não são convertidos automaticamente entre schemas.
- Migrações devem preservar o original, produzir saída verificável e ser documentadas.
- Atualizações da aplicação não removem dados do usuário. Faça backup antes de atualizar.
- `update-check` é somente leitura e lista migrações elegíveis.
- `migrate` exige seleção explícita e grava documentos migrados em `.neural_link_game/migrations/`, preservando os originais.
- `backup create` gera backup completo com manifesto/SHA-256 e snapshot consistente de SQLite.
- `backup verify` verifica o backup sem restaurar.
- `restore-backup` restaura em uma nova pasta e recusa destino existente; não mescla dados.

## Política de release experimental

O projeto já inclui `scripts/create_release_manifest.py`, que não compila o código. Depois de concluir a validação final, o fluxo de release será:

```bash
python -m venv .venv-release
# Ative .venv-release no sistema operacional utilizado para o release.
python -m pip install --upgrade pip build wheel "setuptools>=68"
python -m build --no-isolation
python scripts/create_sbom.py --include-installed --include-platform
python scripts/create_release_manifest.py
```

O ambiente deve ser novo e isolado, contendo somente as ferramentas necessárias ao build. O uso de `--no-isolation` faz o build utilizar exatamente esse ambiente, que é então inventariado pelo SBOM. O gerador SPDX 2.3 inclui dependências declaradas, componentes opcionais conhecidos e as distribuições Python instaladas no venv, com versões e referências PURL quando disponíveis. Com `--include-platform`, acrescenta o SO/arquitetura, versões detectáveis de Python/SQLite/Tcl/Tk e bibliotecas nativas localizadas; componentes sem identidade ou licença confirmadas permanecem como `NOASSERTION`. Esse inventário é uma fotografia detectável do ambiente, não uma lista completa de pacotes do sistema nem prova de que toda biblioteca localizada é carregada pelo aplicativo. O script de release lê nome/versão de `pyproject.toml`, registra o commit Git quando disponível e gera `dist/release-manifest.json` e `dist/SHA256SUMS.txt` para wheels, sdists e o SBOM existente. Antes de escrever o manifesto, valida SPDX-2.3, presença do pacote de sistema operacional e ao menos uma distribuição instalada do ambiente Python; SBOM apenas declarativo é recusado para release. Não execute esse fluxo antes das duas auditorias e da validação final.

- Não publicar como estável até concluir as duas auditorias e a validação final do roadmap.
- Cada release deve registrar versão, commit, requisitos, dependências e limitações conhecidas.
- Publicar checksums SHA-256 para artefatos distribuídos.
- Não incluir dados pessoais, bancos locais do mantenedor ou experimentos privados nos pacotes de exemplo.
- Mudanças incompatíveis devem ser destacadas nas notas de versão.

## Licença

O código original do NeuralLinkGame é distribuído sob a licença MIT, conforme o arquivo [LICENSE](../LICENSE). As dependências mantêm suas próprias licenças e avisos. A licença do projeto não substitui os termos de Tcl/Tk, Python ou ferramentas de build instaladas no sistema.


## Workflow de release manual

O workflow `.github/workflows/release.yml` é disparado somente por `workflow_dispatch`. Informe uma tag Git existente; o job cria wheel/sdist, SBOM SPDX-2.3 com inventário Python/plataforma e manifesto/checksums. Por padrão, apenas envia os artefatos como workflow artifact. A publicação no GitHub Releases exige marcar explicitamente `publish_release=true`. O workflow não executa testes nem benchmarks; a validação final deve ocorrer antes da criação/seleção da tag.
