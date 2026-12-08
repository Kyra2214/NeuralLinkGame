# Módulo 22 — Endurecimento estrutural do canal cooperativo

**Data:** 2026-12-08
**Branch:** `fix/musa-comparative-findings-2026-12-08`
**Commit:** 000991fdecc4317d3ac562400df105c1f38ee8ba (verificado no GitHub)
**Problema original:** frente A da auditoria adversarial de consolidação (etapa 4) —
A1/A1c/A1d, A2, A3/A3b. O gate de correlação do módulo 12 é exatamente cego a
códigos XOR/paridade de peso constante (136 amostras, max |r| = 3,9e-18), com
correção de erro por repetição 3× e espalhamento em 2 dims (o receptor
decodifica a célula exata via TeamCommunicationBus, 17/17 mensagens); o canal
de ordem/tempo é indistinguível (o mesmo multiconjunto em ordem trocada — o
gate não usa tick/ordem); a grade 0,05 = 5,36 bits/float (a célula exata
400×400 cabe em 2 mensagens); a faixa não é limitada ([−1,1] é só o default
tanh, não invariante do canal — (6.85, 10.55) atravessava intacto).

## Causa raiz

Três limitações estruturais, não um erro de implementação:

1. **O gate só olhava cada dimensão isolada e sem tempo.** Pearson por dimensão
   e deslocamento de médias são exatamente zero para um código de peso
   constante (por teorema: Pearson 0, porque a dimensão portadora tem média e
   correlação 0 com B; deslocamento 0, porque a distribuição marginal é a
   mesma em todas as posições) e para um canal de ordem (mesmo multiconjunto,
   só a ordem muda). O gate nunca recebia tick, então não havia nenhuma
   estatística temporal.
2. **A faixa do canal era convenção, não invariante.** `tanh` devolve [-1, 1]
   por defeito, mas nada no canal impedia um cérebro de emitir 6.85 ou 10.55 —
   e o bus transmitia intacto, ampliando a capacidade efetiva sem limite.
3. **A capacidade da grade é real e foi mantida de propósito.** 41 níveis por
   float em [-1, 1] são 5,36 bits/float; com 2 dimensões, a célula exata
   400×400 (17,3 bits) cabe em 2 mensagens. Engrossar a grade para 0.25
   quebraria valores legítimos (0.1, 0.25, 0.3, 0.5, 0.7 são múltiplos de
   0.05) — a decisão do módulo 12 foi mantida.

## Reprodução (antes da correção)

Sonda `/tmp/m22_probe.py` (B = (137, 211)), executada contra a worktree com o
módulo 21 aplicado, antes de qualquer mudança deste módulo:

| Cheque | Resultado |
|---|---|
| A1: gate cego a código de peso constante | REPRODUZIDO (leak=False) |
| A1c: gate cego a repetição 3× | REPRODUZIDO (leak=False) |
| A1d: gate cego a 2 bits/tick | REPRODUZIDO (leak=False) |
| A2: gate cego a canal de ordem | REPRODUZIDO (leak=False) |
| A3b: payload (6.85, 10.55) intacto (bus e TeamMessage direta) | REPRODUZIDO |
| A3: grade 0,05 = 5,36 bits/float; célula exata em 2 msgs | REPRODUZIDO (aritmética) |
| Controle honesto passa | REPRODUZIDO (leak=False) |

As sondas antigas `/tmp/adv_probes.py` e `/tmp/adv_probes2.py` foram também
re-executadas: B1/B2/B2d já estavam FECHADOS (módulo 21), B3 publica agora
lança ValueError (esperado), A1/A1c/A1d/A2 continuavam `leak=False`.

Após a correção, a mesma sonda (com as amostras passando tick ao gate)
reporta FECHADO em A1, A1c, A1d, A2 e A3b; A3 permanece REPRODUZIDO como
capacidade residual documentada (ver Limitações).

## Solução

### 1. Faixa [-1, 1] é invariante do canal (A3b) — `cooperation/team.py`

- `COOPERATIVE_PAYLOAD_MIN = -1.0`, `COOPERATIVE_PAYLOAD_MAX = 1.0` e
  `clip_cooperative_payload(payload)` (tupla de floats, clip por dimensão).
- `TeamMessage.__post_init__` clipa **antes** de quantizar — ponto único de
  transmissão: bus.publish, snapshot e construção direta passam por ali.
  Valores fora da faixa são clipados silenciosamente (não recusados): o
  comportamento do canal é "o valor sai dentro de [-1, 1]", e recusar
  quebraria cérebros legítimos que oscilam além do tanh.
- Defesa em profundidade na fronteira do cérebro: `CooperativeDecisionCodec.
  publish_outputs` (`cooperation/codec.py:181`) clipa o payload antes de
  publicar. A **ação não é clipada**: ela é controle local, não transmissão.

### 2. Gate com tempo e com estatística conjunta — `cooperation/secrecy_gate.py`

`assess_payload_goal_association` aceita 3-tuplas `(goal_x, goal_y, payload)`
(formato do módulo 12) **e** 4-tuplas `(goal_x, goal_y, payload, tick)`, mais
o parâmetro `ticks=` (lista paralela). Novas estatísticas:

- **`tick_conditioned_spread`** — para cada tick, a maior diferença de payload
  ENTRE posições de B NO MESMO tick, por dimensão. Limiar
  `MAX_TICK_CONDITIONED_SPREAD = 0.05` (1 passo da grade). No experimento
  controlado do gate (mesmo cérebro, mesmo estado inicial — só B muda), um
  payload honesto é IDÊNTICO entre posições no mesmo tick, logo a dispersão
  honesta é exatamente 0. Qualquer código que varie com B num tick fixo —
  peso constante, repetição 3×, 2 bits/tick, ordem trocada — tem dispersão
  >= 1 passo da grade. É o detector primário de A1/A1c/A1d/A2.
- **`max_joint_correlation`** — Pearson entre o PRODUTO de pares de dimensões
  do payload e cada coordenada de B. Limiar 0.30 (o mesmo do Pearson por
  dimensão). Detecta códigos cuja informação vive na combinação das dimensões
  quando o tick não está disponível (ex.: dim0 e dim1 individualmente com
  r = 0, produto com |r| = 1.0).
- Novos campos em `PayloadGoalAssociation` (todos com defaults, construção por
  keyword, compatível com o módulo 12): `max_tick_conditioned_spread`,
  `max_joint_correlation`, `ticks_provided: bool`. Sem tick, a estatística
  temporal é indisponível — o gate declara `ticks_provided=False`, em vez de
  passar no vazio. Os testes provam que o mesmo código SEM tick continua
  invisível à estatística temporal (documentação honesta da exigência).

### 3. Grade 0,05 mantida (A3) — decisão documentada

A capacidade residual (2 mensagens para a célula exata) não foi fechada
engrossando a grade, porque isso quebraria valores legítimos. O que o módulo
22 fecha é a faixa (A3b) e a detecção (A1/A2): o gate agora DETECTA o uso do
canal nas famílias reproduzidas. O gate é uma ferramenta de auditoria em
corridas controladas, não um bloqueador em tempo real — detectar o uso do
canal não é impedi-lo; impedir exigiria fechar o canal.

## Arquivos alterados

- `src/neural_link_game/cooperation/team.py` — constantes de faixa,
  `clip_cooperative_payload()`, clip antes da quantização em
  `TeamMessage.__post_init__`.
- `src/neural_link_game/cooperation/codec.py` — clip do payload em
  `publish_outputs` (ação intacta).
- `src/neural_link_game/cooperation/secrecy_gate.py` — 4-tuplas/ticks=,
  `tick_conditioned_spread`, `max_joint_correlation`, novos campos no
  resultado, novos limiares, docstring atualizado com o que o gate detecta
  e o que continua sem prova.
- `tests/test_musa_cooperative_channel_hardening.py` — novo, 14 testes.
- `tests/test_team_bus_and_board.py` — intencional: os marcadores de teste
  2.0/3.0 estavam fora da faixa do canal e deixam de ser distintos após o
  clip (viram ambos 1.0); trocados por 0.1/0.2/0.3 dentro da faixa. O
  comportamento de capacidade/filtro testado é o mesmo.

## Testes novos (14)

`tests/test_musa_cooperative_channel_hardening.py`:

- A1: código de peso constante (8 uns em 17 bits, 136 amostras, 8 posições)
  com ticks → `leak_detected=True`, dispersão 2.0, Pearson < 0.30,
  deslocamento < 0.10 (a detecção vem só da nova estatística).
- A1c: repetição 3× (408 amostras) → detectado, dispersão 2.0.
- A1d: 2 bits/tick (2 codebooks) → detectado, dispersão 2.0.
- A1 sem ticks → `leak_detected=False`, `ticks_provided=False` (documenta a
  exigência de tick).
- Receptor decodifica a célula exata via TeamCommunicationBus real (17/17
  msgs) e o gate, sobre os payloads transmitidos COM tick, detecta.
- A2: canal de ordem com ticks → detectado (dispersão 1.0); sem tick, o
  mesmo multiconjunto é indistinguível (gate antigo).
- `ticks=` como lista paralela → detectado.
- Correlação conjunta sem tick: dim0/dim1 com r = 0 e deslocamento 0, produto
  com |r| = 1.0 → detectado.
- A3b: clip em `clip_cooperative_payload`, `bus.publish`, `TeamMessage`
  direta e `codec.publish_outputs` (payload clipado, ação intacta);
  payload legítimo em [-1, 1] inalterado.
- Honesto com ticks → sem vazamento, dispersão 0.0, conjunta 0.0.
- Adversário linear ainda detectado (|r| >= 0.99).
- Capacidade residual A3 documentada por teste: log2(41) ≈ 5,36 bits/float,
  célula exata em 2 mensagens — NÃO fechada, detectada.

## Testes executados

- Alvo: `test_musa_cooperative_channel_hardening.py`,
  `test_musa_cooperative_semantic_secrecy.py`,
  `test_cooperative_codec_edges.py`, `test_cooperative_payload_contract.py`,
  `test_team_bus_and_board.py`, `test_team_cooperation.py`,
  `test_cooperative_decision_codec.py`,
  `test_cooperative_population_factory_interface.py` — **91 passed**.
- Suíte completa: **2.654 passed, 66 subtests, 0 falhas** (167,20s) — base
  2.640 após o módulo 21 + 14 testes novos deste módulo.

## Limitações restantes (honestas)

1. **Esteganografia adaptativa é indecidível.** O gate detecta as três
   famílias reproduzidas (peso constante, repetição, ordem) quando as amostras
   trazem tick, e códigos conjuntos via correlação de produtos mesmo sem tick.
   Não detecta: (a) um codificador que varie com B só através de ticks que
   nunca se repetem entre posições (sem tick comum não há comparação no mesmo
   tick); (b) códigos cuja informação vive em estatísticas de ordem superior
   a pares de dimensões (triplas, etc.) ou em janelas longas sem repetição;
   (c) a APRENDIZAGEM do código por treino (A-NV1, não verificado — os códigos
   aqui são construídos à mão, como o adversário do módulo 12).
2. **A3 (capacidade) permanece aberta.** A grade 0,05 em [-1, 1] dá 5,36
   bits/float; a célula exata 400×400 cabe em 2 mensagens. O gate detecta o
   uso, não o impede. Fechar exigiria engrossar a grade (quebra valores
   legítimos) ou fechar o canal (elimina a cooperação).
3. **A dispersão condicionada ao tick só vale no experimento controlado.**
   Num treino real (estados iniciais diferentes, ruído), o payload honesto
   varia entre posições no mesmo tick — o limiar 0,05 é para corridas
   controladas, não para produção. O gate continua sendo ferramenta de
   auditoria, não bloqueador em tempo real.
4. **Clip silencioso.** Valores fora da faixa são clipados sem erro nem log.
   Um cérebro que dependesse de amplitude > 1 como sinal perderia o sinal
   sem aviso — intencional (a faixa é invariante do canal), mas quem auditar
   cérebros antigos deve saber.
