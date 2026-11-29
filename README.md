# NeuralLinkGame

![NeuralLinkGame](src/neural_link_game/assets/brand.svg)

**Um laboratório autoral de aprendizado neural e evolução artificial por meio de jogos.**

NeuralLinkGame é um projeto experimental em Python cujo objetivo é desenvolver, do zero, agentes capazes de aprender a resolver desafios progressivamente mais complexos em ambientes de jogo.

A proposta combina três ideias centrais:

- **Aprendizado individual:** cada agente aprende com suas próprias tentativas e experiências.
- **Evolução populacional:** indivíduos são avaliados, selecionados e dão origem a novas gerações.
- **Conhecimento coletivo persistente:** descobertas úteis são registradas em uma memória compartilhada e não desaparecem quando o indivíduo que as encontrou é eliminado.

O projeto começa com um ambiente mínimo: uma bola precisa encontrar a linha de chegada em um percurso desconhecido. Depois, os desafios evoluem para mapas variáveis, armadilhas, obstáculos, inimigos, teletransportes, enigmas, objetos manipuláveis e objetivos de longo prazo.

O projeto já possui um **editor visual de fases**, no qual é possível montar cenários em uma grade, posicionar e girar elementos e configurar entidades, regras e objetivos sem alterar o código do cérebro neural.

## Princípios

1. **Implementação autoral:** o núcleo neural, o aprendizado, a evolução, a memória e a lógica dos experimentos serão desenvolvidos neste projeto.
2. **Sem copiar implementações:** projetos e artigos externos podem ser estudados como referências conceituais, mas não serão usados para copiar ou adaptar código.
3. **Bibliotecas auxiliares não são o cérebro:** ferramentas gerais podem apoiar matemática, renderização e visualização, mas não substituirão os mecanismos centrais que queremos construir.
4. **Conhecimento não morre com o indivíduo:** uma descoberta válida permanece registrada mesmo que seu autor tenha desempenho ruim ou seja eliminado.
5. **Progressão gradual:** cada etapa acrescenta capacidades e mantém verificações das habilidades anteriores.
6. **Experimentos reproduzíveis:** sementes aleatórias, parâmetros, gerações, resultados e versões de conhecimento deverão ser registrados.
7. **Decisões documentadas:** escolhas ainda não definidas serão marcadas como propostas, não como decisões finais.
8. **Indivíduo modular:** corpo, colisor, sensores, movimento e cérebro serão componentes independentes conectados por interfaces. O primeiro corpo será um círculo com origem local (0, 0) e colisor circular ao redor.
9. **Cenário separado do agente:** entidades do jogo terão propriedades, regras e objetivos próprios; a rede neural individual controla somente o indivíduo ao qual pertence.

## Estado atual

- [x] Especificação funcional e técnica inicial.
- [~] Fundamentos Python, motor 2D, componentes, física e editor visual.
- [~] Ambiente de referência, sensores, cérebro neural e execução individual.
- [~] População, avaliação, seleção, mutação, genealogia e checkpoints.
- [~] Memória episódica individual e memória coletiva contextual.
- [~] Curriculum, generalização e desafios avançados (Fases 16 e 17).
- [~] Editor avançado e laboratório de experimentos (Fases 18 e 19).
- [~] Novos corpos, sensores e capacidades (Fase 20).
- [~] Robustez, desempenho e segurança dos dados (Fase 21).
- [~] Cooperação, topologias e pesquisa experimental (Fase 22).
- [~] Distribuição e ecossistema de fases (Fase 23).

**Situação em 2026-11-28:** as Fases 20 a 22 possuem implementações e integrações escritas, mas ainda dependem de validação experimental. A Fase 23 está avançada: CLI instalável, inicialização de projetos, quatro mapas demonstrativos, galeria/validação, pacotes portáteis com snapshots SQLite, backup e migração não destrutivos, identidade visual SVG, ícone PNG 32×32 embutido nas janelas Tk, documentação e licença MIT foram adicionados. A paleta compartilhada é aplicada pelo adaptador central de janelas Tk e pelos painéis/editor, incluindo execuções manuais, episódios neurais e widgets ttk secundários. Arquivos externos individuais podem ser incluídos explicitamente nos bundles por `--external-file NOME=CAMINHO`, sem varredura automática de diretórios. Permanecem pendentes o inventário de bibliotecas nativas por plataforma, a validação integral e a geração dos artefatos wheel/sdist, SBOM e manifesto de release. Os geradores SPDX 2.3 e de manifesto/checksums estão preparados para essa etapa. Em 2026-11-28 a suíte Python foi executada no Termux (Python 3.14.10): 160 passaram e 2 foram puladas, após correções de portabilidade (`os.link`, `sys.platform == "android"`) e uma otimização da fase estreita da física (27,7 → 7,4 ms por passo em 200 agentes parados, aparelho do desenvolvedor). Build Gradle, benchmarks de rede neural/sensores/renderer e a validação experimental continuam pendentes.

## Documentação

- [Especificação funcional e técnica](docs/FOUNDATION_SPEC.md)
- [Arquitetura inicial](docs/ARCHITECTURE.md)
- [Editor visual](docs/EDITOR.md)
- [Catálogo de elementos](docs/ELEMENT_CATALOG.md)
- [Entidades do cenário](docs/SCENARIO_ENTITIES.md)
- [Objetivos e lógica de fases](docs/OBJECTIVES.md)
- [Ambiente de treinamento de referência](docs/REFERENCE_ENVIRONMENT.md)
- [Sensores e observações](docs/SENSORS.md)
- [Cérebro neural](docs/NEURAL_NETWORK.md)
- [Aprendizado individual](docs/INDIVIDUAL_LEARNING.md)
- [População e execução](docs/POPULATION.md)
- [Memória individual e coletiva](docs/MEMORY.md)
- [Arquitetura de memória populacional 2+X](docs/POPULATION_MEMORY_2_PLUS_X.md)
- [Comportamento do Indivíduo e Regras de Sobrevivência](docs/Comportamento%20do%20Indiv%C3%ADduo%20e%20Regras%20de%20Sobreviv%C3%AAncia.md)
- [Perfis corporais e interfaces sensório-motoras](docs/BODY_PROFILES.md)
- [Integridade, backup e restauração](docs/DATA_INTEGRITY_BACKUP.md)
- [Requisitos de hardware](docs/HARDWARE_REQUIREMENTS.md)
- [Benchmark e robustez operacional](docs/DATA_INTEGRITY_BACKUP.md)
- [Migrações de dados](docs/DATA_INTEGRITY_BACKUP.md#migração-de-documentos-versionados)
- [Cooperação multi-indivíduo](docs/COOPERATION.md)
- [Evolução de topologias neurais](docs/TOPOLOGY_EVOLUTION.md)
- [Protocolos de pesquisa controlada](docs/RESEARCH_PROTOCOLS.md)
- [Curriculum e generalização](docs/CURRICULUM.md)
- [Desafios avançados e interações](docs/ADVANCED_CHALLENGES.md)
- [Dependências e licenças](docs/DEPENDENCIES.md)
- [Visão do projeto](docs/PROJECT_VISION.md)
- [Roadmap](docs/ROADMAP.md)
- [Identidade visual](docs/BRAND.md)
- [Fases demonstrativas](docs/EXAMPLE_PHASES.md)
- [Guia do usuário](docs/USER_GUIDE.md)
- [Guia técnico de extensões](docs/EXTENDING.md)
- [Distribuição e pacotes portáteis](docs/DISTRIBUTION.md)
- [Licença MIT](LICENSE)
- [Notas de arquitetura e decisões](docs/DESIGN_NOTES.md)

## Tecnologias previstas

- Python como linguagem principal.
- NumPy como possível apoio para operações numéricas.
- Pygame como possível apoio para o ambiente visual.
- SQLite (biblioteca padrão do Python) para experiências individuais e descobertas coletivas.
- Matplotlib ou ferramenta equivalente para gráficos e métricas.

As dependências serão avaliadas antes da adoção. Nenhuma biblioteca de alto nível deverá substituir a implementação autoral dos mecanismos centrais de aprendizado ou evolução.

## Independência e propriedade intelectual

O objetivo é produzir código original, escrito para este repositório. Materiais externos servem para estudo de conceitos e fundamentos. Não serão incorporados trechos de código de terceiros sem decisão explícita e análise de licença.

As licenças das dependências e eventuais obrigações aplicáveis serão verificadas e documentadas. O código original deste repositório é distribuído sob a licença MIT; consulte `LICENSE`.

## Escopo inicial

O primeiro protótipo não tentará jogar títulos comerciais. Ele usará um ambiente próprio, controlado e simples, permitindo observar e medir como os agentes aprendem.

O objetivo de longo prazo é investigar até onde uma população de agentes com aprendizado próprio e memória coletiva consegue evoluir ao enfrentar tarefas variadas, sem receber soluções prontas.

## Plataformas

Desktop (Python, Tkinter) e Android (núcleo Python com interface Kotlin; Fase 24, em planejamento). Veja `docs/ANDROID.md`.

---

Projeto em desenvolvimento. Consulte o [roadmap](docs/ROADMAP.md) e o [arquivo de retomada](RESUME_SESSION.md) para o estado detalhado.


## Experimentos controlados

- [EXP-001: Um indivíduo, uma regra, A até B](docs/experiments/EXP-001-single-agent-a-to-b.md)
- [EXP-003: A → B com arquitetura 2+X](docs/EXP-003-A-TO-B-2PLUSX.md)
- [EXP-004: A → B com arquitetura 2+X e 10 indivíduos](docs/EXP-004-A-TO-B-2PLUSX-10-INDIVIDUOS.md)


## Observatório do mapa espacial

Gere uma visualização HTML somente leitura das células observadas, trajetórias e posições registradas no banco global do experimento 2+X:

```bash
PYTHONPATH=src python -m neural_link_game.examples.render_spatial_map \
  --database artifacts/exp-005-a-to-b-2plusx-lineage-chat/memory/heritage.sqlite3 \
  --output artifacts/exp-005-a-to-b-2plusx-lineage-chat/spatial-map.html
```

O observatório é exclusivo do pesquisador e não fornece o mapa global aos cérebros. Consulte [a documentação do observatório](docs/SPATIAL_MAP_OBSERVATORY.md) para filtros, interpretação e atualização.
