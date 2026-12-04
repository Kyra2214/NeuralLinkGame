# Guia do usuário

Este guia cobre os dois caminhos de uso do NeuralLinkGame: o aplicativo Android (interface Kotlin/Compose) e a linha de comando do núcleo Python. O projeto continua experimental; implementação de uma função não significa que ela já tenha sido validada em aparelhos ou que a aprendizagem neural esteja comprovada.

## Escolha seu fluxo

- **Android:** use o app para criar fases visualmente, editar entidades, testar rascunhos, executar experimentos e observar métricas.
- **Termux/CLI:** use a linha de comando para inicializar projetos, validar fases, transportar dados e criar backups.
- **Desenvolvimento:** consulte [ANDROID.md](ANDROID.md), [ARCHITECTURE.md](ARCHITECTURE.md), [AUTOMATED_TESTS.md](AUTOMATED_TESTS.md) e [ROADMAP.md](ROADMAP.md).

## Editor Android: fluxo inicial

1. Abra a criação de uma nova fase e escolha as dimensões da grade.
2. Defina o ponto A (partida) e o ponto B (chegada).
3. Escolha uma ferramenta na paleta sobre o canvas. Toque para inserir elementos ou arraste para desenhar áreas e segmentos.
4. Selecione um elemento na grade ou na hierarquia para abrir o inspetor e ajustar propriedades.
5. Organize o cenário com grupos e camadas. Camadas ocultas são apenas visuais; continuam participando da simulação. Camadas bloqueadas não podem ser editadas.
6. Use **Modelos** para salvar uma seleção como prefab e inserir modelos em outras fases.
7. Use **Testar fase** para executar um rascunho temporário, pausar, avançar ticks, mover o agente, inspecionar entidades e reiniciar. O playtest não salva automaticamente a fase.
8. Corrija avisos de referências quebradas e valide a fase antes de salvar.

### Ferramentas e edição avançada

- **Objetos:** selecionar, mover e editar blocos ou grupos.
- **Células:** selecionar células individuais ou uma região; a seleção é temporária.
- **Piso e caminho:** overlays visuais não bloqueantes; caminho aceita segmentos contínuos, espessura e cor.
- **Parede e obstáculos:** desenhar geometrias que participam da simulação e das colisões.
- **Armadilhas e zonas:** configurar raio, dano e gatilhos.
- **Inimigos e obstáculos móveis:** configurar patrulha, perseguição/guarda, rotas, velocidade e sensores quando aplicável.
- **Teletransportadores:** vincular pares pelo ID do outro elemento; os vínculos precisam ser recíprocos.
- **Gatilhos e conexões:** definir condições e ações de cenário; eventos correspondentes são indicados por linhas tracejadas.
- **Hierarquia:** expandir grupos, selecionar membros e identificar referências ausentes.
- **Camadas:** reordenar; excluir uma camada move seus blocos para Principal. A camada Principal não pode ser removida.
- **Ajuda:** o botão **Ajuda** apresenta instruções da ferramenta atualmente selecionada e orientações gerais do editor.

A edição visual avançada e o playtest estão implementados no código Android. A compilação do APK debug não substitui testes JUnit/Kotlin, testes instrumentados nem validação em aparelho.

## Requisitos

- Android compatível com a versão mínima configurada no projeto.
- O aplicativo embarca Python 3.13 por meio do Chaquopy.
- Para a CLI no Termux, Python 3.11 ou superior e espaço para fases, experimentos, checkpoints, conhecimento e pacotes exportados.

## Instalação no Termux a partir do repositório

Na pasta raiz do projeto:

```bash
python -m pip install .
```

Para instalação editável durante desenvolvimento:

```bash
python -m pip install -e .
```

O backend de build é setuptools.

## Primeiro projeto pela CLI

Inicialize a estrutura local e instale as fases demonstrativas:

```bash
neural-link-game init --project-dir ./meu-projeto --examples
```

Para criar somente a estrutura, remova `--examples`. O comando `neural-link-game examples --project-dir ./meu-projeto` também pode adicionar exemplos depois.

Liste e valide as fases sem modificá-las:

```bash
neural-link-game gallery --project-dir ./meu-projeto
```

Valide um documento específico:

```bash
neural-link-game validate-phase ./meu-projeto/phases/reference-simple-route.json
```

## Pacotes portáteis

Exporte fases, experimentos, gerações, checkpoints e conhecimento:

```bash
neural-link-game bundle export --project-dir ./meu-projeto --output ./meu-projeto.nlgbundle
```

Para transportar apenas fases e experimentos, sem dados globais do projeto, use `--no-project-data`. É possível selecionar itens com `--phase` e `--experiment`.

Verifique antes de importar:

```bash
neural-link-game bundle verify --source ./meu-projeto.nlgbundle
neural-link-game bundle import --project-dir ./outro-projeto --source ./meu-projeto.nlgbundle
```

A importação valida manifesto, caminhos e hashes SHA-256 e não sobrescreve dados existentes. Em caso de conflito, use uma pasta vazia ou resolva-o manualmente.

## Atualização, migração e backup

Planeje migrações sem alterar o projeto:

```bash
neural-link-game update-check --project-dir ./meu-projeto
```

Migre apenas os arquivos selecionados:

```bash
neural-link-game migrate --project-dir ./meu-projeto --file checkpoints/checkpoint.json
```

Os originais permanecem intactos; cópias migradas são gravadas em `.neural_link_game/migrations/` e um backup é criado antes da gravação.

Crie e verifique um backup:

```bash
neural-link-game backup create --project-dir ./meu-projeto --output ./meu-projeto.nlgbak
neural-link-game backup verify --source ./meu-projeto.nlgbak
neural-link-game restore-backup --source ./meu-projeto.nlgbak --destination ./meu-projeto-restaurado
```

A restauração exige uma pasta de destino nova. Guarde backups fora do projeto original.

## Comandos CLI

| Comando | Finalidade |
|---|---|
| `neural-link-game --version` | Exibe a versão instalada |
| `neural-link-game init` | Inicializa um projeto |
| `neural-link-game gallery` | Lista e valida fases |
| `neural-link-game validate-phase` | Valida uma fase |
| `neural-link-game examples` | Instala fases demonstrativas |
| `neural-link-game bundle export/verify/import` | Transporta dados |
| `neural-link-game update-check` | Planeja migrações |
| `neural-link-game migrate` | Migra documentos selecionados |
| `neural-link-game backup create/verify` | Cria e verifica backups |
| `neural-link-game restore-backup` | Restaura em nova pasta |

Os comandos que operam sobre um projeto aceitam `--project-dir`; o padrão é o diretório atual. O atalho `nlg` oferece a mesma interface.

## Preservação de dados e limites

- Não remova manualmente `experiments/`, `phases/`, `checkpoints/` ou bancos de memória sem backup.
- Pacotes portáteis são cópias de transporte e não substituem o backup operacional.
- A importação recusa caminhos inseguros, links simbólicos, arquivos duplicados e versões de pacote desconhecidas.
- A estabilidade do aprendizado, especialização cooperativa, retenção e transferência depende de experimentos controlados e métricas.
- O APK debug não equivale a release assinada/publicada, teste instrumentado ou validação física.
- Não há promessa de compatibilidade binária entre versões experimentais.

## Próximas referências

Consulte o [índice de documentação](INDEX.md), o [roadmap](ROADMAP.md), os [testes automatizados](AUTOMATED_TESTS.md) e o [arquivo de retomada](../RESUME_SESSION.md) para acompanhar o estado técnico.
