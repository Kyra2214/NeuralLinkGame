# Estado real do projeto

**Fotografia:** 2026-12-06 · **Branch:** `audit/phase-13-population-validation-2026-12-06` · **Commit da fotografia:** [`04db00dc2333b51ba87a0e5506057ce3a26c3833`](https://github.com/Kyra2214/NeuralLinkGame/commit/04db00dc2333b51ba87a0e5506057ce3a26c3833) · **Base auditada:** `audit/phase-12-individual-learning-validation-2026-12-06@474a954`

Esta é a fonte canônica para interpretar o estado atual das fases. Checklists e registros CP preservados em `PROJECT.md`, `CHANGELOG.md`, `HISTORY.md` e `AUDITS.md` são rastreabilidade histórica, não uma fotografia independente do estado atual. Em caso de divergência, prevalecem esta matriz e as evidências atuais de `OPERATIONS.md`. A última evidência CI citada abaixo pertence ao commit `ad11534` e permanece histórica; os testes executados nesta revisão estão registrados no changelog.

## Critérios de leitura

- **Implementado em parte:** código relevante existe, mas requisitos, integrações ou validações continuam pendentes.
- **Coberto por testes Python:** há testes na suíte Python; no commit de referência, a suíte completa passou.
- **JUnit/Kotlin informativo:** o workflow atual executa `:app:testDebugUnitTest` com `continue-on-error: true`; a etapa não bloqueia o job quando falha. Isso não substitui validação instrumentada ou em aparelho.
- **Validação física pendente:** não há evidência de teste em aparelho real nesta fotografia.
- **Validação comportamental pendente:** testes unitários não comprovam aprendizagem, generalização, transferência, especialização ou cooperação.

A presença de código ou de um teste isolado não basta para declarar uma fase concluída.

## Matriz das 25 fases

| Fase | Implementação observada no repositório | Estado e lacunas |
|---|---|---|
| 0. Visão e requisitos | Visão, especificação, critérios de aceite e decisões em `PROJECT.md` e `DECISIONS.md`. | **Especificação concluída.** Não representa implementação do produto. |
| 1. Arquitetura e fundações | Pacotes `core`, `domain`, `engine`, `evolution`, `persistence`, contratos, configuração, coordenadas, aleatoriedade e fronteiras do núcleo; testes de contratos e limites. | **Fundação implementada e exercitada pela suíte Python.** A conclusão global depende dos critérios de integração arquitetural, não apenas da existência dos pacotes. |
| 2. Engine 2D mínimo | `engine/world.py`, `clock.py`, `runner.py`, `headless.py`, `events.py`, `recording.py`, `spatial_grid.py`; câmera Android; testes de execução, episódios, mapa e câmera. | **Implementada em parte.** Benchmark visual/headless em aparelho e validação da integração visual continuam pendentes. |
| 3. Componentes e indivíduo modular | `domain/individual.py`, `components.py`, `body.py`, `collider.py`, `observation.py`, `movement.py`; contratos de observação/ação e testes de componentes. | **Implementada em parte.** Nem todas as combinações de corpo, sensor e componente estão certificadas. |
| 4. Física e colisões | `engine/physics.py`, geometrias circulares/retangulares, limites e cenários; testes de colisão, broadphase e limites do mundo. | **Implementada em parte e coberta nos casos automatizados.** Validação física visual e combinações não cobertas continuam pendentes. |
| 5. Editor visual básico | Compose em `PhaseEditorScreen.kt`, `EditorDraft.kt`, seleção, movimentação, histórico, câmera, persistência e ponte com serviço; testes Kotlin/JUnit presentes. | **Implementado em parte.** JUnit/Kotlin é executado em modo informativo e não bloqueante; inspeção visual e usabilidade em aparelho pendentes. |
| 6. Catálogo de elementos | Catálogo declarativo, API `elements.catalog`, loader, schemas e tipos; testes Python e testes Kotlin do rascunho/editor. | **Implementado em parte.** Integração visual completa e validação JUnit/aparelho pendentes. |
| 7. Entidades, regras e comportamentos | `engine/entity.py`, `scenario.py`, `scenario_rules.py`, `controllers.py`; testes de comportamentos avançados e ações. | **Implementada em parte.** Limitações específicas, como oclusão/perseguição e combinações de regras, exigem validação própria. |
| 8. Objetivos e eventos | `domain/objectives.py`, `engine/objectives.py`, eventos, validação e runtime de grafos; testes de objetivos e eventos. | **Implementada em parte.** Edição/inspeção visual completa do grafo no Android não está comprovada pelo workflow. |
| 9. Ambiente de treinamento | Loader, cenários, runner, exemplos A→B, execução headless e sessão manual; testes de fase, episódio, timeout e replay. | **Infraestrutura implementada e coberta em parte.** Aprendizagem A→B é questão experimental separada. |
| 10. Sensores | `domain/sensors.py`, observação, máscaras e integração com episódio/memória; testes de sensores e máscaras. | **Implementados e cobertos em parte.** Overlay visual Android e validação perceptiva em aparelho pendentes. |
| 11. Cérebro neural | `domain/brain.py`, pacote `neural/`, inspeção e persistência; testes de cálculo, ciclo de vida, topologias e snapshots. | **Implementado e coberto por testes Python.** Correção técnica não comprova capacidade de resolver desafios complexos. |
| 12. Aprendizado individual | Experiência, memória individual, análise e integração de transições; testes de memória, planejamento e integração. | **Implementado em parte.** Melhora sustentada, retenção e transferência dependem de experimentos controlados. |
| 13. População | `evolution/population.py`, `population_runner.py`, fábricas, execução lockstep, isolamento e checkpoints; testes de população e progressão multi-geração. | **Implementada e coberta por testes Python.** Progressão/reprodução nos cenários cobertos não prova aprendizagem ou melhoria geral. |
| 14. Evolução | Avaliação, seleção, reprodução, coordenação, mutação, genealogia e topologia; testes de ranking, reprodução, elitismo e progressão. | **Implementada em parte.** F1.A.1, F1.A.3 e F1.A.4 integrados; `ranking_mode="stable"` não usa distância até B. `ranking_mode="score"` continua padrão histórico. Benchmarks multi-seed ainda necessários. |
| 15. Memória | Pacotes `memory/`, memória individual/coletiva/semântica, evidências independentes, herança e persistência; testes de memória e integração 2+X. | **Implementada em parte.** Eficácia de retenção e aprendizagem coletiva precisa de avaliação experimental. |
| 16. Curriculum | Pacote `curriculum/` com progressão, habilidades, avaliação, variantes, generalização e transferência; testes de regressão e matriz. | **Infraestrutura implementada em parte.** F19-G (2026-12-05): tela de comparação de experimentos, Kotlin sem build. Eficácia curricular, retenção e transferência dependem de protocolos executados. |
| 17. Desafios avançados | Objetivos compostos, interações, inventário, portas/chaves, teletransportes, armadilhas e comportamentos; testes de cenários e objetivos. | **Runtime implementado em parte.** Mapas compostos, combate, oclusão e interação completa exigem validação específica. |
| 18. Editor avançado | Hierarquia, camadas, grupos, prefabs, rotas, sensores, regras, conexões e playtest em arquivos Kotlin. | **Implementado em parte no Android.** JUnit/Kotlin é executado em modo informativo e não bloqueante; validação visual/funcional em aparelho pendente. |
| 19. Laboratório e observabilidade | Pacote `lab/` com benchmarks, dashboard, replay, análise, pesquisa e armazenamento; testes correspondentes. | **Infraestrutura implementada em parte.** F19-G (2026-12-05): tela de comparação de experimentos, Kotlin sem build. F19-A (2026-12-05) adicionou consultas de observabilidade e oito métodos de serviço, escritos e não executados; telas Android e comparação via serviço pendentes. Harnesses não equivalem a experimentos executados nem resultados medidos. |
| 20. Corpos e capacidades | Perfis de corpo, colisores retangulares, componentes e sensores configuráveis; testes de perfis e geometrias. | **Implementada em parte.** Não comprova todas as combinações físicas nem sua utilidade comportamental. |
| 21. Robustez e desempenho | Orçamento de execução/memória, recuperação, integridade, backup, migrações, broadphase, benchmarks e SBOM; testes de integridade e recuperação. | **Infraestrutura implementada em parte.** F19-G (2026-12-05): tela de comparação de experimentos, Kotlin sem build. Benchmarks em dispositivos, limites rígidos por plataforma e inventário nativo executado pendentes. |
| 22. Cooperação e pesquisa | `cooperation/`, papéis, mensagens, objetivos compartilhados, máscaras, topologias heterogêneas e matriz de pesquisa; testes de contrato/integração. | **Infraestrutura experimental implementada em parte.** Especialização causal, cooperação eficaz e transferência dependem de experimentos. |
| 23. Distribuição e ecossistema | CLI, inicializador, galeria, bundles portáteis, backup/restore, manifesto e SBOM; testes de bundle e integridade. | **Ferramentas implementadas em parte.** APK debug não é release; assinatura, publicação e inventário nativo real pendentes. |
| 24. Android | App Kotlin/Compose, Chaquopy, ponte JSON, editor, laboratório, serviço em primeiro plano, perfis móveis e workflow APK. | **Build debug validado em CI histórico; integração Android parcial.** JUnit/Kotlin é executado em modo informativo e não bloqueante; instrumentação, instalação e validação física permanecem pendentes; sem release publicada nesta fotografia. |

## Auditoria em andamento das Fases 11–13

### Fase 11 — cérebro neural

Documento: [AUDIT_PHASE11_NEURAL_BRAIN_VALIDATION_2026-12-06](AUDIT_PHASE11_NEURAL_BRAIN_VALIDATION_2026-12-06.md).

- **Validado tecnicamente:** cálculo, dimensões, inicialização determinística, clone/mutação, topologias, snapshots, persistência, inspeção e compatibilidade com sensores/ações no caminho auditado.
- **Evidência local executada:** 22 + 71 + 74 testes direcionados aprovados; estes resultados são locais e não são evidência de CI.
- **Validado parcialmente:** o cérebro é agnóstico a B e o executor padrão remove `GoalVectorSensor`, mas a API de configuração de baixo nível ainda permite construir/restaurar esse sensor. Não há comprovação de invariância global para configurações arbitrárias.
- **Não validado:** Android, aparelho, benchmark e aprendizagem comportamental.

### Fase 12 — aprendizado individual

Documento: [AUDIT_PHASE12_INDIVIDUAL_LEARNING_VALIDATION_2026-12-06](AUDIT_PHASE12_INDIVIDUAL_LEARNING_VALIDATION_2026-12-06.md).

- **Validado tecnicamente:** registro de experiência, associação ação/consequência, memória, persistência, recuperação, retenção técnica, planejamento e isolamento nos caminhos cobertos.
- **Evidência local executada:** 393 testes direcionados e 19 subtests aprovados; estes resultados são locais e não são evidência de CI.
- **Validado parcialmente:** reutilização de estratégias e consulta de conhecimento são exercitadas, mas não comprovam competência em tarefa nova.
- **Pendente:** experimento controlado de aprendizagem, retenção comportamental, transferência, Android, aparelho e benchmark.

### Fase 13 — população

Documento: [AUDIT_PHASE13_POPULATION_VALIDATION_2026-12-06](AUDIT_PHASE13_POPULATION_VALIDATION_2026-12-06.md).

- **Validado tecnicamente:** criação, isolamento, IDs/seeds, lockstep, cooperação, reprodução nos cenários cobertos, checkpoints, recuperação e limites de execução.
- **Evidência local executada:** 285 resultados aprovados nos comandos direcionados, com sobreposição entre conjuntos, e 4 subtests; estes resultados são locais e não são evidência de CI.
- **Validado parcialmente:** execução cooperativa/threads e proteção do caminho padrão contra B; não há benchmark de desempenho nem invariância para configurações arbitrárias de sensores.
- **Pendente:** melhoria sustentada entre gerações, aprendizagem coletiva, retenção/transferência, Android, aparelho e benchmark físico.

## Revisão final das Fases 1–13

Relatório: [AUDIT_FINAL_REPORT_PHASES_1_13_2026-12-06](AUDIT_FINAL_REPORT_PHASES_1_13_2026-12-06.md).

As Fases 11–13 têm branches e commits próprios publicados. As branches identificáveis das Fases 3–10 foram confirmadas remotamente. Não foram encontrados no material disponível nomes/commits verificáveis para as Fases 1–2; essa ausência permanece registrada, sem invenção de evidência. Nenhuma fase anterior foi reaberta. CI geral e merge continuam aguardando autorização explícita.

## Evolução F1 confirmada

| Submódulo | Estado |
|---|---|
| F1.A.1 — contrato de fitness estável | Integrado na `main`; score bruto preservado e chave estável documentada. |
| F1.A.3 — métrica reavaliável | Integrada; `ranking_mode="stable"` usa conclusão e evidências locais do episódio, sem distância até B; `score` permanece padrão histórico. |
| F1.A.4 — elitismo alinhado ao ranking | Regressão integrada; elite segue a ordenação ativa e não sofre mutação. |

Detalhes: [F1.A.1](F1A1_STABLE_FITNESS.md), [F1.A.3](F1A3_REEVALUABLE_SELECTION.md), [F1.A.4](F1A4_STABLE_ELITISM.md). O próximo submódulo após F1.A.4 ainda não foi definido.

## Evidência CI mais recente disponível

- [Commit `ad11534`](https://github.com/Kyra2214/NeuralLinkGame/commit/ad11534d883245fc02cfbc304526091faccbb3a3) — evidência histórica, não o commit atual da fotografia.
- [GitHub Actions 47541420431](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47541420431): conclusão `success`.
- Resultado da suíte: **662 testes Python e 14 subtests aprovados em 17,18 s**.
- O workflow executou `PYTHONPATH=src python -m pytest -q -rs`, compilou `:app:assembleDebug` e publicou `NeuralLinkGame-debug-apk`.
- O workflow atual executa JUnit/Kotlin em modo informativo e não bloqueante; não executa testes instrumentados, instalação em aparelho, benchmark físico ou release.
- APK debug é artefato temporário de CI, não aplicativo publicado.

## Configuração Android observada

| Item | Valor |
|---|---|
| Android Gradle Plugin | 8.7.3 |
| Kotlin | 2.0.21 |
| Chaquopy | 17.2.0 |
| Python embarcado | 3.13 |
| Gradle do workflow | 8.14.8 |
| Java | 17 |
| compileSdk / targetSdk | 35 / 35 |
| minSdk | 24 |

## Regras de manutenção

1. Atualizar data e commit de referência antes de alterar a matriz.
2. Vincular conclusões a arquivos de implementação, testes e evidência concreta.
3. Separar teste existente de teste executado; CI de validação física.
4. Registrar experimentos com seed, fase, população, parâmetros e resultados.
5. Não transformar pendência histórica em tarefa atual sem conferir o código.
6. Preservar registros antigos para rastreabilidade, sem apresentá-los como estado atual.
