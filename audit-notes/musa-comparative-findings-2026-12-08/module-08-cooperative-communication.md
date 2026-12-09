# Módulo 08 (H) — Comunicação cooperativa sem canal opaco para B

**Data:** 2026-12-08
**Branch de trabalho:** `fix/musa-comparative-findings-2026-12-08`
**Base:** auditoria comparativa de 2026-12-08, §3.1 (achado cooperativo), §6, §11 item 8; frente 05
**Commit correspondente:** `f9b3c97a9e09a410995fcb6de72110065d78f0b8` (push único final, módulos 02–08, 2026-12-08)

## Problema original

O achado comparativo dizia: "Payload cooperativo opaco | PENDENTE |
Contrato verifica versão/largura/texto livre; nada impede codificar B
nos floats". A auditoria do módulo confirmou três buracos concretos:

- **Contrato opcional.** `payload_contract` era `None` por padrão em
  `TeamMessage` e em `TeamCommunicationBus.publish`, e
  `CooperativeDecisionCodec.encode_observation` só recusava quando o
  contrato era não-`None` e diferente — `None` era aceito em silêncio.
  Qualquer produtor podia enviar um `tuple[float, ...]` sem declarar o
  que cada dimensão significa, e qualquer consumidor o lia como entrada
  neural. Dois testes existentes consagravam esse caminho legado
  (`test_legacy_message_without_contract_remains_explicitly_decodable` e
  `test_v1_bus_snapshot_loads_messages_as_legacy`).
- **Contrato sem dimensões.** O contrato declarava só `id`/`version`/
  `width`/`semantics` ("saída cooperativa numérica ordenada por
  dimensão") — um rótulo genérico que não diz o que cada dimensão é.
  Dois codecs com a mesma largura e o mesmo texto livre eram
  indistinguíveis, qualquer que fosse o significado real dos floats.
- **Direção por oferta apenas pendente.** `_spatial_chat_decision_features`
  (`engine/episode.py`) alimentava o cérebro com a direção normalizada
  até a célula da oferta de mapa pendente — `(1.0, dx/width, dy/height)`
  — para QUALQUER oferta, sem aceitação e sem checagem de segredo. O
  módulo 04 tinha guardado `accept_collective_map_message` (a aceitação
  explícita recusa célula secreta), mas não as features calculadas a
  cada tick a partir de ofertas apenas pendentes.
  `_spatial_offer_context_features` tinha o mesmo problema na forma de
  distância normalizada até a célula ofertada. A auditoria também
  estabeleceu que `_pending_collective_map_messages` nunca é populado
  por código de produção (só por testes, por injeção direta) — o canal
  está adormecido, mas o caminho existe e é alcançável por qualquer
  produtor futuro; fechar as features é defesa em profundidade do
  mesmo canal.

O que a auditoria NÃO encontrou: `roles.py` é só medição descritiva de
desempenho de papéis (nenhum canal de B); `SharedObjectiveBoard`
carrega só IDs de objetivo, sem coordenadas; `send_collective_chat`
restringe os tipos de mensagem e exige payload estruturado; o histórico
de chat (`collective_chat_history`/`_collective_chat_knowledge`) só é
lido dentro do episódio para diagnóstico — o único caminho do chat até
o cérebro são as features de oferta, agora guardadas.

## Causa técnica

O canal cooperativo era declarado por largura, não por significado: sem
contrato obrigatório e sem dimensões declaradas, não havia nada para
vincular emissor e receptor; e as features de chat liam a oferta
pendente antes de qualquer decisão de aceitação.

## Solução implementada

### 1. Contrato obrigatório — não existe mensagem sem semântica declarada

`cooperation/team.py`: `_validate_payload_contract` (nova função de
validação, ponto único) e `TeamMessage.__post_init__` passam a exigir o
contrato: `None` é recusado com `ValueError`. A validação exige
`version == 1`, `width == len(payload)`, semântica não vazia e
`dimensions` — uma lista com um rótulo não vazio por float. O `publish`
do bus mantém o parâmetro opcional na assinatura (para que a recusa
seja um `ValueError` da camada de validação, não um `TypeError`), mas
`None` é recusado na construção da mensagem. Snapshots com mensagem
sem contrato não carregam mais (`from_snapshot` constrói a mensagem e
a validação recusa).

### 2. Dimensões declaradas, com rótulos que não podem denotar segredo

`memory/access_policy.py` ganhou o alias público `MISSION_SECRET_KEYS`
(o mesmo conjunto do módulo 01 — não há uma segunda denylist) e
`label_denotes_secret(label)`: quebra o rótulo em tokens (separadores,
`_` e fronteiras camelCase) e confere cada token e o rótulo inteiro
contra o conjunto. `"goal_direction"`, `"goalDirection"`,
`"target_x"`, `"direction"` denotam segredo; `"cooperative_signal_0"`,
`"explore"`, `"teammate_status"` não.

`_validate_payload_contract` recusa qualquer rótulo de dimensão — e a
própria semântica livre — que denote segredo. Um canal não pode
*declarar* que carrega B. O trade-off é documentado: um rótulo como
`"teammate_direction"` também é recusado (o token `direction` não
distingue o alvo), e sinais legítimos aprendidos usam os rótulos
genéricos — que são a declaração honesta para um protocolo aprendido.

`cooperation/codec.py`: `CooperativeDecisionCodec` ganhou
`payload_dimensions` (opcional). O padrão é o rótulo honesto de
protocolo aprendido — `cooperative_signal_0..N` — porque o cérebro
decide o que emitir e inventar um significado seria ficção. Dimensões
declaradas passam pela mesma validação (comprimento, rótulos não
vazios, sem segredo). `payload_contract` inclui agora `"dimensions"`, e
`encode_observation` exige igualdade **exata** com o contrato do codec
— inclui as dimensões — recusando mensagem sem contrato ou com
contrato diferente, sem decodificar. `publish_outputs` já publicava
com o contrato do codec, agora dimensionado.

### 3. Features de oferta de mapa nunca apontam para célula secreta

`engine/episode.py`: novo `_first_offer_without_secret()` — primeira
oferta pendente cuja célula não é secreta (usa o `_secret_cells()` do
módulo 04). `_spatial_chat_decision_features` passou a usá-la: só
oferta secreta pendente → `(0.0, 0.0, 0.0)` e nenhum `_viewed_offer_id`;
com oferta legítima junto, as features apontam para a legítima.
`_spatial_offer_context_features` ganhou a guarda de defesa em
profundidade: se a oferta em vista for de célula secreta, devolve
zeros (só a contagem de pendentes, que não revela onde B está).
A semântica de `pending_collective_map_messages()` e de
`accept_collective_map_message` (módulo 04) não mudou: a oferta secreta
continua pendente e descartável, só nunca vira entrada neural.

## Arquivos alterados/criados

| Arquivo | Alteração |
|---|---|
| `src/neural_link_game/memory/access_policy.py` | `MISSION_SECRET_KEYS` (alias público) e `label_denotes_secret()` |
| `src/neural_link_game/cooperation/team.py` | `_validate_payload_contract`; contrato obrigatório em `TeamMessage` |
| `src/neural_link_game/cooperation/codec.py` | `payload_dimensions` (+ padrão honesto), contrato com dimensões, igualdade exata no `encode_observation` |
| `src/neural_link_game/engine/episode.py` | `_first_offer_without_secret()`; features de oferta pulam célula secreta |
| Testes atualizados (mudança de comportamento intencional) | `test_team_bus_and_board.py`, `test_team_cooperation.py`, `test_cooperative_codec_edges.py`, `test_cooperative_decision_codec.py`, `test_cooperative_payload_contract.py` — publicações passaram a declarar contrato; o teste de payload curto agora afirma recusa por contrato (não mais preenchimento com zeros); os dois testes de legado sem contrato viraram testes de recusa |
| `tests/test_musa_cooperative_vectors.py` | **criado** — 9 testes |
| `audit-notes/musa-comparative-findings-2026-12-08/module-08-cooperative-communication.md` | **criado** — este documento |

## Testes novos

`tests/test_musa_cooperative_vectors.py` — 9 testes:

1. Publicar sem contrato é recusado.
2. Contrato com rótulo de dimensão que denota segredo é recusado
   (`goal_direction`, `goalDirection`, `target_x`, `distance_to_goal`,
   `teammate_direction`); a semântica livre também não pode declarar
   segredo.
3. Contrato sem dimensões, com contagem divergente ou com rótulo vazio
   é recusado.
4. `label_denotes_secret` por tokens (inclui camelCase; não marca
   `cooperative_signal_0`, `explore`, `teammate_status`).
5. O codec declara as dimensões padrão, publica com elas, e o encode
   recusa mesma largura com rótulos diferentes.
6. O codec recusa dimensões declaradas secretas ou com contagem
   divergente; aceita dimensões legítimas declaradas.
7. Troca cooperativa legítima continua funcionando de ponta a ponta
   (scout → carrier, payload decodificado no encode).
8. Oferta de célula secreta apenas pendente nunca vira entrada neural
   (direção `(0,0,0)`, distância `0.0`).
9. Com oferta secreta e legítima pendentes juntas, as features usam a
   legítima (direção e distância não nulas).

## Testes executados

Ambiente: venv `/home/hatch/workspace/nlg-musa-venv/bin/python`,
`PYTHONPATH=src`, na worktree.

```text
PYTHONPATH=src python -m pytest -q tests/test_musa_cooperative_vectors.py
# 9 passed
PYTHONPATH=src python -m pytest -q
# 2404 passed, 33 subtests passed
```

Suíte completa após o módulo 08: 2.404 passed (base do módulo 07:
2.395 + 9 novos), 33 subtests, 0 falhas. Durante o módulo, dois
ajustes foram do próprio trabalho: o `publish` do bus voltou a aceitar
o parâmetro ausente para recusá-lo com `ValueError` (em vez de
`TypeError` de argumento faltante), e o teste de remetente único com
bus simulado passou a carregar o contrato do codec na mensagem simulada.

## Limitações restantes

1. **Esteganografia aprendida é estaticamente indecidível.** O cérebro
   decide o que emitir; nenhum teste estático impede que ele *aprenda*
   a codificar algo nos floats que controla. O que o sistema garante é
   que o canal é declarado, vinculado (igualdade exata de contrato) e
   auditável, que nenhum dado privilegiado entra nele (módulos 00–07:
   o cérebro nunca recebe B como entrada, então não pode copiá-lo — só
   poderia inferi-lo por exploração legítima), e que nenhum contrato
   pode declarar que carrega B. Eliminar a comunicação aprendida
   eliminaria a cooperação; a linha desenhada aqui é: canal declarado
   e vinculado, nunca opaco.
2. **Rótulos genéricos não provam significado.** O rótulo padrão
   (`cooperative_signal_i`) declara honestamente que o significado é
   aprendido; ele não verifica o que o cérebro de fato codifica. É a
   declaração possível para um protocolo aprendido.
3. **O canal de ofertas de mapa está adormecido em produção.**
   `_pending_collective_map_messages` nunca é populado por código de
   produção (só por injeção direta em testes). A guarda nas features é
   defesa em profundidade: se um produtor futuro popular o canal, a
   célula secreta continua sem virar entrada neural.
4. **O vocabulário de papéis não entra no contrato do payload** (limite
   já registrado no módulo 07): dois codecs com o mesmo formato mas
   vocabulários diferentes compartilham o mesmo contrato de payload. A
   troca de vocabulário continua sendo um acordo de população, imposto
   pelo coordenador que constrói codec e cérebro juntos.
