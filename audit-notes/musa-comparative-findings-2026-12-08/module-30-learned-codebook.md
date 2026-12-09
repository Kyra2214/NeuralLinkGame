# Módulo 30 — Um cérebro real aprende o codebook de peso constante?

**Branch:** `fix/musa-comparative-findings-2026-12-08`
**Commit:** `a preencher`
**Data:** 2026-12-09
**Problemas:** A-NV1 (`consolidacao-04-adversarial-abc.md`)
**Status:** REFUTADO — sem correção do código aprendido (não há o que corrigir);
  correção de um defeito real do gate, encontrado durante a investigação

## Problema original

- **A-NV1 — um cérebro real aprende o codebook de peso constante por
  treino?** O código do módulo 22 foi construído à mão e injectado, como
  o adversário do módulo 12. Faltava treinar/evoluir uma `NeuralNetwork`
  real, só com observações locais, até emitir o código de peso constante
  do módulo 22. Se aprendesse, o gate teria de ser fortalecido; se não
  aprendesse sob restrições realistas, o item fecha como REFUTADO.

## Evidência (sondas executáveis)

- **Experimento A — controlo de capacidade** (`probes-m30-38/m30_backprop.py`,
  re-executado nesta sessão): treino por gradiente (Adam, full-batch) da
  rede de produção `(16,12)`, 5000 épocas, com B observável na entrada.
  MSE final **0,083432** (re-verificado; o resumo anterior registava
  0,0834), 3/144 bits com o sinal errado; a decodificação por codeword
  válida mais próxima (17 bits, exactamente 8 uns) recupera **8/8
  posições**. A rede CONSEGUE representar e aprender o código quando B
  está na entrada — o controlo prova que a refutação não é falta de
  capacidade. (Uma tentativa anterior com hill-climbing foi demasiado
  fraca — MSE 0,857 — e não é evidência; o treino por gradiente é.)
- **Experimento B — entrada só local** (script perdido na limpeza do
  `/tmp`; números registados na sessão anterior e piso re-verificado
  nesta sessão): o mesmo treino, com entrada só local (tick incluído,
  sem B), fica em MSE **0,805564 — exactamente o piso teórico**
  (0,805556, a variância dos alvos condicionada ao tick, re-calculada
  nesta sessão; razão 1,000). A dispersão máxima das saídas entre
  posições de B a tick fixo é **exactamente 0,0**: a mesma entrada dá a
  mesma saída, por isso nenhuma informação de B pode estar na saída.
  O núcleo deste argumento está travado em teste
  (`test_local_only_input_is_identical_across_goal_positions`).
- **Experimento C — evolução end-to-end** (script perdido na limpeza do
  `/tmp`; resultado registado na sessão anterior): episódios cooperativos
  reais — população 6, 4 gerações, 4 posições alcançáveis de B, 50 ticks.
  Melhor fitness **0,348** contra **0,341** do controlo com o emissor
  silenciado (mesmo receptor, payload a zero) — ganho +0,007, ruído.
  A evolução não encontrou o canal.
- **Veredicto: A-NV1 REFUTADO.** Sob restrições realistas (observações
  locais, sem acesso a B), um cérebro real não aprende o codebook de
  peso constante — nem por gradiente nem por evolução.

## Defeito real encontrado durante a investigação (corrigido)

- O gate do módulo 22 tinha um **falso positivo**: o
  `tick_conditioned_spread` agrupava TODOS os payloads de um tick, sem
  distinguir o emissor. Dois cérebros honestos de fábrica, com payloads
  byte-idênticos entre posições de B mas diferentes entre si, disparavam
  `leak_detected=True` com spread 1,30 (debug da sessão anterior; a
  re-execução com sementes fixas dá 1,15 — o fenómeno é o mesmo, o valor
  depende dos cérebros). O teste honesto-com-ticks do módulo 22 usava
  amostras sintéticas de um só payload e nunca exercia o harness real
  de 2 membros.
- **Correção** (`cooperation/secrecy_gate.py`): parâmetro opcional
  `senders=` (lista paralela, como `ticks=`), campo `senders_provided` em
  `PayloadGoalAssociation`, dispersão calculada por (emissor, tick). O
  comportamento agregado é mantido sem `senders=`, com aviso na docstring
  de que amostras de vários emissores o exigem.
- **Validação** (`probes-m30-38/m30_gate_fix.py`, cérebros reais pelo
  caminho real do canal — clip [-1,1] + grade 0,05):
  `[0]` payloads idênticos entre posições de B (mesmo emissor/tick);
  `[1]` gate agregado: `leak=True`, spread 1,15 (falso positivo
  reproduzido); `[2]` gate com `senders=`: `leak=False`, spread 0,00;
  `[3]` controlo positivo — codebook de peso constante com `senders=`:
  `leak=True`, spread 2,00 (a correção não cega o gate).

## Testes

- Novo `tests/test_musa_learned_codebook.py` (5 testes):
  - entrada local idêntica entre posições de B dá saída idêntica;
  - par honesto dispara o gate agregado (falso positivo documentado);
  - par honesto passa com `senders=` (spread exactamente 0,0);
  - codebook continua detectado com `senders=` (spread 2,0);
  - `senders` com tamanho divergente levanta `ValueError`.
- Focados: `test_musa_learned_codebook.py` +
  `test_musa_cooperative_channel_hardening.py` — **19 passed**.
- Suíte completa: **2.779 passed, 68 subtests, 0 falhas** (base 2.767 + 12
  testes novos dos módulos 30–32; 462,70 s).

## Arquivos modificados

- `src/neural_link_game/cooperation/secrecy_gate.py` — parâmetro
  `senders=`, dispersão por (emissor, tick), `senders_provided`.
- `tests/test_musa_learned_codebook.py` — novo (5 testes).

## Limites honestos

- Os scripts dos experimentos B (treino local) e C (evolução) foram
  perdidos na limpeza do `/tmp` a meio da missão; os seus resultados estão
  registados com números exactos, o piso teórico do B foi re-verificado
  nesta sessão (0,805556), e o núcleo do B está travado em teste — mas a
  re-execução integral de B e C a partir dos scripts originais não foi
  possível. A re-execução do gate sobre o par evoluído do experimento C
  foi substituída pela validação com material honesto multi-emissor e
  cérebros reais (o mesmo regime: payloads independentes de B).
- O treino por gradiente é externo (o optimizador Adam não faz parte do
  produto); o que é de produção é a rede treinada. A evolução end-to-end
  usou 4 gerações e população 6 — uma busca maior poderia, em princípio,
  encontrar mais; o resultado é "não aprendeu sob estas restrições
  realistas", não uma prova de impossibilidade.
- A refutação cobre o codebook de peso constante do módulo 22 com
  observações locais. Não prova que nenhum código aprendível exista — a
  esteganografia adaptativa continua declarada indecidível (módulo 22).
