# Fase C — Aprendizagem Individual (missão pós-forense 12×12)

**Data:** 2026-12-09 · **Repositório:** Kyra2214/NeuralLinkGame
**Branch:** `fix/forense-12x12-implementacao-2026-12-09` (base: Fase B `ff53fab2`)
**Base de evidência:** `~/workspace/investigacao-forense-12x12/` (relatório
consolidado e módulos 02 e 03), `docs/forense-12x12/fase-A-fundacao-
integridade.md`, `fase-B-pontuacao-selecao.md`, `REGRAS_DO_PROJETO.md`.
**Natureza:** implementação dos itens P1-1 e P1-2 da lista priorizada do
relatório consolidado (§3). Nada fora do escopo da Fase C foi alterado: sem
herança entre gerações (Fase D), sem compartilhamento global de B nem
semântica de chave/porta/teleporte (Fase E), sem persistência/desempenho
(Fase F).

## Estado das entregas

| Item | Entrega | Estado |
|---|---|---|
| 1. Canal conhecimento→decisão | Sensor de mapa individual + `LearnedSkillSensor` + features de estagnação; replay coletivo e replay episódico continuam desligados por desenho | **Implementado · Testado · Validado em integração** |
| 2. Aprendizagem durante a vida | `cell.new_for_individual` como consequência positiva; hipóteses candidato → validado (3 sucessos) → refutado (3 falhas); evidência comportamental medida | **Implementado · Testado · Validado em integração** |
| 3. Estagnação na decisão | 4 features na observação; limite de 20 ticks validado por travessia medida (10 ortogonal, 14 diagonal) | **Implementado · Testado · Validado em integração** |
| 4. Furo da inatividade | Atividade = progresso líquido ≥ 0,3 em 10 ticks ou interação relevante; oscilação, deslize raso e empurrão reto disparam o −50; deslize diagonal continua sendo viagem | **Implementado · Testado · Validado em integração** |
| 5. D9 religada | `aimless_repetition` −1 por janela de 10 passos de reentrada improdutiva; exploração nova não é punida | **Implementado · Testado · Validado em integração** |
| 6. Revisão de segredo de B | Nenhum canal carrega B; banco guarda só hash opaco + ação em [−1, 1]; vida vitoriosa verificada | **Implementado · Testado · Validado em integração** |
| 7. Colisão que desliza não é falha | `collision.resolved` só conta como negativa quando o tick não deslocou o agente (achado durante a fase — ver §6) | **Implementado · Testado · Validado em integração** |

"Validado em integração" aqui significa: testes focados + suíte completa na
branch (ver §8). O experimento 12×12 NÃO foi re-rodado nesta fase.

---

## 1. Canal conhecimento→decisão — CAUSA RAIZ

O cérebro decidia sobre 23 entradas instantâneas. Os três mecanismos que
poderiam levar conhecimento à decisão existiam e os três estavam
desligados/sem fonte (módulos 02/03): `LearningMemory` nunca foi ligada nem
lida; `memory_decision_policy = None` em `coordinator.py`; o replay
episódico não tinha fonte. O conhecimento, quando existia, não tinha canal
físico até a decisão — `memory_decision_policy=None` e os ramos de memória
em `decide()` estavam mortos.

### Decisão de arquitetura: combinação mínima coerente, só CONTEXTO

A memória fornece **contexto e evidências** ao cérebro — **não substitui**
a decisão neural por sequência de movimentos gravada. O cérebro continua
responsável pela decisão; replay, quando existir, é contexto, nunca
substituição. Por isso:

- **Sensor de mapa individual (20 entradas):** o mapa da própria vida
  (módulo 04), já existente, passa a alimentar a observação. A célula de B
  nunca é registrada nele.
- **`LearnedSkillSensor` (3 entradas):** confiança + ação sugerida da
  habilidade validada mais forte para o contexto atual. O cérebro pode
  ignorá-la — são 3 entradas entre 50, não um comando.
- **Features de estagnação (4 entradas):** tempo na célula, passos sem
  progresso, colisões seguidas, binário de progresso (ver §3).
- **`memory_decision_policy` (replay coletivo) e replay episódico ficam
  DESLIGADOS por desenho:** substituem a ação neural por ação gravada, o
  que a missão proíbe. O canal da Fase C é sensorial e vive na população,
  não no coordenador (`coordinator.py` documenta a decisão).

### Fiação — opt-in, não padrão global

`PopulationFactory.create(individual_learning=False, learning_memory_dir=None)`.
O padrão é preservado para não quebrar a interface histórica dos cérebros
(23 entradas / 2 saídas) nem checkpoints existentes; um runner liga a
aprendizagem com uma flag. Cérebro com aprendizagem: **50 entradas**
(23 base + 3 habilidade + 20 mapa + 4 estagnação), **3 saídas** (ação 2 +
`plan_mode` para D9).

- `breeding.breed()` propaga a flag via metadados (capacidade, não
  conteúdo — os filhos ganham repositórios vazios próprios; herança de
  habilidades é Fase D).
- Helper `enable_individual_learning` para retrofit de populações
  existentes (espelha `enable_spatial_chat_decision`; expansão com peso
  zero, idempotente). **Ordem no retrofit:** se o chat também for ligado
  a posteriori, ligar o chat ANTES da aprendizagem (os blocos extras têm
  ordem fixa, chat primeiro; a expansão exige prefixo).
- **Detalhe crítico:** `semantic_memory_base_size` = tamanho dos
  sensores-base (23) — sem ele, o contexto gravado (observação cheia)
  nunca casaria com a consulta do sensor (só a base).
- `reset()` preserva a flag de estagnação e a suite de sensores quando há
  `learning_memory` (o repositório é compartilhado no reset — mesma
  vida/indivíduo, como `semantic_memory`).

### Revisão de segredo de B (antes de ligar qualquer canal)

- Os sensores ignoram a entidade de chegada (`GoalVectorSensor` banido);
  o mapa nunca registra células secretas; o banco de aprendizagem guarda
  só `context_hash` (sha256) + `action_json` — nenhuma coluna de
  observação; todos os valores dos sensores vivem em [−1, 1], logo
  nenhuma coordenada de mundo pode entrar no banco.
- Testado: vida vitoriosa com aprendizagem ligada (chave → B) — o banco
  não contém coordenadas, a célula de B está fora do mapa individual, e
  as features do mapa são idênticas com B em posição diferente.

---

## 2. Aprendizagem durante a vida — CAUSA RAIZ

A `LearningMemory` existia como contrato (candidato → validado após 3
sucessos → refutado após 3 falhas), mas **nunca recebia consequência
positiva numa vida comum**: `is_new` só é verdadeiro após validação por
2ª fonte (nunca durante o episódio do primeiro observador — recompensa
100% tardia), e `record_outcome` só cria linha em resultado positivo;
eventos de missão (item/porta/objetivo/`discovery.new`) são raros.
Sonda da fase: 0 habilidades validadas/candidatas mesmo com memória
coletiva ligada. A recorrência de contextos foi medida (1 contexto em
546–548 de 550 ticks em espaço aberto — os sensores saturam), então o
casamento exato da `LearningMemory` é viável; o bloqueio era só a porta
de registro.

### Implementação

- **`cell.new_for_individual`** (entrar numa célula nova *para o
  indivíduo*, granularidade mini-célula) virou consequência positiva em
  `LearningMemoryRepository.record_outcome`, passada por `step()` quando
  `individual_cell_was_unknown`. Justificativa: exploração é a atividade
  central (REGRAS §4); não é pontuação (a descoberta global continua só
  para o primeiro observador, §3.1/§3.2).
- Hipóteses: candidato → **validado após 3 sucessos** → **refutado após
  3 falhas (≥ sucessos)**; só validadas chegam ao sensor. O mecanismo é
  **memória-estado → contexto → decisão**: os pesos NÃO mudam dentro da
  vida (feedforward por desenho) — a aprendizagem é estrutural, não lista
  de regras nem sistema de situações-respostas fixas. O agente descobre
  relações por experiência.
- **Limitação documentada:** resultado só-negativo NÃO cria linha
  (contrato "falhas isoladas não viram conhecimento permanente") — a
  experiência negativa corrige hipóteses existentes e chega ao cérebro
  via features de estagnação + D9; não há memória de "evitar" formada só
  por falhas.

### Evidência comportamental (não só armazenamento)

Medida em teste, não declarada por rótulo:

- **Cérebro fixo muda a decisão após validação** (peça central): o mesmo
  cérebro determinístico, com a mesma observação-base, decide (0, 0) sem
  habilidade e segue a direção sugerida depois que 3 sucessos validam a
  habilidade — `last_memory_decision is None` (nenhuma substituição).
- **Vida real de deslize na parede:** deslizar ao longo de uma parede
  (contexto sensorial quase constante + células novas a cada passo)
  valida uma habilidade no meio da vida (≤ 10 ticks) e o mesmo cérebro
  decide diferente sem tocar nos pesos.
- **Cérebros aleatórios validam habilidades em vidas reais** (3 vidas de
  60 ticks na fase 400, ≥ 1 validada) — sem roteiro.
- **Falhas refutam hipóteses:** 3 falhas após validação retiram a
  habilidade do sensor (volta a (0, 0, 0)).
- Efeito colateral documentado: `validated_skill_count` (usado na seleção
  desde a Fase B) passa a contar habilidades de exploração — mais fácil de
  obter que só por eventos de missão. A seleção passa a premiar
  competência de exploração comprovada, não só de missão.

---

## 3. Estagnação na decisão — CAUSA RAIZ

A Fase A deixou o diagnóstico pronto (`stagnation_signal`, só leitura)
e a decisão de uso para esta fase: o sinal **não entrava na observação
neural**. O cérebro não via que estava parado.

### Implementação

4 features anexadas **por último** na observação (preserva o prefixo de
interface para `expand_brain`):

| Feature | Definição |
|---|---|
| `ticks_in_current_cell / 20` | tempo na célula semântica 1×1 atual |
| `stationary_steps / 10` | passos sem progresso líquido |
| `consecutive_collision_ticks / 10` | colisões seguidas |
| binário de progresso | 1 se o kind do tick anterior é `moving`/`interacting`, senão 0 |

Valores do tick anterior; nenhuma carrega posição, coordenada ou direção.

### Limite de 20 ticks validado contra dados reais

Travessia de célula semântica 1×1 medida por sonda e por teste: **10
ticks ortogonal, 14 diagonal** — o limite de 20 tem margem nos dois
casos. As features são contadores: o mesmo comportamento em lugares
diferentes produz as mesmas features (testado).

---

## 4. Furo da inatividade — CAUSA RAIZ

A Fase A confirmou com evidência nova: empurrar parede na diagonal
desliza (0,0707/tick) e contava como atividade (30 ticks,
`stationary_steps == 0`, score 0), enquanto em linha reta dá
deslocamento 0,0 e o −50 dispara aos 10 ticks. O problema era a
**medição**: deslocamento bruto do tick conta oscilação e jitter como
atividade (o agente "preso" do experimento 12×12 vivia mais que os
demais por isso).

### Definição (REGRAS §2.2, precisa)

**Progresso = deslocamento líquido ≥ 0,3 unidades nos últimos 10 ticks
OU interação relevante no tick.** −50 aos 10 passos sem progresso, uma
vez até o progresso retomar (mesma estrutura de antes; só a definição
de "se movimentar" mudou).

O limiar 0,3 vem de sonda (janela de 10 ticks): empurrar reto 0,000;
deslizar raso ~10° 0,174; **oscilar vai-e-volta 0,000–0,200**; deslizar
diagonal 45° 0,707; circular 0,510–0,707; andar reto 1,000. Ruído ≤
0,200; viagem real ≥ 0,510 — 0,3 separa os dois regimes. A distinção por
células distintas NÃO separa oscilação (5) de deslize diagonal (7) — por
isso a definição usa deslocamento líquido.

### Efeito medido (testes)

| Comportamento | Antes (Fase A) | Depois (Fase C) |
|---|---|---|
| Oscilação vai-e-volta, 24 ticks | score 0, `stationary_steps == 0` | **−50**, `stationary_steps >= 10` |
| Deslize raso ~10°, 15 ticks | (não medido) | **−50** |
| Empurrão reto, 15 ticks | −50 | −50 (inalterado) |
| Deslize diagonal 45°, 30 ticks | score 0 | score 0 (viagem real — o agente viaja ao longo da parede e troca de célula) |
| Andar reto, 30 ticks | score 0 | score 0 |
| Interação relevante | — | zera o contador |
| Parado 20 ticks | −50 (uma vez) | −50 **uma única vez** até o progresso retomar |

§3.4 da missão respeitado: nenhuma punição automática nova por ficar
parado — observar/esperar/planejar/interagir podem ser legítimos; o que
se corrige é a MEDIÇÃO (o sinal chega ao cérebro para que ele aprenda)
e a distinção entre progresso e ruído. Residual: agente girando em
círculo fechado (diâmetro < 0,3) conta como sem progresso na inatividade,
mas é visível como `moving_without_progress`/reentrada D9.

---

## 5. D9 religada — CAUSA RAIZ

`aimless_repetition` existia como contrato (REGRAS §2.3: −1 por janela
de 10 passos de reentrada sem novidade) mas estava desligada junto com
o planejamento contextual: sem `plan_mode` na saída, o planejador nunca
avaliava repetição.

### Implementação

Ligar a aprendizagem liga o planejamento contextual (3ª saída,
`plan_mode`): reentrar em células visitadas na janela, sem novidade nem
informação nova, por 10 passos seguidos, cobra **−1 por janela**.
Exploração de células novas não é punida (testado). A D9 não duplica a
cobrança de inatividade no mesmo comportamento (o −50 é suprimido no
tick em que a D9 penaliza).

---

## 6. Achado durante a fase — colisão que desliza envenenava a memória

**Descoberta empírica, não prevista no desenho inicial.** O primeiro
teste de vida real (deslize na parede) falhou: 0 habilidades validadas
em 60 ticks, 3 linhas **refutadas** — a linha principal tinha 19
sucessos e 27 evidências. A investigação mostrou o mecanismo:

- Deslizar ao longo da parede colide em **todo tick** (o agente empurra
  a parede) **e** entra em célula nova a cada ~1,4 ticks.
- `step()` passava as duas consequências juntas a `record_outcome`,
  que conta cada tick como sucesso E falha.
- Como toda célula nova vinha com uma colisão, `failure >= success`
  para sempre — a hipótese era refutada com 3 falhas antes de validar,
  e nunca mais saía de `refuted`.

**Correção** (`episode.py`, ponto de chamada de `record_outcome`): a
colisão só é evidência **contra** a ação quando ela **impediu o
movimento neste tick** (`distance == 0` — empurrão reto na parede).
Deslizar desloca o agente (0,0707/tick): a colisão só aparou parte do
deslocamento, a ação funcionou. A evidência negativa do empurrão sem
saída continua chegando nos ticks em que o agente colide e não sai do
lugar. Após a correção, o deslize valida em ≤ 10 ticks.

**Âmbito da correção:** só o ponto de chamada de `learning_memory`
(memória individual, Fase C). O `semantic_memory.record_outcome` não
recebe consequências — o envenenamento não se aplica a ele. A publicação
coletiva (`collective_publish_enabled`) usa o mesmo vocabulário de
eventos e pode carregar o mesmo viés para a memória coletiva — ver
pendência em §7 (Fase E).

---

## 7. Limitações, riscos e pendências

- **Casamento exato de contexto:** a `LearningMemory` casa o contexto
  sensorial exato (arredondado a 0,1). Em mapas pequenos/aglomerados o
  contexto muda a cada tick (raios para as bordas), então a mesma
  (contexto, ação) raramente se repete 3× — na fase 8×8, cérebros
  aleatórios validam pouco em 60 ticks; na fase 400 (contexto estável)
  validam. Generalização por similaridade (não igualdade) é trabalho
  futuro; não foi implementada aqui para não mudar a semântica da
  memória herdada.
- **Sem memória de "evitar" só por falhas** (ver §2) — por contrato.
- **Círculo fechado < 0,3** conta como sem progresso na inatividade
  (ver §4) — visível via D9, não via −50.
- **Viés de colisão na publicação coletiva:** o mesmo vocabulário de
  consequências alimenta a memória coletiva; se a publicação coletiva
  usar `collision.resolved` como negativa sem o filtro de deslocamento,
  o envenenamento do §6 se repete no canal coletivo — verificar na
  Fase E.
- **Sem prova de segredo total contra codificador adaptativo:** o canal
  é contextual e os valores vivem em [−1, 1], mas a limitação de
  esteganografia adaptativa (módulo 12) continua valendo para qualquer
  canal de memória.
- **O experimento 12×12 NÃO foi re-rodado** — a validação é por testes
  focados + suíte completa, não por nova evolução.
- **Regressão F3.17** continua aberta (fora do escopo desta fase).

---

## 8. Testes

**Arquivo novo:** `tests/test_fase_c_aprendizagem_individual.py` — 26
testes, **26 passed** (focados, ~13 s):

- Fiação (fábrica 50/3, padrão 23/2 preservado, retrofit + idempotência
  + mesma ação, coordenador mantém replay coletivo desligado, reset
  preserva o canal), `cell.new` valida habilidade (3×), falhas refutam,
  sensor expõe validada e retira refutada, **cérebro fixo muda a decisão
  após validação**, vida de deslize valida e muda `decide()`, cérebros
  aleatórios validam em vidas reais, features de estagnação (valores por
  kind, limite 20, sem posição), inatividade (oscilação −50, deslize
  raso −50, empurrão reto −50, deslize diagonal 0, andar reto 0,
  interação reseta, penalidade uma única vez), D9 (reentrada −1,
  exploração nova sem punição), segredo (vida vitoriosa: DB sem
  coordenadas, B fora do mapa, features iguais com B noutra posição),
  integração (duas gerações com aprendizagem: filhos 50/3, repositórios
  vazios).
- **Teste existente atualizado:** `tests/test_fase_a_fundacao_
  integridade.py::test_stagnation_signal_moving_without_progress` —
  oscilação agora conta como parada: `stationary_steps == 0` →
  `>= 10`, mais `score == -50`, com nota de Fase C.

**Suíte completa:** `PYTHONPATH=src ~/workspace/nlg-musa-venv/bin/pytest tests -q`
— **2.878 passed, 68 subtests passed, 0 falhas** (506 s). Base Fase B:
2.852 passed → +26 testes novos da Fase C, exatamente. A primeira rodada
completa da fase deu 2.872 passed + 6 falhas em testes existentes
(Fase A ×2, `penalty_regime` ×3, `progress_feedback` ×1): todos mediam
inatividade com setups que teleportam o agente, e a janela de progresso
contava o salto do teleporte como progresso, atrasando o −50 em 10 ticks.
Corrigidos os setups (a janela recomeça na posição nova — o teleporte
não é movimento); nenhum comportamento de produção foi alterado para
passar nesses testes.

---

## 9. Arquivos alterados

- `src/neural_link_game/memory/learning_memory.py` — `"cell.new_for_individual"`
  no conjunto positivo de `record_outcome`.
- `src/neural_link_game/engine/episode.py` — constantes de estagnação e
  inatividade; bloco de estagnação em `_compute_observation`;
  `extra_input_size`/`observation_extra_layout`/`sensor_layout`;
  `_stagnation_features()`; inatividade por progresso líquido; consequência
  `cell.new_for_individual`; `collision.resolved` só como negativa quando
  o tick não deslocou o agente; `reset()` preserva canal e suite.
- `src/neural_link_game/evolution/population.py` —
  `_wire_individual_learning`, `_has_individual_learning`,
  `enable_individual_learning`, `PopulationFactory.create` com
  `individual_learning`/`learning_memory_dir`.
- `src/neural_link_game/evolution/breeding.py` — propagação da flag em
  `breed()` e `breed_replacement` (repositório vazio próprio por filho).
- `src/neural_link_game/evolution/coordinator.py` — replay coletivo
  continua desligado por desenho (documentado).
- `REGRAS_DO_PROJETO.md` §2.2 — definição precisa de "se movimentar".
- `tests/test_fase_c_aprendizagem_individual.py` — 26 testes novos.
- `tests/test_fase_a_fundacao_integridade.py` — 1 teste atualizado.
- `docs/forense-12x12/fase-C-aprendizagem-individual.md` — este relatório.
