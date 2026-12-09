# Módulo 32 — Canal temporal end-to-end via produtor mediado por World

**Branch:** `fix/musa-comparative-findings-2026-12-08`
**Commit:** `2be612584f66ba1928a6a4f95f02a4edaafac4c1`
**Data:** 2026-12-09
**Problemas:** B-NV2 (`consolidacao-04-adversarial-abc.md`)
**Status:** REFUTADO como ameaça de produtor mediado — sem correção (o
  canal existe como capacidade, mas o produtor mediado não o pode usar)

## Problema original

- **B-NV2 — canal temporal end-to-end via produtor mediado por World.**
  Faltava demonstrar (ou refutar) um produtor mediado que codificasse B
  na escolha de quando publicar (presença/ausência por tick). O B5 tinha
  sido reproduzido só via `bus.publish` directo — mas `World.emit_event`
  fixa o tick no tick do mundo, por isso o produtor mediado não escolhe
  ticks arbitrários. Se confirmasse, a correção seria regularizar a
  cadência de publicação ou classificar o padrão temporal.

## Evidência (sonda executável)

Sonda `probes-m30-38/m32_probe.py` (2026-12-09), com o produtor mediado
real: `EpisodeRunner` com `collective_publish_decision_enabled` dá ao
cérebro +1 entrada (há publicação pendente?) e +1 saída (publicar? >0);
a cada tick o cérebro decide se publica e a mensagem sai com o tick do
mundo.

- **(A) Honesto — o mesmo cérebro real, mesmo estado inicial, B em 8
  posições:** o padrão de publicação é idêntico entre posições
  (`01111111111111111`, 1 padrão distinto). O padrão não varia com B
  porque o cérebro não vê B.
- **(B) Capacidade — adversário COM B injectado** (como o do módulo 12),
  publicando só nos ticks em que o bit do codebook de peso constante é 1:
  decodifica **8/8 células** só pela presença/ausência ao longo de 17
  ticks. O canal existe como capacidade (1 bit/tick) — a questão é quem
  pode usá-lo.
- **(C) Emissores do avaliador:** a vista sanitizada de
  `objective-completion` não contém o tick (297 ausente), com
  `phase_state "won"` presente — a remoção de tick do módulo 26
  confirmada em `memory/access_policy.py:936-946` (remove `tick` de
  qualquer `consequence`, incluindo aninhado em `metadata`).
- **B-NV2 REFUTADO como ameaça mediada:** o canal temporal existe como
  capacidade, mas é inutilizável por um produtor mediado sem B nas suas
  entradas. O produtor mediado honesto não escolhe ticks em função de B
  — o tick é fixado pelo mundo e a decisão de publicar é função de
  entradas locais.

## Testes

- Novo `tests/test_musa_mediated_temporal_channel.py` (3 testes):
  - produtor honesto mediado: padrão idêntico nas 4 posições de B
    (10 ticks; a sonda cobre 8×17);
  - adversário com B injectado decodifica 4/4 só pelo padrão temporal
    (a sonda regista 8/8) — o canal existe como capacidade;
  - a vista sanitizada de `objective-completion` não contém o tick 297.
- Focados: `test_musa_mediated_temporal_channel.py` — **3 passed**.
- Suíte completa: **2.779 passed, 68 subtests, 0 falhas** (base 2.767 + 12
  testes novos dos módulos 30–32; 462,70 s).

## Arquivos modificados

- `tests/test_musa_mediated_temporal_channel.py` — novo (3 testes).
- Nenhum ficheiro de produção alterado (refutação).

## Limites honestos

- A sonda cobre o produtor mediado pelo `EpisodeRunner` com decisão de
  publicação por tick. Um produtor mediado por OUTRO caminho (ex.: um
  produtor que atrasasse acções para deslocar o tick do mundo) não foi
  testado — mas o tick é sempre o tick do mundo, e qualquer atraso é
  visível no comportamento, não só no padrão temporal.
- A lista de ticks capturada na sonda tinha duplicados (`queue_message` +
  `publish_message`, ambos registados pela subclasse captora) — artefacto
  de contagem; a identidade do padrão (presença/ausência por tick) não é
  afectada.
- O adversário da capacidade tem B injectado nas entradas — é o modelo de
  ameaça do módulo 12, não um produtor de produção. A refutação é: sem B
  nas entradas, o produtor mediado não usa o canal.
