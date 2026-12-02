# NeuralLinkGame: retomada de sessão

> **Regra inviolável (ler primeiro):** código e documentação não se misturam. Experimentos existem só em documentos; nada de experimento (IDs, perfis, configs, diretórios, comentários) entra em `src/`, `tests/`, `scripts/` ou `android/`. Verificar com `python scripts/check_code_docs_separation.py` antes de cada checkpoint.

**Atualizado em:** 2026-12-02 (CP-048)
**Branch autorizada:** main  
**Trabalho atual:** implementação diretamente no GitHub, sem ZIP. Último commit publicado deste checkpoint: `3c324eb4bdd31b19b525427135dda2f40e20766c`.

## Estado real do roadmap

- Repositório: `Kyra2214/NeuralLinkGame`; roadmap oficial: `docs/ROADMAP.md`, fases 0 a 24.
- Fase 0: especificação documental concluída.
- Fases 1 a 19: implementação-base escrita em diferentes graus; integração e validação final permanecem pendentes. Fases 16 a 19 possuem subsistemas escritos/conectados, sem validação de execução.
- Fase 15: parcial. CP-047 isolou a consulta episódica por indivíduo e tornou a memória coletiva não diretiva, preservando evidências completas para auditoria. CP-048 ampliou o Observatório para ler o `record_json` durável de cada episódio e exibir observações, ações, eventos, traces neurais, métricas, resultados e estados inicial/final com filtros por indivíduo/geração/episódio. Testes escritos, NÃO executados. Validação final permanece pendente.
- Fase 20: parcial. BodyProfile, corpo retangular experimental, RectangleCollider, ação diferencial, sensor de dimensões, adaptação da interface neural, snapshots schema 2 e colisões mistas estão escritos. SkillTransferRegistry avalia elegibilidade entre perfis, sem transferência automática de pesos/políticas. Novos corpos permanecem fora do escopo até validação dos fundamentos.
- Fase 21: parcial. Scanner JSON somente leitura, PhaseValidator, verificação estrutural SQLite, auditoria lógica da memória coletiva, backup ZIP com manifesto/SHA-256, snapshot SQLite consistente, limites configuráveis por arquivo/total e rejeição de symlinks, restauração conservadora, diário de execução e recuperação por checkpoint de fronteira foram implementados. Sweep-and-prune AABB, ExecutionBudget e BinaryArtifactVerifier com manifesto SHA-256 para arquivos binários selecionados estão escritos. `ExecutionBudget.max_memory_bytes` amostra RSS/Working Set antes e depois de cada tick e aborta a geração se o teto operacional for excedido; isso não é uma quota rígida do kernel. Benchmarks reais, quota rígida de RAM imposta pelo sistema operacional e migrações adicionais continuam pendentes.
- Fase 22: implementação integrada em código. Comunicação limitada/TTL, quadro de objetivos compartilhados com leases e commit na fronteira do tick, papéis one-hot, codec neural, lockstep de duas fases, mutação topológica, topologias heterogêneas, ObservationMask, replay/memória controlada, SkillTransferMatrixEvaluator, RoleSpecializationEvaluator e ResearchMatrixRunner estão escritos. ResearchMatrixRunner inclui análise pareada por seed com bootstrap 95% e permutação exata/Monte Carlo; sem correção múltipla e sem alegação causal. MemoryRetentionPolicy filtra consultas por idade, confiança e limite por contexto sem apagar histórico. Os parâmetros de distância máxima de estado do replay agora também são validados na configuração da variante. Especialização causal, consolidação/esquecimento físico, validação empírica da retenção e transferência efetiva dependem de experimentos/decisões. Nenhum experimento foi executado.
- Fase 23: implementação principal avançada. CLI `nlg`/`neural-link-game`, inicializador não destrutivo, entry points, quatro mapas demonstrativos, galeria CLI somente leitura, validação semântica de fases, NLGBundle com manifesto/SHA-256, snapshots SQLite de `knowledge/`, `generations/` e `checkpoints/`, importação sem sobrescrita, backup completo, migrações copy-on-write, restauração em nova pasta, licença MIT, brand SVG, guias e scripts SPDX/release foram adicionados.
- Pendências Fase 23: inventário de bibliotecas nativas por ABI Android; build do APK/AAB, gerar SBOM/checksums e preparar publicação após validação final. O SBOM possui modo `--include-installed` para inventariar as distribuições Python do venv isolado de build. Arquivos externos individuais podem ser selecionados via `--external-file NOME=CAMINHO` e mapeados para `knowledge/external/`; diretórios externos não são varridos automaticamente.
- Percentual global: não calculado. Há módulos parciais e nenhuma validação final.
- Testes: a suíte Python foi executada no CP-041 (394 aprovados, 2 ignorados, 0 falhas, por um executor substituto do pytest; ver `docs/TEST_RESULTS.md`). Nenhuma validação em aparelho Android foi reportada.

## Checkpoints do ciclo atual (commits diretamente no GitHub)

- CP-047 (2026-12-02, commits encadeados na `main`): memória episódica privada; `query_for_agent()` filtra estados, observações brutas, ações, vetores e dados espaciais; replay coletivo desativado; mensagens coletivas sanitizadas na escrita e leitura, inclusive registros antigos; `area-discovery` substituída por `experience-note` sem coordenadas; depósito coletivo sanitiza eventos arquivados e herança. Testes adicionados em `tests/test_collective_memory_boundaries.py`, NÃO executados. Arquivos: `memory/world_knowledge.py`, `memory/collective_memory.py`, `memory/experience_deposit.py`, `engine/episode.py`, `evolution/coordinator.py`, docs e testes. Último commit CP-047: `abd8e429803680a49c6cef27faf81bcfc2e9d2b3`. Próximo: Observatório com histórico completo de cada vida.
- CP-048 (2026-12-02, commits encadeados na `main`): Observatório carrega o histórico completo do banco episódico em modo somente leitura; filtros por indivíduo, geração e episódio; timeline de observações, ações, eventos, traces neurais, estados e resultados. Arquivos: `examples/render_spatial_map.py`, `tests/test_spatial_map_observatory.py`, `docs/SPATIAL_MAP_OBSERVATORY.md`, `docs/ROADMAP.md`, `CHANGELOG.md`. Testes NÃO executados. Último commit CP-048: `3c324eb4bdd31b19b525427135dda2f40e20766c`.
- CP-046 (2026-11-30, um ZIP): M3 e M4 de `docs/CORRECOES_CHAT_E_TURNOS.md`. C3 (remetente guarda antes de publicar; no serviço ao vivo a descoberta já vai ao banco geral pelo classificador), C1 (TTL de 2 rodadas com arquivamento antes de apagar: `configure_message_lifecycle`, ligado no serviço e no exemplo 2+X; conta rodadas, não o `tick` por vida), C2 (2+X em `continuous`, flag `collective_evidence_overlay` mantém a sobreposição somente leitura) e C4 (`read_recent_messages`). Testes escritos e NÃO executados: `tests/test_message_lifecycle.py`; ajustado `tests/test_integration_consolidation.py`. Separação código/documentação verificada. Próximo: M1 (medição antes/depois, V5 só após medir) e validação final; arquivos tocados: `memory/world_knowledge.py`, `engine/episode.py`, `service/core_service.py`, `examples/run_a_to_b_population.py`.

- CP-044/CP-045 (2026-11-30, um ZIP): V1 a V4 do `CORRECOES_CHAT_E_TURNOS.md` (observação reaproveitada, uma leitura do chat por tick, uma consulta por rodada, evidência em lote). Testes escritos e NÃO executados: `tests/test_turn_cost.py`, `tests/test_chat_round_cache.py`. Próximo (feito no CP-046): C3, C1+C2, C4; resta V5 após medição.

- CP-043 (2026-11-30): ponto 5 na tela do app: “Passos por vida” e “Piso de pontuação” no diálogo de criação, `life_policy` no status do serviço (aditivo), política exibida no cartão. 3 testes novos; 57/57 nos conjuntos relacionados. Kotlin NÃO compilado. Próximo: primeiro build, ponto 3 (CI/APK, exige autorização), causa do -1478.

- CP-042 (2026-11-30): tela do app (Kotlin) para os pontos 1 e 2: interruptor “Decisão por chat” no diálogo de criação, `chat_decision` no status do serviço (aditivo), `experiments.learning` consumido no Laboratório (`ui/LearningSection.kt`, `parseLearning`). Seis testes novos em `tests/test_android_ui_contract.py`; 18/18 no arquivo e 52/52 com testes de serviço e separação. Kotlin NÃO compilado. Próximo: `life_policy` na tela, ponto 3 (CI/APK, exige autorização) e o primeiro build.

- CP-041 (2026-11-30): ponto 4 (SQLite): conexão persistente, `synchronous=NORMAL`, uma transação por rodada, contadores (`WorldKnowledgeMemory.stats()`, campo `storage` no quadro ao vivo), `lab/storage_benchmark.py`, `tests/test_world_knowledge_round.py`. Suíte completa executada: 394 passaram, 2 ignorados. Próximo: ponto 3 (CI/APK, exige autorização) e a tela do app (Kotlin).
- CP-040 (2026-11-30): ponto 2 (chat nas decisões): `evolution/brain_upgrade.py`, `PopulationFactory(spatial_chat_decision=...)`, `enable_spatial_chat_decision`, parâmetro `chat_decision` em `experiments.create`/`resume`, `tests/test_chat_decision_compat.py`. Suíte completa EXECUTADA: 380 passaram, 2 ignorados; também provou o piso de pontuação (ponto 5) no serviço. Próximo: ponto 4 (SQLite), depois 3 e a tela do app.
- CP-039 (2026-11-30): ponto 1 (indicadores de aprendizado): `lab/learning_analysis.py`, campos `diagnostics`/`collective_communication` nas gerações gravadas, `experiments.learning`, `tests/test_learning_analysis.py`. Testes executados no CP-040 e passam. Próximo: ponto 2 (chat nas decisões), depois 4 e 3.
- CP-038 (2026-11-30): ponto 5 (política de vida no serviço): `EvolutionCoordinator(life_policy=...)`, aplicação em `begin_generation`, parâmetro `life_policy` em `experiments.create`/`resume`, manifesto, `tests/test_service_life_policy.py`. Testes executados no CP-040 e passam. Próximos (ordem): ponto 1 (indicadores de aprendizado), ponto 2 (chat nas decisões; muda tamanho da entrada da rede), ponto 4 (SQLite em transação por rodada), ponto 3 (CI/APK; exige autorização para executar o workflow).

## Próxima ação

1. CP-048 concluído como implementação escrita: Observatório de vidas com filtros e timeline integral. Não executar testes/builds/benchmarks até a validação final.
2. Reauditar o Roadmap oficial da Fase 2 em diante, em ordem, e implementar a primeira pendência executável ainda não coberta pelo código. Não assumir que fases anteriores estão concluídas apenas porque têm implementação parcial.
3. Percentual global continua não calculado; não declarar conclusão enquanto houver itens [ ], [~], validação final ou dependências físicas pendentes.

## Regras permanentes de desenvolvimento

- Trabalhar somente na branch `main`; não fazer force push nem sobrescrever trabalho.
- Seguir a ordem do roadmap e continuar após cada submódulo/commit.
- Atualizar roadmap, changelog e retomada a cada submódulo.
- Não executar testes, builds ou benchmarks antes da validação final.
- Não declarar funcionamento validado sem execução comprovada.
- Preservar fases, experimentos, snapshots, descobertas e dados.
- Migrações devem ser explícitas, conservadoras e não destrutivas.
- Não remover dados de usuário durante instalação, importação ou atualização.
