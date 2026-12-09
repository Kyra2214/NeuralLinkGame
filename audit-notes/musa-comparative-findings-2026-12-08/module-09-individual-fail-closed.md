# Módulo 09 — INDIVIDUAL e classes desconhecidas com falha segura

**Data:** 2026-12-08
**Branch de trabalho:** `fix/musa-comparative-findings-2026-12-08`
**Base:** auditoria comparativa de 2026-12-08; frentes F4/F5/F11 (sanitização
unificada do módulo 01 e `AccessClass` do módulo 06)
**Commit correspondente:** `077d22ed071a8b4b5d7b8e0d5d83defed242ba96` (push único final, módulos 09–12, 2026-12-08)

## Problema original

Dois vazamentos no sanitizador unificado do módulo 01
(`src/neural_link_game/memory/access_policy.py`):

1. **INDIVIDUAL fora do conjunto restrito.** `_RESTRICTED_CLASSES`
   continha só `RESTRICTED`, `MISSION_SECRET`, `DEBUG`. Um payload marcado
   `access_class=INDIVIDUAL` atravessava `sanitize_for_agent()`: o marcador
   era removido e o conteúdo permanecia, entregue a outro agente. A
   publicação no chat já exigia `recipient_id` para o envelope `INDIVIDUAL`
   (`WorldKnowledgeMemory._validate_access_class`) e a leitura já filtrava
   por destinatário (`read_messages`/`_read_messages_cached`), mas o
   marcador *dentro do payload* não passava por nenhuma dessas checagens —
   e linhas legadas no SQLite (sem validação de publicação) com envelope
   `INDIVIDUAL` transmitido (`recipient_id` nulo) eram visíveis a todos.
2. **Marcador inválido tratado como "sem marcador".**
   `_access_marker_class()` devolvia `None` quando `AccessClass(...)`
   levantava `ValueError`, e `classify_field()`/`classify_payload()`
   tratavam `None` como "sem marcador" e caíam no padrão `PUBLIC`. Um erro
   de digitação (`"misson_secret"`) ou uma classe futura não reconhecida
   (`"top_secret_2077"`) perdia a classificação silenciosamente — falha
   aberta.

## Causa técnica

O sanitizador não tinha noção de destinatário/proprietário: a decisão de
entrega era só por classe, e `INDIVIDUAL` não era uma classe de bloqueio
porque, em tese, o conteúdo pertence a alguém — mas ninguém dizia a quem.
E a função de leitura do marcador usava o mesmo valor (`None`) para dois
estados distintos — "ausente" e "inválido" — colapsando a distinção que a
falha fechada exige.

## Solução implementada

### 1. Uma única função de decisão de entrega — `is_deliverable()`

`access_policy.is_deliverable(access_class, *, owner_id, recipient_id)` é
a regra única, usada pelo sanitizador e pelos caminhos de leitura do chat:

- `PUBLIC`: entregável a qualquer destinatário.
- `INDIVIDUAL`: entregável só ao próprio indivíduo — `owner_id` e
  `recipient_id` precisam ser ambos conhecidos e iguais. Sem prova de
  propriedade (qualquer um ausente, ou diferentes), **não** é entregável.
- `RESTRICTED`/`MISSION_SECRET`/`DEBUG`: nunca entregáveis a um agente.

### 2. Contexto de entrega no sanitizador

`sanitize_for_agent(value, *, recipient_id=None, owner_id=None)`:

- Dicionário com marcador `INDIVIDUAL` só entrega o conteúdo quando
  `owner_id == recipient_id` (ambos conhecidos); caso contrário o
  dicionário é descartado inteiro. Sem contexto — o padrão — bloqueia.
- O contexto é propagado na recursão, de modo que dicionários `INDIVIDUAL`
  aninhados obedecem à mesma regra.
- Chamadores que conhecem o destinatário passam o contexto; chamadores
  sem contexto ficam no comportamento seguro (ver §"Chamadores").

### 3. Marcador inválido: falha fechada, com semântica documentada

- `_access_marker_class()` agora é tri-estado: devolve `None` (sem
  marcador), a classe (marcador válido) ou a sentinela
  `_INVALID_ACCESS_MARKER` (marcador presente mas inválido — erro de
  digitação, tipo não textual ou classe desconhecida). A chave do marcador
  é comparada normalizada (`Access_Class` vale), como o resto do
  sanitizador.
- **Semântica exata do descarte:** o dicionário que carrega o marcador
  inválido (ou restrito, ou `INDIVIDUAL` não entregável) é descartado
  inteiro — `sanitize_for_agent()` devolve `{}` para ele; quando ele é o
  valor de um campo de outro dicionário, o campo é removido por inteiro;
  quando é elemento de uma lista, vira `{}` no lugar (a forma da lista é
  preservada). O marcador `access_class` nunca sobrevive na saída.
- `classify_field()`/`classify_payload()` com marcador inválido devolvem
  `MISSION_SECRET` (a classe mais restritiva), nunca `PUBLIC`.

### 4. Chat: mesma regra no envelope e no payload

`WorldKnowledgeMemory` reutiliza `is_deliverable` nos dois lados:

- **Leitura** (`read_messages`, `read_recent_messages`,
  `_read_messages_cached`): a checagem de destinatário existente foi
  preservada e estendida com a classe do envelope, no auxiliar
  `_envelope_visible_to_reader()`: a linha precisa ser dirigida ao leitor
  (ou transmitida) **e** a classe do envelope precisa permitir a entrega.
  Uma classe de envelope desconhecida (linha legada) é falha fechada — a
  linha fica invisível, até para o destinatário. `INDIVIDUAL` transmitido
  (sem destinatário) não é visível a ninguém. O SQL continua pré-filtrando
  só o endereçamento; a decisão de classe é feita em Python pela função
  única.
- **Entrega do payload** (`_message_from_tuple`, `read_messages`,
  `read_recent_messages`): o sanitizador recebe
  `recipient_id=reader_id, owner_id=<recipient_id da linha>` — o
  destinatário do envelope é o dono do conteúdo `INDIVIDUAL`.
- **Publicação** (`_validate_message`): o sanitizador recebe
  `recipient_id=recipient_id, owner_id=recipient_id` do envelope. Uma
  transmissão cujo conteúdo seja só `INDIVIDUAL` fica vazia após
  sanitizar e continua sendo rejeitada com `ValueError("A mensagem ficou
  vazia…")` (aresta F20 preservada); uma transmissão mista publica só a
  parte pública.

### Chamadores de `sanitize_for_agent()` — quem recebeu contexto e quem não

| Chamador | Contexto | Motivo |
|---|---|---|
| `world_knowledge._validate_message` (publicação) | `recipient_id`/`owner_id` = destinatário do envelope | o envelope define a quem o conteúdo se destina |
| `world_knowledge._message_from_tuple` / `read_messages` / `read_recent_messages` | `recipient_id` = leitor, `owner_id` = destinatário da linha | o leitor é o destinatário; o destinatário é o dono |
| `world_knowledge.read_all_messages` (arquivamento/visão do operador) | nenhum (padrão seguro) | não há leitor-agente; conteúdo `INDIVIDUAL` é bloqueado |
| `collective_memory.query_for_agent` / `pending_rewards` (via alias `_agent_safe_payload`) | nenhum (padrão seguro) | conhecimento coletivo não tem destinatário individual |
| `experience_deposit` (arquivamento e `baseline`) | nenhum (padrão seguro) | o depósito ignora mensagens dirigidas; só agrega transmissões |

Nenhum outro chamador existe; os aliases `_sanitize_collective_payload` e
`_agent_safe_payload` herdam a nova assinatura automaticamente.

## Arquivos alterados/criados

| Arquivo | Alteração |
|---|---|
| `src/neural_link_game/memory/access_policy.py` | `is_deliverable()` (decisão única); `sanitize_for_agent(..., recipient_id, owner_id)`; marcador tri-estado com `_INVALID_ACCESS_MARKER`; `classify_field`/`classify_payload` com marcador inválido → `MISSION_SECRET`; `_RESTRICTED_CLASSES` removido (substituído pela decisão única); docstring da política atualizada |
| `src/neural_link_game/memory/world_knowledge.py` | `_envelope_visible_to_reader()`; contexto de entrega na validação de publicação, em `_message_from_tuple`, em `read_messages` e em `read_recent_messages`; filtro do caminho em cache passa pela decisão única |
| `tests/test_musa_individual_fail_closed.py` | **criado** — 17 testes (ver abaixo) |
| `audit-notes/musa-comparative-findings-2026-12-08/module-09-individual-fail-closed.md` | **criado** — este documento |

Nenhum teste existente foi alterado.

## Testes novos

`tests/test_musa_individual_fail_closed.py` — 17 testes:

1. Tabela de decisão de `is_deliverable` (PUBLIC sempre; INDIVIDUAL só
   dono == destinatário; demais restritas nunca, nem ao dono).
2. Payload `INDIVIDUAL` bloqueado sem contexto e para outro agente
   (dono ≠ destinatário, nos dois sentidos).
3. Payload `INDIVIDUAL` entregue ao próprio indivíduo (marcador removido).
4. Conteúdo `INDIVIDUAL` aninhado: só a parte pública sobrevive sem
   contexto/para outro agente; passa inteira para o dono.
5. Marcador com erro de digitação (`"misson_secret"`) bloqueado;
   `classify_field`/`classify_payload` → `MISSION_SECRET`.
6. Classe futura desconhecida (`"top_secret_2077"`) bloqueada, inclusive
   com contexto de dono; classificação → `MISSION_SECRET`.
7. Marcador não textual e chave do marcador com outra capitalização
   (`Access_Class`) bloqueados.
8. Marcador inválido nunca classifica como `PUBLIC` (vários valores).
9. Conteúdo `PUBLIC` legítimo continua passando (com e sem contexto).
10. Chat ponta a ponta: mensagem `INDIVIDUAL` com payload marcado chega
    só à dona, nos caminhos fora e dentro de rodada (cache) e em
    `read_recent_messages`; outro agente não vê nada.
11. Transmissão de conteúdo só `INDIVIDUAL` falha fechada na publicação
    (`ValueError`); transmissão mista publica só a parte pública.
12. Linha legada com envelope `INDIVIDUAL` transmitido fica invisível a
    todos (antes era visível com conteúdo entregue).
13. Linha legada com envelope `INDIVIDUAL` dirigido chega só à dona,
    com o conteúdo marcado do payload.
14. Linha legada com classe de envelope desconhecida fica invisível até
    para o destinatário.
15. `query_for_agent` bloqueia payload coletivo marcado `INDIVIDUAL`
    (dicionário inteiro → `{}`) e preserva a parte pública de payload
    misto.

## Testes executados

Ambiente: venv `/home/hatch/workspace/nlg-musa-venv/bin/python`,
`PYTHONPATH=src`, na worktree.

```text
PYTHONPATH=src python -m pytest -q tests/test_musa_individual_fail_closed.py
# 17 passed

PYTHONPATH=src python -m pytest -q tests/test_musa_individual_fail_closed.py \
    tests/test_musa_collective_sanitization.py tests/test_musa_access_class.py \
    tests/test_collective_chat.py tests/test_collective_memory_boundaries.py \
    tests/test_world_knowledge_round.py tests/test_chat_decision_compat.py \
    tests/test_episode_collective_queries.py tests/test_integration_consolidation.py \
    tests/test_event_failure_journal.py tests/test_event_dispatch_failures.py
# 135 passed

PYTHONPATH=src python -m pytest -q tests/
# 2421 passed, 33 subtests passed in 94.53s
```

Suíte completa verde: 2.421 passed (baseline da branch: 2.404; +17 testes
novos deste módulo), 33 subtests passed, 0 falhas.

Também executados: `python -m compileall -q` nos arquivos tocados e
`git diff --check` — aprovados.

## Limitações restantes

1. **O marcador de payload não carrega identidade de dono.** A
   propriedade do conteúdo `INDIVIDUAL` é inferida do envelope
   (`recipient_id` da mensagem / parâmetros do sanitizador), não declarada
   no próprio dicionário. Um remetente que enderece a outro agente uma
   mensagem com conteúdo `INDIVIDUAL` próprio está, pelo envelope,
   autorizando a entrega a esse destinatário — o sanitizador não distingue
   "conteúdo do remetente" de "conteúdo do destinatário". Se um dia o
   marcador passar a carregar `owner_id`, a decisão deve preferir o dono
   declarado ao inferido.
2. **O contexto de entrega é único por chamada.** Dicionários `INDIVIDUAL`
   aninhados com donos diferentes dentro do mesmo payload não são
   distinguíveis: todos são avaliados contra o mesmo `owner_id`/
   `recipient_id` da chamada. É a mesma limitação do item 1, no nível da
   estrutura.
3. **`read_all_messages` não aplica visibilidade por envelope.** É caminho
   de arquivamento/visão do operador (lê tudo, inclusive dirigidas); o
   conteúdo `INDIVIDUAL` do payload é bloqueado pelo padrão seguro do
   sanitizador, mas a linha em si continua visível ao operador — coerente
   com o papel de auditoria do caminho (como `export_json` e a gravação
   de episódios), e o depósito de experiências ignora mensagens dirigidas.
   Quem reprocessar essa leitura para alimentar cérebros deve passar o
   contexto de entrega — nenhuma leitura desse tipo existe hoje.
4. **Elemento de lista marcado vira `{}` no lugar** em vez de ser removido
   da lista (a forma da lista é preservada). O conteúdo é descartado; só
   a posição vazia permanece. É o comportamento pré-existente para
   dicionários restritos em listas, mantido por compatibilidade.
5. **A classe `DEBUG`** continua sem política própria de quem pode
   assiná-la além da declaração explícita (limitação já registrada no
   módulo 06); aqui ela é apenas tratada como nunca entregável a agentes.
