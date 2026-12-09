# Módulo 0.23 — reavaliação integrada do portão da Fase 0

**Data:** 2026-12-08  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**HEAD auditado:** `03acdd63309e9844bdf4e6a9e01b68edda75d39d`  
**Escopo:** reavaliar nos caminhos reais os cinco contratos do portão: segredo de B; envelope de evento/experiência; isolamento por experimento; semântica/versionamento; falhas/integridade.

## Decisão

**A Fase 0 permanece aberta.** Nenhum dos cinco contratos foi considerado comprovado de ponta a ponta. As rotas e limites abaixo foram revalidados contra o código presente no HEAD indicado; relatórios anteriores serviram apenas como índice, não como prova. Não foram alterados código, testes, bancos ou históricos nesta unidade.

## Lacunas bloqueadoras confirmadas

1. **Segredo de B:** `PhaseLoader` permite que `allow_goal_guidance=true` construa `GoalVectorSensor` ou proximidade do tipo `goal`; esses sensores entregam direção/distância/proximidade à entrada neural. Restauração de snapshot pode reativá-los com autorização explícita. Os testes atuais demonstram segurança do caminho padrão e bloqueio por omissão, não a proibição universal exigida pelo contrato. A rota concreta está em `src/neural_link_game/engine/phase_loader.py` e `src/neural_link_game/domain/sensors.py`.
2. **Envelope universal:** o caminho gerenciado principal propaga contexto e grava `WorldEvent`, mas `World.emit_event` fornece `PUBLIC` como valor padrão, portanto omitir classificação não falha no modo estrito do barramento. Tipos de alguns campos de envelope não são validados integralmente; importação preserva `record_json` opaco, sem demonstrar validação do envelope interno, versões ou identidades conflitantes; a classificação/proveniência no consumo downstream não foi comprovada universalmente.
3. **Isolamento experimental:** o `CoreService` agora vincula repositórios episódicos/checkpoints/memória coletiva, mas `_new_session()` constrói `WorldKnowledgeMemory` sem `experiment_id`. O isolamento desse banco fica dependente da pasta; a própria reabertura do repositório não verifica namespace. `EpisodeMemoryRepository.export_json()` também não valida as linhas carregadas antes de exportar. Caminhos standalone e legados permanecem permissivos quando não vinculados, conforme a compatibilidade explícita.
4. **Semântica e versionamento:** contratos de sensores/ações existem no domínio, mas `IndividualSnapshot` serializa configurações dos sensores sem incluir os `InterfaceContract`s semânticos; restauração não consegue comparar versões/semântica/unidade/classificação. Mensagens cooperativas usam payload posicional de largura fixa sem identidade/versão semântica do payload e das ações associadas.
5. **Falhas e integridade:** várias falhas têm diagnóstico e recuperação local, mas o journal multi-arquivo pode classificar como `partial` uma rodada válida que só tocou um dos bancos; falhas do `EventBus` são voláteis e não recuperáveis após reinício; e estado temporal ilegível falha a retomada sem fallback demonstrado. A suíte cobre alguns cenários de falha, mas não todos esses limites.

As lacunas acima são bloqueadores do contrato comum, não implementação de aceitação individual ou aprendizagem, que permanece escopo futuro. Não há base para encerrar formalmente a Fase 0, iniciar a Fase 1 ou declarar que todos os itens do backlog precisam ser implementados: cada correção posterior deve ser limitada ao contrato e à evidência que a justifique.

## Evidências executadas na auditoria

- Segredo de B: bateria focada de sensores, exemplos e regressões do objetivo: **72 passed**.
- Envelope/contexto/persistência: bateria direcionada de `test_event_envelope.py`, repositório episódico, `CoreService`, factory/runner cooperativos e recovery: **115 passed**.
- Isolamento: testes dirigidos de repositório episódico, snapshots/checkpoints, `CoreService`, população coletiva e importação: **109 passed**.
- Semântica/versionamento: contratos de interface, snapshots/checkpoints, migrações, codec cooperativo e vazamento de B: **51 passed**.
- Falhas/integridade: despacho, recuperação SQLite e ciclo de mensagens: **26 passed**.

Essas baterias aprovadas comprovam os cenários que exercitam; não removem as lacunas descritas. Nenhum cenário executou alterações destrutivas em dados de experimentos.

## Próxima etapa

Tratar uma lacuna de Fase 0 por módulo, documentando, testando, commitando e enviando cada unidade para esta branch antes de avançar. Prioridade imediata: impedir qualquer sensor neural que revele B, inclusive por autorização genérica explícita e por restauração de snapshot. Reavaliar o portão integrado depois das correções fundamentais; não criar módulos 0.x para dependências da Fase 2 ou posteriores.
