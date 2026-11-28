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

As áreas permitidas são `phases/<phase_id>.json` e `experiments/<experiment_id>/...`. O pacote preserva a estrutura de cada experimento, incluindo manifestos, gerações, episódios, cérebros e snapshots presentes na pasta de origem.

## Segurança da importação

Antes de escrever arquivos, o importador:
1. Confere o tipo e a versão do manifesto.
2. Rejeita caminhos absolutos, traversal, separadores não canônicos e áreas desconhecidas.
3. Rejeita links simbólicos, entradas duplicadas e diretórios ZIP explícitos.
4. Impõe limites de quantidade e tamanho dos arquivos.
5. Confere tamanho e SHA-256 de cada entrada.
6. Valida os documentos de fase e os JSONs de experimento.
7. Confere conflitos com os arquivos existentes.

A importação nunca sobrescreve dados. Em caso de conflito, o operador deve escolher outro projeto de destino ou resolver manualmente a colisão. O pacote não deve ser considerado um backup completo de bancos de dados externos ou arquivos que não estejam nas áreas exportadas.

## Compatibilidade e migração

- A versão do pacote é independente da versão do schema de fase e do schema de experimento.
- Versões de pacote desconhecidas são recusadas.
- Fases devem passar pelo registro de migrações antes de serem persistidas.
- Dados de experimento não são convertidos automaticamente entre schemas.
- Migrações devem preservar o original, produzir saída verificável e ser documentadas.
- Atualizações da aplicação não removem dados do usuário. Faça backup antes de atualizar.

## Política de release experimental

- Não publicar como estável até concluir as duas auditorias e a validação final do roadmap.
- Cada release deve registrar versão, commit, requisitos, dependências e limitações conhecidas.
- Publicar checksums SHA-256 para artefatos distribuídos.
- Não incluir dados pessoais, bancos locais do mantenedor ou experimentos privados nos pacotes de exemplo.
- Mudanças incompatíveis devem ser destacadas nas notas de versão.

## Licença

O código original do NeuralLinkGame é distribuído sob a licença MIT, conforme o arquivo [LICENSE](../LICENSE). As dependências mantêm suas próprias licenças e avisos. A licença do projeto não substitui os termos de Tcl/Tk, Python ou ferramentas de build instaladas no sistema.
