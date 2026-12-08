# Módulo 25 — Trajetória, estado final e repositórios legados de episódios

- **Branch:** `fix/musa-comparative-findings-2026-12-08`
- **Commit:** `98336e324f0fcc0392c6fb0721a57952457ecb39`
- **Data:** 2026-12-08
- **Escopo:** E1, F1, F2 do relatório `consolidacao-04-adversarial-def.md`
- **Suíte após o módulo:** 2.695 passed (2.682 + 13 novos), 66 subtests, 0 falhas

## Problema original

Três vias expunham B exato fora da redação do módulo 16 (que só tocava
eventos):

- **E1 — registro canónico de episódio vencido.** `EpisodeRecorder.to_dict()`
  guardava a trajetória integral e o estado final integral: `trajectory[-1]`
  e `individual_state.final.transform.position` eram o objetivo, e
  `load_episode_record` não tocava trajetória/estado final. O episódio é
  lido por herdeiros, operador e observatório — não só pelo indivíduo que o
  viveu — e, num episódio vencido, a posição final É B.
- **F1 — repositórios legados v1.** `EpisodeMemoryRepository.search()` /
  `export_json()` devolviam o `record_json` v1 cru (`goal_distance` 307,
  célula de B) e o `final_state` cru, bypass do módulo 16: só as colunas
  `metrics_json` / `experience_json` / `initial_state_json` /
  `final_state_json` eram decodificadas; o `record_json` viajava como
  string bruta.
- **F2 — documentos pré-envelope.** `ExperimentRepository.read_episode`
  devolvia documentos sem `kind`/`schema_version` como estão
  (`redacted_episode_document` dizia explicitamente: "voltam como estão").
  `export_episode_json` e `export(include_raw_episodes=True)` herdavam o
  comportamento por chamarem `read_episode`.

## Causa raiz

A redação do módulo 16 tratava o episódio como "eventos + resto próprio do
indivíduo". Essa classificação estava certa para o indivíduo que viveu o
episódio, mas o registro é um artefacto de leitura — herdeiros, operador e
observatório o leem — e num episódio vencido a posição final não é "dado
próprio": é a definição de B. A trajetória e o estado final nunca passaram
por nenhuma redação (nem na escrita, nem na leitura), e o `record_json`
travessava os repositórios como bytes opacos sem nenhuma visão redigida.

## Reprodução (antes de corrigir)

Sonda `/tmp/m25_probe.py` (B = (137, 211) nos legados; (300, 200) no
episódio real — o objetivo de `create_single_goal_400_phase`;
goal_distance = 307). Todas as 10 verificações REPRODUZIDO:

- E1: `trajectory[-1]` é B exato no registro canónico; `final.position` é
  B exato; `load_episode_record` devolve ambos em claro.
- F1: `search()` devolve `record_json` v1 cru (307/137/211) e `final_state`
  cru; `export_json()` devolve ambos crus.
- F2: `read_episode` devolve o documento pré-envelope em claro;
  `trajectory[-1]` = B.

Depois da correção, todas FECHADO (e os controles confirmam: trajetória
esvaziada no documento de um ponto, posição final `{"redacted": True}`,
bytes armazenados intactos).

## Solução

Uma única função de redação, reutilizada em escrita, leitura e repositório
(sem segunda redação divergente), em `src/neural_link_game/engine/recording.py`:

### Regra (visão de leitura)

A posição final é redigida **se e somente se** o episódio venceu
(`outcome == "success"`) **ou** o resultado é desconhecido (ausente,
vazio, não-string — falha fechada para legados/documentos estranhos).
Qualquer outro resultado explícito (`"failure"`, `"timeout"`,
`"completed"`) mantém os dados — o agente demonstrou não ter terminado em
B. Decisão em `_episode_final_is_secret(payload, redaction)`; a marca
`trajectory_final_redacted` já presente torna a releitura idempotente
(não se remove outro ponto).

### Mecânica

- **Trajetória:** o último ponto é removido por inteiro (literal da
  auditoria: "remover o ponto final"); o resto do caminho fica como dado
  legítimo de auditoria. Residual documentado: o penúltimo ponto fica a um
  passo de B — a trajetória, por desenho, aponta para onde o agente
  terminou; o que some é B exato.
- **Estado final:** só `individual_state.final.transform.position` é
  substituída pelo marcador `{"redacted": True}` (rotação, escala, corpo,
  cérebro e score ficam). `redact_snapshot_position(state)` — pública, para
  reuso pelos repositórios — devolve o mesmo objeto por identidade quando
  não há nada a redigir.
- **Estado inicial:** nunca tocado (spawn = A, não B).
- **Marca:** a visão ganha `"redaction"` com `trajectory_final_redacted` /
  `final_position_redacted` (além das marcas de legado quando houver).

### Escrita (v2)

`EpisodeRecorder.to_dict()` aplica a mesma redação quando
`self._outcome == "success"` — a mesma política do módulo 16 (redigir na
escrita). Episódios sem resultado ou não vencidos guardam a trajetória
integral (o último ponto não é B). `to_dict()` continua puro: constrói
cópias frescas (`list(...)`, `dict(...)` dos estados) antes de redigir;
nunca muta `self._trajectory` / `self._final_individual_state`. A marca
`redaction` escrita no arquivo torna a leitura idempotente.

O resultado AO VIVO (`EpisodeResult.trajectory`) NÃO é truncado: é a
trajetória do runner, lado do avaliador. O que é redigido é o ARQUIVO e a
visão de leitura. As ações viajam intactas — o replay usa ações, não a
posição final (ver testes).

### Leitura canónica e pré-envelope

- `redacted_episode_document` (envelopes): após a redação de eventos,
  aplica a regra de posição e funde as marcas no `"redaction"` existente
  (preserva o marcador; marca de legado só quando `schema_version != 2`).
- `_redact_bare_episode_document` (F2): só dicionários com `"events"` no
  nível superior são tratados como payloads de episódio nu — qualquer
  outra coisa volta intacta (o pino do módulo 16,
  `test_redacted_episode_document_ignores_non_envelopes`, continua verde:
  eventos aninhados sob `"payload"` não disparam a heurística). Eventos
  redigidos por entrada via `redact_recorded_event`, regra de posição
  aplicada, marca `legacy_unredacted` + `events_redacted_on_read` +
  marcas de posição. O docstring que dizia "voltam como estão" foi
  atualizado.
- `read_episode` / `export_episode_json` / `export(include_raw_episodes=True)`
  são corrigidos automaticamente por chamarem `redacted_episode_document`.

### Repositórios (`persistence/experience_repository.py`)

- `search()` e `export_json()` devolvem o `record_json` como a visão
  redigida (`_redacted_record_json`: analisa; se não é JSON/objeto, volta
  cru; se a visão é igual ao documento, devolve os bytes crus — o
  round-trip preserva bytes exatos quando nada há a redigir) e o
  `final_state` com a posição redigida quando o resultado da linha é
  `"success"` ou desconhecido (`_redacted_final_state`). Em `export_json`,
  a redação acontece DEPOIS da validação existente sobre os bytes crus.
- `import_json` NÃO muda (armazena os bytes crus; append-only) e
  `apply_discovery_reward` NÃO muda (devolve bool, não expõe nada; o
  arquivo armazenado continua cru por desenho).

## Arquivos alterados

Produção (2):

- `src/neural_link_game/engine/recording.py` — quatro helpers
  (`redact_snapshot_position`, `_redact_episode_positions`,
  `_episode_final_is_secret`, `_redact_bare_episode_document`), integração
  em `redacted_episode_document` e `EpisodeRecorder.to_dict()`.
- `src/neural_link_game/persistence/experience_repository.py` —
  importação da redação, `_redacted_record_json`,
  `_redacted_final_state`, uso em `search()` e `export_json()`.

Testes (3 ficheiros, 13 novos + 2 migrações intencionais):

- `tests/test_musa_episode_trajectory_redaction.py` (novo, 13 testes).
- `tests/test_musa_episode_recorder.py` — migração intencional:
  `test_import_of_legacy_record_is_accepted_but_read_as_restricted` agora
  verifica os bytes armazenados por leitura direta do SQLite (a visão de
  `search()` é a redigida).
- `tests/test_episode_memory_repository.py` — migração intencional:
  `test_import_preserves_legacy_episode_envelope_without_identity_metadata`
  verifica os bytes armazenados por leitura direta do SQLite e a marca de
  legado na visão de `search()`.

## Testes novos (13, todos a passar)

- **E1 escrita:** episódio real vencido (teleporte para (300, 200)):
  resultado ao vivo mantém a trajetória integral; o arquivo tem o último
  ponto removido (só o spawn (0.5, 200.0) fica), `final.position ==
  {"redacted": True}`, rotação/cérebro preservados, marca com as duas
  flags.
- **E1 leitura:** registro v1 vencido artesanal — eventos redigidos,
  trajetória sem o último ponto, posição final redigida, marca de legado +
  posição, nenhum valor secreto na visão.
- **E1 idempotência:** reler a visão redigida é estável (não remove outro
  ponto).
- **E1 não-vencido:** `outcome == "timeout"` mantém trajetória e posição
  final (a marca de legado existe, mas sem flags de posição).
- **E1 resultado desconhecido:** sem `outcome` → redigido (falha fechada).
- **E1 ações:** o registro vencido mantém as ações intactas (o que o
  replay usa); episódio comum (timeout) continua a reproduzir com
  `trajectory_matches is True`.
- **F1 search:** visão redigida (sem 307/137/211 em `record_json` nem em
  `final_state`), bytes armazenados intactos (leitura direta do SQLite
  ainda tem `goal_distance`).
- **F1 export:** `export_json()` devolve a visão redigida.
- **F1 round-trip:** `record_json` não-envelope `'{"a":1}'` volta
  byte-idêntico (nada a redigir → bytes crus preservados).
- **F2 read_episode:** documento pré-envelope — eventos redigidos,
  trajetória sem o último ponto, posição final redigida, marca de legado,
  arquivo em disco inalterado.
- **F2 export:** `export_episode_json` exporta a visão redigida.
- **F2 opaco:** documento sem `"events"` no nível superior continua a
  voltar como está (pino do módulo 16).

## Testes executados

- Novos: 13 passed.
- Ficheiros afetados (`test_musa_episode_recorder`,
  `test_episode_memory_repository`, `test_musa_envelope_identifiers`,
  `test_episode_replay`, `test_musa_data_boundary_audit`,
  `test_collective_memory_boundaries`, `test_core_service`,
  `test_event_envelope`, `test_experiment_repository`,
  `test_musa_access_class`, `test_musa_non_self_declared_authorization`,
  `test_progress_feedback`): todos a passar.
- Suíte completa: 2.695 passed, 66 subtests, 0 falhas.

## Limitações restantes

- **Penúltimo ponto:** a trajetória redigida mantém todos os pontos
  exceto o último; o penúltimo fica a um passo de B. A auditoria pediu a
  remoção do ponto final (não a truncagem do caminho inteiro); o que some
  é B exato, mas a direção de aproximação continua visível. Quantizar ou
  truncar mais o caminho exigiria esconder a própria trajetória — decisão
  pendente do usuário, não tomada aqui.
- **Falha/timeout em cima de B:** um episódio que termina em falha ou
  timeout com a posição final exatamente sobre B (armadilha sobre o
  objetivo, por exemplo) mantém a posição — a vitória é verificada ao
  entrar na zona do objetivo, por isso é um caso-limite de desenho de
  fase, não a ligação sistemática. Documentado, não mitigado.
- **Arquivos históricos continuam crus em disco:** por desenho
  (append-only, sem reescrever história). Quem lê o SQLite ou o arquivo
  diretamente continua a ver o segredo — a fronteira fechada é a das
  superfícies de leitura/exportação, não a do armazenamento bruto. O
  mesmo limite do módulo 16.
- **Replays de vitórias por teleporte:** uma vitória produzida por
  teleporte (não por ações) não é reproduzível por replay — propriedade
  do fixture, não do módulo 25; as ações do registro vencido viajam
  intactas.
- **`_redact_bare_episode_document` é heurística:** só dispara com
  `"events"` no nível superior. Um documento pré-envelope sem eventos
  (só trajetória + estado final) volta como está — sem o gatilho não há
  como distinguir um payload de episódio de um documento opaco qualquer.
  Documentos com envelope são o caminho canónico; os pré-envelope sem
  eventos são um resíduo de formato antigo.
- **O resultado ao vivo não é redigido:** `EpisodeResult.trajectory`
  (trajetória do runner) e `EpisodeResult.final_state` continuam a conter
  B — são dados do avaliador que executou o episódio, não uma superfície
  de leitura. Quem chamar `runner.result()` e persistir esses valores
  fora do `record_json` contorna a redação; a fronteira é documentada
  aqui, não fechada por API.
