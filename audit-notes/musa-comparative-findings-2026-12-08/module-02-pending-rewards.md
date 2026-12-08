# Módulo 02 (B) — `pending_rewards()` não expõe informação privilegiada

**Data:** 2026-12-08
**Branch de trabalho:** `fix/musa-comparative-findings-2026-12-08`
**Base:** auditoria comparativa de 2026-12-08, §3.1 (F6), §6, §11 item 4; frente 01 (F6, F7, F18); relatório do módulo 01 (dependência registrada)
**Commit correspondente:** `f9b3c97a9e09a410995fcb6de72110065d78f0b8` (push único final, módulos 02–08, 2026-12-08)

## Problema original

`CollectiveMemory.pending_rewards()` devolvia o payload de evidência
completo, sem sanitização (`memory/collective_memory.py:710-727` na base):
a sonda P2b da auditoria comparativa provou que duas fontes registrando
`phase-solution` com `consequence` contendo `cell: {x:7, y:200}`,
`goal_distance: 5` e `next_observation: [0.1, 0.2, 0.3]` faziam
`pending_rewards()` devolver tudo — `state`, `action`, `cell`,
`goal_distance`, `next_observation` — sem passar por nenhum filtro. O
teste existente `tests/test_integration_consolidation.py:157` afirmava
`payload["consequence"]["cell"] == {"x": 7, "y": 200}`: a exposição de
coordenadas era comportamento **consagrado por teste**, não acidente.

Além disso, o segundo consumidor (`_apply_pending_discovery_rewards`, em
`examples/run_a_to_b_population.py`) lia `payload.consequence.cell` e a
persistia no log append-only de recompensas tardias — um artefato que
sobrevive ao episódio e poderia realimentar gerações futuras.

## Causa técnica

`pending_rewards()` era tratado como caminho interno do avaliador, mas
devolvia o payload bruto do banco sem distinguir "recompensa usada pelo
avaliador" de "evidência entregue". Os consumidores de produção só usam
os campos de contabilidade (record_id/individual_id/episode_id/tick/
amount/discovery_id); ninguém precisava do payload — exceto o log, que
o usava para persistir a célula.

## Solução implementada

### 1. `pending_rewards()` entrega a visão sanitizada

`src/neural_link_game/memory/collective_memory.py`: o payload agora é
`sanitize_for_agent(json.loads(payload_json))` — a política única do
módulo 01. O payload completo continua no banco (acervo de auditoria de
fidelidade total, com namespace de experimento; a exportação/importação
não foi alterada). A distinção é: **armazenamento mantém a evidência
completa; entrega sanitiza**. A recompensa em si (o escalar `amount`,
+2 por descoberta validada) sobrevive intacta — é o sinal do avaliador,
não informação sobre B.

### 2. O log de recompensas não persiste mais a célula

`src/neural_link_game/examples/run_a_to_b_population.py`:
`_apply_pending_discovery_rewards` deixou de extrair
`payload.consequence.cell` e a chave `"cell"` saiu da linha do log. O log
registra só contabilidade (event/record_id/individual_id/episode_id/
tick/delta/discovery_id).

### 3. Dois testes existentes atualizados como correção pretendida

Estes dois testes afirmavam o comportamento proibido; foram atualizados
com a justificativa documentada no próprio teste, não para mascarar
falha:

- `tests/test_integration_consolidation.py:157`: a asserção da célula
  virou asserção de ausência (`state`/`action` fora do payload, nenhuma
  `"cell"` no JSON, `amount == 2` preservado).
- `tests/test_example_run_a_to_b_helpers.py` (log de recompensa): o
  dicionário esperado perdeu a chave `"cell"`.

Nenhum outro teste existente foi alterado. Os demais consumidores de
`pending_rewards()` (coordenador e testes de validação/importação) só
usam campos de contabilidade e passaram sem alteração.

## Arquivos alterados/criados

| Arquivo | Alteração |
|---|---|
| `src/neural_link_game/memory/collective_memory.py` | `pending_rewards()` sanitiza o payload com `sanitize_for_agent` |
| `src/neural_link_game/examples/run_a_to_b_population.py` | log de recompensa tardia sem a célula |
| `tests/test_musa_pending_rewards.py` | **criado** — 6 testes de regressão |
| `tests/test_integration_consolidation.py` | asserção da célula → asserção de ausência (correção pretendida) |
| `tests/test_example_run_a_to_b_helpers.py` | dicionário esperado do log sem `"cell"` (correção pretendida) |
| `audit-notes/musa-comparative-findings-2026-12-08/module-02-pending-rewards.md` | **criado** — este documento |

## Testes novos

`tests/test_musa_pending_rewards.py` — 6 testes:

1. `pending_rewards()` nunca expõe campos privilegiados (sonda P2b:
   `state`/`action`/`cell`/`goal_distance`/`next_observation` ausentes;
   contabilidade intacta).
2. Conhecimento público (`lesson`/`result`) continua fluindo no payload
   sanitizado.
3. Campos desconhecidos com coordenadas (`target_location`, `hint`,
   `destino`) não atravessam.
4. `pending_rewards()` e `query_for_agent` concordam (mesma política nos
   dois caminhos de entrega).
5. O log de recompensas não persiste célula (só as 7 chaves de
   contabilidade).
6. A recompensa de vitória não injeta conhecimento privilegiado herdável
   (o escalar +2 sobrevive; nenhuma chave do payload aponta para B).

## Testes executados

Ambiente: venv `/home/hatch/workspace/nlg-musa-venv/bin/python`,
`PYTHONPATH=src`, na worktree.

```text
PYTHONPATH=src python -m pytest -q tests/test_musa_pending_rewards.py \
    tests/test_collective_discovery_two_source_validation.py \
    tests/test_collective_memory_import_validation.py \
    tests/test_example_run_a_to_b_helpers.py \
    tests/test_integration_consolidation.py \
    tests/test_musa_collective_sanitization.py
# 88 passed
```

Suíte completa será rodada ao final de todos os módulos (plano de push
único). Durante este módulo, 3 falhas iniciais foram erros meus nos
próprios testes novos (retorno de `classify_and_record` para a segunda
fonte, substring `"state"` casando com `"phase_state"`, `"7"` casando
com o hash do `record_id`) — corrigidas nos testes, sem tocar no código
de produção para acomodá-los.

## Limitações restantes

1. **Origem do `next_observation` intacta** (`episode.py:821-828`):
   a `phase-solution` continua guardando a observação da vitória na
   `consequence`. A entrega está fechada aqui e no módulo 01; a remoção
   na origem é do módulo 03 (C).
2. **`search()` e `export_json()` continuam devolvendo o payload
   completo.** São caminhos de auditoria/administração restritos ao mesmo
   experimento (decisão do módulo 01, mantida): o armazenamento mantém a
   evidência; a entrega sanitiza. O `lab/dashboard.py` lê `reward_claim`
   do acervo exportado, não do caminho de entrega a agentes.
3. **Célula-objetivo herdada pelo mapa espacial** (F8) não foi tocada;
   é do módulo 04 (D).
4. A recompensa +2 por descoberta validada continua sendo um sinal do
   avaliador atrelado ao sucesso; a distinção entre "resultado da
   missão" e "conhecimento para resolver a missão" é preservada pelo
   fato de o payload entregue não conter nada utilizável para localizar
   B — mas o escalar em si continua informando *que* houve sucesso.
