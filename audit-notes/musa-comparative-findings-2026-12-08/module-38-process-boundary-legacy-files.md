# Módulo 38 — Fronteira do processo e ficheiros legados

**Branch:** `fix/musa-comparative-findings-2026-12-08`
**Commit:** `a preencher no push final`
**Data:** 2026-12-09
**Problemas:** Residuais — fronteira do processo (C3), ficheiros legados
  em disco (F5), pares repartidos / escalar 307 / ponto penúltimo
**Status:** DELIMITADO + FERRAMENTA NÃO DESTRUTIVA + RESIDUAIS CONFIRMADOS
  (documentados, sem correção genérica)

## (a) Fronteira do processo

O módulo 29 já tinha delimitado C3: `bus._queue`, `bus._failures[0].event`
e `world._recent_events` guardam o evento integral — a entrega e o retry
precisam dele. A sonda `probes-m30-38/m38_probe.py` re-verificou os limites
no HEAD e encontrou UMA retenção sem teto:

- **Fila drena:** `_queue` com 1 evento antes do despacho, **0 depois**.
- **`_recent_events`:** só o tick actual (módulo 29; re-verificado pela
  propriedade — o tuplo é substituído a cada `finish_step`).
- **Falha secreta:** `_failures[0].event.payload` integral (fronteira), a
  superfície pública `bus.failures` redige (`{"redacted": True}`); após
  3 retries a falha sai (`_failures` 0, 1 registo SÓ METADADOS).
- **NOVO — registo de descartes sem teto:** `_dropped_secret_failures`
  crescia sem limite (5 descartes → 5 registos, sem teto). Cada registo é
  só metadados (sem segredo), mas é retenção sem fim.

**Correção (a única redução segura encontrada):** anel com teto
`_MAX_DROPPED_SECRET_FAILURES = 1000` em `engine/events.py` — mantêm-se
os 1000 descartes mais recentes, no registo vivo (`_record_secret_drop`)
e no restauro (`restore_failures_snapshot`). O retry não depende do
registo (a falha já saiu de `_failures`) e o snapshot respeita o mesmo
teto.

**O que permanece sem validação comportamental (honesto):** o evento
integral continua em `bus._queue` (transitório, até ao despacho),
`bus._failures` (até ao retry — uma falha secreta com handler presente e
autorização intacta, mas nunca retentada, fica retida indefinidamente; um
expiry por tempo quebraria a semântica do retry e não foi aplicado) e
`world._recent_events` (um tick). Em Python não há privacidade real contra
código determinado em processo: quem segura a referência ao bus, ao mundo
ou ao evento vê B. O que os portões fecham é a auto-autorização pela API
pública e todas as superfícies legíveis/serializáveis — não a memória do
processo.

## (b) Ficheiros legados em disco

**Problema:** os ficheiros de episódio v1 (antes do módulo 16) guardam os
eventos completos em claro. A leitura canónica já os redige, mas qualquer
código com o caminho do ficheiro lê o segredo (sonda: ficheiro v1 com
`307` e `137` em claro).

**Ferramenta (não destrutiva):** `lab/legacy_redaction.py` —
`redact_legacy_episode_files(episodes_dir, dry_run=False)` e
`redact_legacy_experiments_root(root)` (layout
`<root>/<experiment_id>/episodes/*.json`):

1. classifica tudo sem tocar no disco; uma colisão no arquivo falha ANTES
   de qualquer migração (nunca deixar migração parcial);
2. por ficheiro legado: move o original para
   `episodes/_legacy_restricted/<nome>.json` (dir 0o700, ficheiro 0o600)
   e verifica o sha256 depois da mudança — o original sobrevive byte a
   byte;
3. escreve no caminho original a visão redigida canónica
   (`redacted_episode_document`, a mesma da leitura, com a marca
   `redaction`/`legacy_unredacted`) — os leitores existentes passam a ler
   bytes já redigidos;
4. regista tudo no manifesto do arquivo
   (`_legacy_restricted/_redaction_manifest.json`, com hashes
   antes/depois; corridas acumulam).

Ficheiros já limpos não são tocados; não-registros e JSON inválido são
ignorados e registados; `dry_run=True` só relata. **Nada é apagado:**
apagar os originais do arquivo restrito NÃO é feito aqui — é uma decisão
externa, registada como PROPOSTA PENDENTE (abaixo). As linhas legadas do
SQLite (`episode-memory.sqlite3`, `record_json` v1) NÃO são reescritas
por esta ferramenta — reescrevê-las exigiria `VACUUM` e destruiria
história; ficam como proposta pendente (a leitura já as redige, módulo 25).

## (c) Residuais do mesmo tema

Confirmados pela sonda, travados em testes como comportamento documentado
— sem correção genérica, porque a correção genérica exigiria falsos
positivos:

- **Pares repartidos sob chaves arbitrárias:** `{"u": 137, "v": 211}` e
  `{"avg_x": 137.0, "avg_y": 211.0}` são `MISSION_SECRET` (lista fechada
  do módulo 21); `{"x1": 137, "x2": 211}` é `PUBLIC`. Uma regra genérica
  ("dois inteiros quaisquer numa gama") marcaria dados legítimos
  (`{"width": 137, "height": 211}`) como segredo.
- **Escalar 307 PUBLIC:** `{"foo": 307}` é `PUBLIC` (indistinguível de um
  número legítimo); `{"goal_distance": 307}` continua `MISSION_SECRET`
  pela denylist de chaves. O mesmo vale para `"137 211"` em texto livre
  (residual do módulo 01).
- **Ponto penúltimo da trajetória:** num episódio vencido real (85
  ticks), o último ponto legível via `load_episode_record` fica a **1,60u**
  de B — o módulo 25 removeu só o último ponto (que É B). Por desenho:
  a trajetória aponta para onde o agente terminou; o que some é B exato.

## Testes

- Novo `tests/test_musa_process_boundary_legacy_files.py` (11 testes):
  - (a) a fila drena; a falha secreta sai após 3 tentativas e a
    superfície pública redige; o registo de descartes é limitado a 1000
    (vivo e no restauro);
  - (b) migração: original preservado byte a byte no arquivo restrito
    (0o600/0o700), cópia sem segredo e legível, manifesto com hashes,
    segunda corrida é no-op, dry_run não toca nada, ficheiros limpos /
    estranhos / inválidos ignorados, colisão no arquivo recusa antes de
    tocar, migração pela raiz de experimentos (2 exps);
  - (c) pares conhecidos secretos vs. arbitrários públicos; escalar 307
    público; ponto penúltimo a 1,60u de B.
- Focados: `test_musa_process_boundary_legacy_files.py` — **11 passed**.
- Suíte completa: ver o relatório final da missão (módulos 35–38).

## Arquivos modificados

- `src/neural_link_game/engine/events.py` — teto do registo de descartes
  (`_MAX_DROPPED_SECRET_FAILURES = 1000`).
- `src/neural_link_game/lab/legacy_redaction.py` — novo (ferramenta de
  migração não destrutiva).
- `tests/test_musa_process_boundary_legacy_files.py` — novo (11 testes).

## Propostas pendentes (decisão externa, NÃO executadas)

- **Apagar os originais do arquivo restrito** depois de a cópia redigida
  estar verificada (a ferramenta preserva-os por desenho; a eliminação
  é destrutiva e precisa de decisão do operador).
- **Reescrever as linhas legadas do SQLite** (`episode-memory.sqlite3`,
  `record_json` v1 com o segredo) — exigiria reescrita + `VACUUM`; a
  leitura já as redige (módulo 25), por isso ficam como estão até decisão.

## Limites honestos

- A fronteira do processo NÃO está fechada (ver (a)): é o limite do
  desenho em processo único, não um defeito local. Os testes provam os
  limites observáveis (dreno, 1 tick, 3 tentativas, teto de 1000,
  superfícies públicas redigidas) — não a ausência de acesso por código
  determinado em processo.
- A migração cobre ficheiros JSON de episódios; não cobre o SQLite, nem
  gerações/checkpoints, nem ficheiros fora do layout de
  `ExperimentRepository`.
- Os residuais (c) são conhecidos e aceites por desenho; qualquer regra
  genérica para os fechar tem falsos positivos documentados.
