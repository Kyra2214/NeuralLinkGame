# NeuralLinkGame

![NeuralLinkGame](src/neural_link_game/assets/brand.svg)

**Um laboratório autoral de aprendizado neural e evolução artificial por meio de jogos.**

NeuralLinkGame é um projeto experimental em Python cujo objetivo é desenvolver, do zero, agentes capazes de aprender a resolver desafios progressivamente mais complexos em ambientes de jogo.

A proposta combina três ideias centrais:

- **Aprendizado individual:** cada agente aprende com suas próprias tentativas e experiências.
- **Evolução populacional:** indivíduos são avaliados, selecionados e dão origem a novas gerações.
- **Conhecimento coletivo persistente:** descobertas úteis são registradas em uma memória compartilhada e não desaparecem quando o indivíduo que as encontrou é eliminado.

O projeto começa com um ambiente mínimo: uma bola precisa encontrar a linha de chegada em um percurso desconhecido. Depois, os desafios evoluem para mapas variáveis, armadilhas, obstáculos, inimigos, teletransportes, enigmas, objetos manipuláveis e objetivos de longo prazo.

O protótipo atual combina um núcleo Python de simulação, percepção, redes neurais, população/evolução e memória com uma interface Android Kotlin/Compose conectada por uma fachada JSON. O foco principal é o motor/cérebro: receber um objetivo e permitir que os agentes descubram como agir, sem receber trajetórias ou estratégias prontas. O editor e a visualização são ferramentas de laboratório, não o produto final.

## Princípios

1. **Implementação autoral:** o núcleo neural, o aprendizado, a evolução, a memória e a lógica dos experimentos serão desenvolvidos neste projeto.
2. **Sem copiar implementações:** projetos e artigos externos podem ser estudados como referências conceituais, mas não serão usados para copiar ou adaptar código.
3. **Bibliotecas auxiliares não são o cérebro:** ferramentas gerais podem apoiar matemática e visualização, mas não substituirão os mecanismos centrais que queremos construir.
4. **Conhecimento não morre com o indivíduo:** uma descoberta válida permanece registrada mesmo que seu autor tenha desempenho ruim ou seja eliminado.
5. **Progressão gradual:** cada etapa acrescenta capacidades e mantém verificações das habilidades anteriores.
6. **Experimentos reproduzíveis:** sementes aleatórias, parâmetros, gerações, resultados e versões de conhecimento deverão ser registrados.
7. **Decisões documentadas:** escolhas ainda não definidas serão marcadas como propostas, não como decisões finais.
8. **Indivíduo modular:** corpo, colisor, sensores, movimento e cérebro serão componentes independentes conectados por interfaces. O primeiro corpo será um círculo com origem local (0, 0) e colisor circular ao redor.
9. **Cenário separado do agente:** entidades do jogo terão propriedades, regras e objetivos próprios; a rede neural individual controla somente o indivíduo ao qual pertence.

## Estado atual

- [x] Especificação funcional e técnica inicial.
- [~] Fundamentos Python, motor 2D, componentes, física e formato de fases.
- [~] Ambiente de referência, sensores, cérebro neural e execução individual.
- [~] População, avaliação, seleção, mutação, genealogia e checkpoints.
- [~] Memória episódica individual e memória coletiva contextual.
- [~] Curriculum, generalização e desafios avançados (Fases 16 e 17).
- [~] Biblioteca de fases e laboratório de experimentos (Fases 18 e 19).
- [~] Novos corpos, sensores e capacidades (Fase 20).
- [~] Robustez, desempenho e segurança dos dados (Fase 21).
- [~] Cooperação, topologias e pesquisa experimental (Fase 22).
- [~] Distribuição e ecossistema de fases (Fase 23).


## Documentação

- [Índice navegável da documentação](docs/INDEX.md)
- [Guia do usuário Android e CLI](docs/USER_GUIDE.md)
- [Guia Android](docs/ANDROID.md)
- [Especificação funcional e técnica](docs/FOUNDATION_SPEC.md)
- [Arquitetura inicial](docs/ARCHITECTURE.md)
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
- [Benchmark e robustez operacional](docs/PERFORMANCE.md)
- [Resultados de testes](docs/TEST_RESULTS.md)
- [Guia de testes automatizados e cobertura](docs/AUTOMATED_TESTS.md)
- [Auditoria de sincronização documental](docs/audits/AUDIT_DOCUMENTATION_SYNC_2026-12-03.md)
- [Auditoria da arquitetura de memória e da multiplicação de evidências](docs/audits/MEMORY_ARCHITECTURE_AUDIT.md)
- [Migrações de dados](docs/DATA_INTEGRITY_BACKUP.md#migração-de-documentos-versionados)
- [Cooperação multi-indivíduo](docs/COOPERATION.md)
- [Evolução de topologias neurais](docs/TOPOLOGY_EVOLUTION.md)
- [Protocolos de pesquisa controlada](docs/RESEARCH_PROTOCOLS.md)
- [Curriculum e generalização](docs/CURRICULUM.md)
- [Desafios avançados e interações](docs/ADVANCED_CHALLENGES.md)
- [Dependências e licenças](docs/DEPENDENCIES.md)
- [Visão do projeto](docs/PROJECT_VISION.md)
- [Futuras ideias](docs/FUTURAS_IDEIAS.md): perfis especializados de agentes e possível camada cognitiva, registrados como propostas para depois da validação do sistema atual.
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

Android: protótipo de laboratório com núcleo Python (Chaquopy) e interface Kotlin/Compose. O CI compila o APK debug; testes em aparelho e validação física continuam pendentes. Veja `docs/ANDROID.md`.

---

Projeto em desenvolvimento. Consulte o [roadmap](docs/ROADMAP.md), o [guia de testes automatizados](docs/AUTOMATED_TESTS.md), os [resultados de testes](docs/TEST_RESULTS.md) e o [arquivo de retomada](RESUME_SESSION.md) para o estado detalhado.


## Experimentos controlados

> Regra do projeto: experimentos existem só em documentos, nunca no código (ver `docs/ARCHITECTURE.md`).



## Observatório do mapa espacial

Gere uma visualização HTML somente leitura das células observadas, trajetórias e posições registradas no banco global do experimento 2+X:

```bash
PYTHONPATH=src python -m neural_link_game.examples.render_spatial_map \
  --database artifacts/<experimento>/memory/heritage.sqlite3 \
  --output artifacts/<experimento>/spatial-map.html
```

O observatório é exclusivo do pesquisador e não fornece o mapa global aos cérebros. Consulte [a documentação do observatório](docs/SPATIAL_MAP_OBSERVATORY.md) para filtros, interpretação e atualização.
