# Correções da Fase 1 — Vazamento da localização de B

**Data:** 2026-12-06  
**Branch:** `fix/audit-findings-2026-12-06`  
**Base auditada:** `36aac7feed1ae6f2dd65fd876f847e5360141c1a`  
**Escopo:** exclusivamente A02, M3-01, M3-02 e A35.

## Objetivo e limite

Esta fase elimina rotas identificadas de exposição da localização de B por sensores, metadata e restauração de snapshots. A branch `audit/second-independent-2026-12-06` não foi modificada, não houve merge na `main` e nenhuma regra oficial do projeto foi alterada.

Não foram alterados pressão exploratória, penalidades, memória/mensagens, ranking/seleção, evolução/genealogia, persistência/checkpoints ou CLI/configurações não relacionadas ao vazamento.

## Correções implementadas

### A35 — autorização em metadata

`PhaseLoader` agora aceita `allow_goal_guidance` somente quando o valor é exatamente `bool`. A ausência do campo equivale a `False`; `False` booleano permanece seguro; strings (`"false"` e `"true"`), números, `None` e outros tipos são rejeitados em vez de serem convertidos por `bool(...)`. Assim, a string textual `"false"` nunca autoriza `GoalVectorSensor`.

### M3-01 — zonas GOAL com tipo textual alternativo

Foi centralizado o reconhecimento semântico de GOAL: entidade com tipo `goal` ou entidade que possui `CircularZone(kind=ZoneKind.GOAL)`. `RaySensor` e `ProximitySensor` descartam essa entidade antes de produzir distância, categoria ou hit, independentemente do `entity_type` textual. Zonas não-GOAL continuam sendo alvos legítimos.

### M3-02 — restauração de snapshots

`IndividualSnapshot.from_dict`, `instantiate` e `_sensor_from_dict` agora têm autorização contextual explícita, estritamente booleana, com padrão seguro `False`. Snapshots/configurações que contenham `goal_vector` são rejeitados por padrão durante a desserialização e durante a instanciação. A restauração autorizada exige `allow_goal_guidance=True` nos dois pontos relevantes; autorizar somente a desserialização não basta para instanciar o sensor.

Configurações legadas de sensores não privilegiados, como `{"type": "rays"}`, continuam desserializáveis.

### A02 — caminhos alternativos e cenário normal A→B

Foram cobertos os caminhos de criação por metadata da fase, criação direta por configuração, desserialização e instanciação de snapshot, além de raio e proximidade. O caminho normal A→B continua carregando sensores não privilegiados e observando o mundo sem `GoalVectorSensor`.

## Testes adicionados

Arquivo: `tests/test_phase1_goal_leakage_regressions.py`.

Cobertura incluída:

1. bloqueio de `GoalVectorSensor` sem contexto autorizado;
2. restauração autorizada somente com booleano explícito e contexto completo;
3. metadata `False` booleano;
4. metadata `"false"` textual;
5. metadata ausente;
6. metadata com tipos inválidos;
7. snapshot contendo sensor proibido;
8. desserialização de configuração antiga não privilegiada;
9. zona GOAL com tipo textual alternativo;
10. `RaySensor` diante de zona GOAL;
11. caminhos alternativos de criação/restauração;
12. cenário A→B sem sensor privilegiado e com observação de dimensão estável.

## Validação executada

- `git diff --check` — passou.
- `PYTHONPATH=src /tmp/neural-link-game-test-venv/bin/python -m pytest -q tests/test_phase1_goal_leakage_regressions.py tests/test_world_boundary_sensor.py tests/test_ray_sensor_geometry.py tests/test_semantic_knowledge.py` — **41 passed, 5 subtests passed**.
- `PYTHONPATH=src /tmp/neural-link-game-test-venv/bin/python -m pytest -q` — **2226 passed, 33 subtests passed** em 63,42 s.

O ambiente de teste foi instalado em `/tmp`, fora do repositório; nenhum artefato de dependência foi adicionado ao projeto.

## Classificação dos achados

| Achado | Status | Evidência |
|---|---|---|
| A02 — exposição de B por sensores e caminhos alternativos | **Corrigido** | Filtros semânticos em raio/proximidade, autorização estrita, snapshots fail-closed e regressões integradas. |
| M3-01 — zona `GOAL` com tipo textual alternativo no raio | **Corrigido** | `RaySensor` reconhece `CircularZone.kind == ZoneKind.GOAL` antes de preparar geometria. |
| M3-02 — snapshot reativando `GoalVectorSensor` | **Corrigido** | Desserialização e instanciação exigem autorização contextual explícita; padrão é rejeitar. |
| A35 — metadata textual habilitando sensor privilegiado | **Corrigido** | Somente `type(value) is bool`; strings e tipos inválidos não são convertidos. |

Não foram encontrados, durante esta fase, motivos para ampliar o escopo. Qualquer achado fora dos quatro itens acima permanece fora da Fase 1.

## Integridade e encerramento

A branch de auditoria permanece baseada no SHA `36aac7feed1ae6f2dd65fd876f847e5360141c1a` e não recebeu alterações. A `main` não foi modificada. Após a revisão final e o commit, esta fase será encerrada; a Fase 2 não será iniciada sem autorização expressa.
