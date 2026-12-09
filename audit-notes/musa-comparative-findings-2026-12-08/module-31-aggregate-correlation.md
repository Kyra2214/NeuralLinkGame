# Módulo 31 — Agregados revelam B por correlação ao longo de um episódio?

**Branch:** `fix/musa-comparative-findings-2026-12-08`
**Commit:** `213e56c2114696579e6e5844b451a70eba0cf673`
**Data:** 2026-12-09
**Problemas:** B-NV1 (`consolidacao-04-adversarial-abc.md`)
**Status:** REFUTADO — sem correção (não há produtor que convirja para B)

## Problema original

- **B-NV1 — agregados/estatísticas revelando B por correlação ao longo de
  um episódio.** Faltava um produtor concreto de agregados (ex.: média
  móvel de observações PUBLIC convergindo para B) e a decodificação a
  partir dele. Se confirmasse, a correção seria limitar agregados,
  classificar a estatística pela classe do que ela resume, ou ruído/limite
  de resolução.

## Evidência (sondas executáveis)

Sondas `probes-m30-38/m31_probe.py`, `m31_probe2.py` (2026-12-09). O
produtor concreto é o `transition-evidence` do `EpisodeRunner`
(`observation → context_signature` sha256, reward, outcome), publicado na
memória coletiva e arquivado no `CollectiveExperienceDeposit` como
`context_aggregates` (count, reward_sum por assinatura).

- Dois percursos vitoriosos completos (2.981 ticks cada, A→B na fase
  vazia 400×400): **11.924 mensagens, todas neutras, recompensas só 0,0**;
  2 linhas de agregado; a assinatura dominante tem count **11.920** e foi
  emitida a partir de **299 células distintas**.
- Teste de grelha: **361/361** posições testadas partilham essa
  assinatura — ela identifica um padrão de movimento, não uma posição.
- O leitor (`features()`) ao longo do transecto A→B é plano:
  **mean_reward 0,000** em todo o lado (confiança 1,0, sinal zero).
- **B-NV1 REFUTADO:** o agregado não converge para B; não há gradiente
  para decodificar.

## Causa raiz da refutação (estrutural)

- O +2 de descoberta exige `is_new = classified_as_new AND
  independently_validated` em `EpisodeRunner.report_discovery` — mutuamente
  exclusivos para células espaciais (`classify_and_record` devolve True só
  na primeira inserção; a validação exige ≥2 fontes distintas). Por isso
  `discovery.new` nunca dispara aqui; o +2 sobrevive só como claim pendente
  para o primeiro observador (módulo 02), nunca como recompensa de
  transição. A vitória em si não atribui pontuação.
- A assinatura semântica é o sha256 da observação arredondada a 0,1
  (`memory/semantic_memory.py:signature`) — função só da observação, não
  da posição. Observações idênticas em células diferentes colidem por
  desenho.
- Nenhum sensor da suíte vê B: `RaySensor` (max_distance 6,0) ignora
  entidades `goal`; `ProximitySensor` exclui a entidade-objetivo;
  `SelfStateSensor` é só velocidade/orientação. A observação é puramente
  local — o agregado resume observações locais, e observações locais não
  contêm B.

## Testes

- Novo `tests/test_musa_aggregate_correlation.py` (4 testes):
  - `discovery.new` nunca dispara para células espaciais (a conjunção
    `is_new AND validado` nunca vale numa só chamada);
  - 30 `transition-evidence` de células diferentes com a mesma assinatura
    somam count 30 e `reward_sum` 0,0;
  - a mesma observação dá a mesma assinatura em qualquer lugar e
    `features()` é plano sem sinal;
  - nenhum sensor da suíte vê B (Ray ignora `goal`; Proximity exclui o
    objetivo).
- Focados: `test_musa_aggregate_correlation.py` — **4 passed**.
- Suíte completa: **2.779 passed, 68 subtests, 0 falhas** (base 2.767 + 12
  testes novos dos módulos 30–32; 462,70 s).

## Arquivos modificados

- `tests/test_musa_aggregate_correlation.py` — novo (4 testes).
- Nenhum ficheiro de produção alterado (refutação).

## Limites honestos

- A sonda cobre o produtor concreto existente (`transition-evidence` →
  `context_aggregates`) na fase vazia 400×400 e o `features()` do
  `SemanticMemory`. Um produtor de agregados DIFERENTE (ex.: um produtor
  futuro que agregasse recompensas de vitória por contexto) não foi
  testado — a refutação é sobre o produtor que existe, não sobre todos os
  agregados concebíveis.
- A grelha de 361 posições e os 2 percursos são evidência de colisão
  massiva da assinatura, não uma prova de que nenhuma assinatura colida
  pouco: uma assinatura rara (observação rara) identifica o contexto onde
  ocorreu — mas o contexto é uma observação local, não B.
