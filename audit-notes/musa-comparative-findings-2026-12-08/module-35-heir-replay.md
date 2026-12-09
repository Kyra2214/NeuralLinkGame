# Módulo 35 — Replay do episódio vencido ensina B ao herdeiro

**Branch:** `fix/musa-comparative-findings-2026-12-08`
**Commit:** `a preencher no push final`
**Data:** 2026-12-09
**Problemas:** N2 (`consolidacao-04-adversarial-def.md`)
**Status:** CONFIRMADO E RESOLVIDO (para o herdeiro do mesmo indivíduo; o
  herdeiro de outro indivíduo já estava fechado pela consulta episódica)

## Problema original

- **N2 — replay do episódio vencido ensinar B ao herdeiro.**
  `lab/replay.py:39-117` re-executa as ações gravadas; a transição vencedora
  vive em `ExperienceStep`/`learning_memory`. Faltava demonstrar que esse
  replay alimenta a decisão de um herdeiro (cérebro herdado por pesos ou
  memória herdada) e que o herdeiro navega até B sem sensores de objetivo.

## Causa raiz

- A experiência do episódio vencido É a rota até B. Cada `ExperienceStep`
  guarda `observation → action → reward`; a observação é local (sem B em
  claro), mas o mundo é determinístico: partindo do mesmo início e seguindo
  as mesmas ações, o herdeiro vê as mesmas observações. O
  `EpisodicReplayPolicy` (distância exata 0,0 — o padrão do coordenador,
  `memory_replay_enabled=True`) re-executa a ação gravada sempre que a
  observação casa exatamente — e casa sempre, passo a passo, até à vitória.
- A redação do módulo 25 cobriu a trajetória (último ponto removido) e a
  posição final — mas NÃO a `experience`: `search()`/`export_json()` do
  `EpisodeMemoryRepository` devolviam `experience_json` cru. Era a mesma
  informação noutra coluna.
- A fronteira que JÁ segurava: `query_episodic_memory()` só consulta
  episódios do próprio `individual_id` ("nunca cruza linhagens") — um
  herdeiro com outro `individual_id` não recebe nada. O vazamento é o
  herdeiro que É o mesmo indivíduo numa nova vida (`reset()` ou novo runner
  com o mesmo `individual_id`, cérebro fresco).

## Reprodução (antes de corrigir)

Sonda `probes-m30-38/m35_probe.py` (fase real `create_single_goal_400_phase`,
A→B=(300,200), 2.981 ticks por episódio):

- **[1] vencedor:** `status=success`, 2.981 `ExperienceStep`s com a
  assinatura de interface, gravados no repositório como `outcome="success"`.
- **[2] herdeiro do mesmo indivíduo** (`winner-1`, cérebro fresco aleatório,
  replay LIGADO): **3/3 vitórias, 2981/2981 decisões replayadas** (nenhuma
  decisão neural) — o cérebro fresco nunca decidiu nada; o replay conduziu.
- **[3] controlo** (mesmo indivíduo e mesmos cérebros, replay DESLIGADO):
  **0/3, timeout aos 3.000 ticks**.
- **[4] herdeiro de outro indivíduo** (`heir-2`, replay LIGADO): **0
  decisões replayadas, timeout** — a consulta episódica não cruza linhagens.
- **[5] `lab/replay.py`** sobre o registro do vencedor: `status=success`,
  trajetória final (298.6, 200.0) — o operador reproduz a vitória; é
  ferramenta de avaliador, não decisão do herdeiro.

**N2 CONFIRMADO** para o herdeiro do mesmo indivíduo; REFUTADO para o
herdeiro de outro indivíduo.

## Correção

- `persistence/experience_repository.py` — nova `_redacted_experience()`:
  na leitura (`search()` e `export_json()`), a experiência de episódios
  vencidos (ou de resultado desconhecido — a mesma falha fechada de
  `_redacted_final_state`) viaja sem `observation`/`next_observation`
  (marcador `{"redacted": True}`) e com a marca `observations_redacted`.
  Sem a observação, o replay por igualdade exata não casa nenhum passo —
  a herança fica sem a trajetória vencedora. O resto do passo (tick, ação,
  recompensa, contexto) continua legível para auditoria. Os bytes
  armazenados nunca mudam; a releitura de uma visão já redigida é
  idempotente; formas de experiência sem `"steps"` (legados opacos) passam
  intactas (o teste de classificação do módulo 20, com
  `experience={"entity_id": "goal", ...}`, não é tocado).
- O `lab/replay.py` do operador NÃO muda: lê as ações do `record_json`
  (arquivo de auditoria), não da visão de `search()` — o replay do
  operador continua a reproduzir a vitória, como antes.
- Migração intencional de UM teste existente (o teste que consagrava o
  vazamento): `tests/test_musa_episodic_replay_interface_gate.py` semeava
  um episódio `"success"` e esperava que `decide()` o replayasse. O
  episódio semeado passa a `"failure"` (passo com recompensa não negativa,
  replayável) e a política a `successful_episodes_only=False`; o que o
  teste prova — o portão de interface do módulo 28 — não muda.

## Testes

- Novo `tests/test_musa_heir_replay.py` (7 testes):
  - herdeiro do mesmo indivíduo com replay LIGADO já não vence (0 replays);
  - controlo sem replay não vence (mesma semente de cérebro);
  - herdeiro de outro indivíduo nunca replaya;
  - `search()` redige as observações do episódio vencido e os bytes
    armazenados continuam crus;
  - episódio não vencido mantém as observações legíveis;
  - `export_json()` redige e o re-import mantém a redação;
  - o replay do operador (`lab/replay.py`) continua a reproduzir a vitória.
- Focados: `test_musa_heir_replay.py` +
  `test_musa_episodic_replay_interface_gate.py` +
  `test_episode_memory_repository.py` +
  `test_musa_episode_trajectory_redaction.py` — **112 passed**.
- Suíte completa: ver o relatório final da missão (módulos 35–38).

## Arquivos modificados

- `src/neural_link_game/persistence/experience_repository.py` —
  `_redacted_experience()`, aplicada em `search()` e `export_json()`.
- `tests/test_musa_heir_replay.py` — novo (7 testes).
- `tests/test_musa_episodic_replay_interface_gate.py` — migração intencional
  (episódio semeado `"success"` → `"failure"` + `successful_episodes_only=False`).

## Limites honestos

- A correção fecha o replay pela VIA DO REPOSITÓRIO (o único caminho de
  produção: `query_episodic_memory()` → `search()`). Quem chamar
  `EpisodicReplayPolicy.select_action()` diretamente com episódios
  construídos à mão (testes, laboratório) continua a poder replayar um
  episódio vencido — é responsabilidade do chamador, como a leitura
  direta dos bytes armazenados continua a ser (módulo 25).
- As ações da experiência continuam legíveis na visão (sem a observação
  não casam, mas a sequência de ações a partir do início conhecido
  reconstrói a rota — o mesmo residual aceite no módulo 25 para a
  trajetória sem o último ponto e para as ações do `record_json`).
- Em produção o `CoreService` constrói o coordenador com
  `memory_replay_enabled=False` — o replay episódico está desligado por
  padrão em produção; a correção protege os caminhos que o ligam
  (coordenador com o padrão `True`, laboratório, exemplos).
- A política `successful_episodes_only=True` (padrão) continua a existir,
  mas, via repositório, os episódios vencidos já não têm observações para
  casar: o replay de episódios vencidos é inerte por essa via; o replay
  de transições não negativas de episódios NÃO vencidos sobrevive.
