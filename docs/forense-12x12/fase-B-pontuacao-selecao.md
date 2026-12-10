# Fase B — Pontuação e Seleção (missão pós-forense 12×12)

**Data:** 2026-12-09 · **Repositório:** Kyra2214/NeuralLinkGame
**Branch:** `fix/forense-12x12-implementacao-2026-12-09` (base: Fase A `7e32b9ff`)
**Base de evidência:** `~/workspace/investigacao-forense-12x12/` (relatório
consolidado e módulos 01 e 07), `docs/forense-12x12/fase-A-fundacao-
integridade.md`, `REGRAS_DO_PROJETO.md`, `docs/F1A1_STABLE_FITNESS.md`,
`docs/F1A3_REEVALUABLE_SELECTION.md`.
**Natureza:** implementação dos itens P0-1 e P1-3 da lista priorizada do
relatório consolidado (§3). Nada fora do escopo da Fase B foi alterado: sem
aprendizagem durante a vida (Fase C), sem herança (Fase D), sem
compartilhamento global de B nem semântica de chave/porta/teleporte
(Fase E), sem persistência/desempenho (Fase F).

## Estado das entregas

| Item | Entrega | Estado |
|---|---|---|
| 1. Tabela oficial de pontuação | Tabela + claims + `consume` + B_FOUND/B_ENTERED | **Implementado · Testado · Validado em integração** |
| 2. Correção do fitness e da seleção | Decisão P0-1 + chave missão-primeiro + padrão `stable` | **Implementado · Testado · Validado em integração** |
| 3. Competência validada | Integração do contrato existente (3 sucessos) na seleção | **Implementado · Testado · Validado em integração** |
| 4. Claims tardios/órfãos | Baixa auditada; recompensa tardia fora do ranking | **Implementado · Testado · Validado em integração** |
| 5. Produtores futuros (inimigo, derrotar, usar item) | Valores oficiais na tabela, sem produtor | **Pendente** (tabela definida; produtores nas fases correspondentes) |

"Validado em integração" aqui significa: reproduções antes/depois +
testes focados + suíte completa na branch (ver §7). O experimento 12×12
NÃO foi re-rodado nesta fase.

---

## 1. Tabela oficial de pontuação — CONFIRMADO, valores exatos

### Causa raiz

Não havia tabela: toda descoberta validada pagava **+2 fixo**
(`collective_memory.py`, `INSERT ... amount 2`), e chave, porta e B
valiam **0 pontos diretos** (`scoring.py:47-51`). O vencedor (38) ficou
em 3º e o fazendeiro de descobertas (142) foi a elite (módulo 01 §5).
A regra de projeto §3.1 ("primeira descoberta global: +2") tratava
todos os feitos como iguais, e §3.3 não definia nenhum bônus de
conclusão — qualquer valor de conclusão seria "inventado".

### Implementação

- **Novo `domain/scoring_table.py`** — única fonte dos valores, com as
  regras 1–10 da missão documentadas no cabeçalho:
  - `spatial-cell` (áreas) +1; `door-opened` / `entity-activated`
    (mecanismos) +2; `enemy-found` (inimigos) +2; `enemy-defeated`
    (derrotar inimigo) +10; `item-collected` (itens) +2; `item-used`
    (usar um item) +3; `final-point-found` (achar B — B_FOUND) +50;
    `phase-solution` (concluir o final — B_ENTERED) +100.
  - `reward_for_discovery()` devolve `None` sem valor oficial — nenhum
    claim é criado, nenhuma recompensa arbitrária é atribuída (regra 10).
- **Claims** (`collective_memory.py`): o valor do claim vem da tabela
  (o `INSERT ... SELECT` com `2` fixo virou seleção da primeira
  evidência + `INSERT` parametrizado). O backfill da migração v1→v2 foi
  reescrito em Python com a mesma semântica e a tabela (verificado com
  banco v1 sintético: `spatial-cell` → 1, `phase-solution` → 100,
  `objective-completion` → sem claim).
- **`ScoreTracker.consume`** (`scoring.py`): eventos `discovery.new`
  com tipo reconhecível pagam o valor da tabela (tipo via campo
  `discovery_kind` do evento — o `discovery_id` espacial no bus é só
  o digest opaco — ou via prefixo do `discovery_id`); sem tipo
  reconhecível, o fallback legado `ScorePolicy.new_discovery` (+2).
  `ScorePolicy` mantém os defaults históricos (testes existentes os
  afirmam); a tabela é a fonte oficial, a política é o fallback.
- **`objective-completion` não gera claim.** Decisão documentada: a
  conclusão de um objetivo intermediário já é paga pela descoberta do
  feito que a produziu (item coletado +2, porta aberta +2, solução da
  fase +100); pagar de novo seria pontuar o mesmo feito duas vezes
  (regra 1). O registro continua validado como conhecimento — só não
  há pagamento duplicado. Tipos futuros sem entrada na tabela também
  não geram claim.

### B_FOUND (+50) e B_ENTERED (+100) — eventos separados

- **B_FOUND** (`episode.py`): novo produtor `final-point-found:<fase>:
  <revisão>`, relatado uma única vez por vida quando o agente entra na
  célula semântica que contém B (alvo de objetivo REACH que é entidade
  de chegada — `_goal_semantic_cells()`). Encontrar ≠ concluir (regra 7):
  com os pré-requisitos por cumprir, o agente pode entrar na célula de
  B sem vencer; com eles cumpridos, a vitória é decidida no mesmo passo
  e os dois eventos são registrados juntos, separados. Há ainda um
  fallback no ramo da vitória para o caso degenerado (spawn sobre B).
- **B_ENTERED**: a `phase-solution` existente é o evento de conclusão
  efetiva (+100). Nenhum segundo evento de conclusão foi criado — um
  `goal-entered` adicional pagaria a conclusão duas vezes.
- **Segredo:** a descoberta carrega só o fato, sem coordenadas em
  nenhuma parte. O id é `final-point-found` (e não `goal-found`) porque
  o token `"goal"` é segredo de missão em `access_policy.py` e
  classificaria o id como `MISSION_SECRET` no bus; a consequência é só
  `{event, tick}`; a observação é a do agente (os sensores ignoram a
  entidade de chegada). Verificado em teste: o id e o payload do bus
  classificam `PUBLIC`. A política de compartilhamento/visibilidade dos
  registros B_FOUND é decisão da **Fase E** — aqui só existe a
  pontuação, com a semântica correta.
- **Sem distância até B:** B_FOUND é pertinência a célula (entrar na
  célula semântica de B), não distância; B_ENTERED é a conclusão do
  objetivo final. Nenhum dos dois usa distância geométrica até B como
  fitness ou componente de pontuação.

### O que NÃO mudou

- A validação por 2 fontes, o primeiro observador como autor do claim
  e a dedup por `record_id` continuam como antes — só o valor mudou.
- `ScorePolicy.new_discovery` continua +2 como fallback legado.
- A semântica do REACH (raio vs célula) **não** foi redefinida: é a
  decisão de desenho P2-3 do relatório consolidado, pendente. A
  consequência observada é que vencer pelo raio sem entrar na célula
  de B registra só B_ENTERED (+100) — testado explicitamente.

### Testes

Tabela exata; `None` sem valor oficial; claims +1/+100;
`objective-completion` valida sem claim; mesma descoberta paga 1×;
`consume` pela tabela (+1/+50/+100, fallback +2); B_FOUND sem
concluir (fase composta: entra na célula, sem vitória, claim +50);
vitória pelo raio sem B_FOUND (claim +100); entrar e vencer (dois
registros, claims +50 e +100); id opaco/PUBLIC sem coordenadas.

---

## 2. Correção do fitness e da seleção — DECISÃO P0-1

### Causa raiz (CONFIRMADO, módulos 01 e 07)

- `fitness_key = (score, completed, …)` (`evaluation.py:246-248`):
  o score bruto — dominado por recompensas tardias de descoberta —
  decidia; a conclusão só desempatava. O vencedor (38) ficou em 3º;
  a elite foi o fazendeiro (142).
- Aptidão não-estacionária: o clone exato da elite fez 142 → −50 na
  geração seguinte (0 descobertas — a novidade já fora consumida). O
  modo `"stable"`, criado exatamente para excluir esse efeito, existia
  mas **não era usado** (padrão `"score"`).
- 100% das descobertas tardias somadas em `complete_generation` antes
  do ranking (`coordinator.py:454`); 16 indivíduos "mortos por piso"
  terminaram com score final positivo.
- Morrer cedo era recompensado: gen 12, o melhor score (−1) era um
  morto; gen 20, 8 dos 15 selecionados estavam mortos. A morte (−1)
  interrompia o acúmulo de pressão (−10/janela); sobreviver acumulava
  −30 e morria por piso.

### Decisão (P0-1) — combinação justificada por evidência

**O critério oficial passa a ser o modo `"stable"` missão-primeiro,
agora como padrão** (`PopulationEvaluator` e `EvolutionCoordinator`,
antes `"score"`), **com a chave reavaliável estendida**:

```
(completed, progress, mission_milestones, validated_skills,
 discoveries, distinct_cells, survived, -deaths, -wrong_paths,
 -steps, genetic_novelty)
```

1. **conclusão da missão** (vitória) — primeiro, como no `"stable"`
   original (F1A3);
2. **resultado binário** (sem distância/direção/progresso até B);
3. **marcos da missão concluídos** (novo) — contagem de objetivos com
   status `COMPLETED` no episódio (`episode.objectives.statuses`):
   é o "vitória > chave > porta > exploração" da forense, genérico
   para qualquer fase (não só chave/porta/B);
4. **competências validadas** (novo — ver §3);
5. **descobertas individuais por identidade** (novas OU conhecidas —
   o que o indivíduo observou, não a recompensa global esgotável);
6. **células distintas visitadas** (trajetória do próprio indivíduo);
7. sobrevivência, mortes, caminhos errados, passos e novidade
   genética como desempates locais.

**Por que esta combinação, e não só `"stable"` puro:**

- O `"stable"` original já punha a vitória em primeiro, mas entre dois
  indivíduos sem vitória ele ordenava por descobertas — e o fazendeiro
  (40 descobertas, 0 marcos) ainda venceria o portador da chave (3
  descobertas, 2 marcos). Os marcos invertem isso com evidência local
  e reavaliável: coletar a chave e abrir a porta são progresso
  comprovado na missão, não novidade consumível.
- O score bruto (e o +100 da vitória) **não** entra na chave: o bônus
  de conclusão é contabilidade/auditoria, não um atalho. Criar um
  bônus de vitória que dominasse o ranking esconderia os demais
  problemas (a forense é explícita nisso) — a vitória decide como
  critério binário, não como 100 pontos que compram a elite.
- A exploração **não** foi eliminada: descobertas e células distintas
  continuam na chave, depois dos marcos e da competência. O que o
  critério impede é que acumular novidades domine a seleção acima da
  missão. A unidade de descoberta já é a célula semântica 1×1 (Fase A):
  "varrer minicélulas numa região pequena" não existe mais como
  estratégia — 106 minicélulas em 12 células contam 12, não 106 — e
  os marcos decidem antes das contagens.
- O modo `"score"` continua existindo, inalterado, como legado
  histórico (para auditoria/compatibilidade) — precisa ser pedido
  explicitamente. Os testes que documentavam o padrão antigo foram
  atualizados para pedi-lo explicitamente, sem mudar o comportamento
  do modo.

**Por que a recompensa tardia não distorce mais o ranking:**

- O ranking oficial não usa o score: nem a recompensa tardia (+1/+50/
  +100) nem a pressão entram na chave. O clone da elite tem a mesma
  chave estável que o original com o estado global mudado (testado:
  score 2 vs 0, mesma chave). A ordem de `complete_generation`
  (recompensa antes da avaliação) deixou de importar para a seleção.
- Morrer cedo não é mais vantagem: a pressão não entra na chave, e
  com o resto igual o sobrevivente vence (`survived`/`-deaths` como
  desempate — testado: morto com score −1 perde para sobrevivente com
  score −30 quando o resto é igual).

### O que NÃO mudou

- `stable_score`, `distinct_cells_visited`,
  `individual_discovery_count` e `individual_progress` (binário, sem
  distância) continuam como em F1A1/F1A3.
- `SelectionPolicy` (sobrevivência top 50%, elite 1) e `breeding.py`
  não mudaram: a elite passa a ser o melhor pelo novo critério
  (F1A4 já alinhava o elitismo ao ranking ativo).
- Nenhuma punição nova, nenhuma mudança de piso, pressão ou cenário.

### Testes

Caso 12×12 em miniatura (fazendeiro 142 vs vencedor 38: legado
ordena o fazendeiro em 1º, oficial ordena o vencedor); marcos vencem
contagem bruta de descobertas (2 marcos + 3 descobertas > 0 marcos +
40 descobertas); clone sem herança de novidade (score 2 vs 0, mesma
chave); morte nunca é vantagem com o resto igual; padrão do avaliador
é `stable` missão-primeiro; modo `"score"` mantém o formato histórico.

---

## 3. Competência validada — contrato existente integrado

### Contrato encontrado (não criado outro)

`memory/learning_memory.py`: `LearningMemoryRepository.
VALIDATION_SUCCESSES = 3` — uma habilidade (padrão
contexto→ação) só é `validated` após **3 sucessos** e com mais sucessos
que falhas (`record_outcome`); `query()` só devolve validadas. O
contrato já existia e já era alimentado por episódio
(`episode.py:1328-1346`, `record_outcome` por tick) — mas **nunca era
lido pela seleção**.

### Integração

- Novo `LearningMemoryRepository.validated_skill_count(individual_id)`:
  quantas habilidades `validated` listam o indivíduo entre os
  contribuidores. Só o repositório do próprio indivíduo conta;
  habilidades herdadas não contam (a competência medida é a dele,
  não a dos ancestrais).
- Novo componente `validated_skills` na chave reavaliável, depois dos
  marcos e antes das descobertas: sucesso comprovado e repetido vale
  mais que novidade avulsa; tentativa não soma nada (um candidato sem
  sucesso comprovado tem 0 aqui). Sem memória de aprendizagem ligada,
  0 — o componente é neutro nos fluxos que não a usam.
- Limitação explícita: o contrato valida a **habilidade** (padrão),
  não o indivíduo isoladamente — um contribuidor pode ter dado só 1
  dos 3 sucessos do padrão. O contador não distingue isso (a tabela
  não guarda contagem por contribuidor); é o melhor uso do contrato
  existente sem criar um sistema concorrente nem mudar o esquema.

### Testes

3 sucessos validam (1–2 não); tentativa sem consequência e falha
isolada não validam; desempate por competência na seleção (1 habilidade
validada vence 0, com o resto igual).

---

## 4. Claims tardios/órfãos — tratado

### Causa raiz (CONFIRMADO, módulo 07)

Claims validados entre gerações ficam órfãos: o primeiro observador é
de geração anterior e não existe na população atual; sem
`episode_memory`, `applied` permanece `False` e o claim é devolvido
por `pending_rewards()` **para sempre**, sem nunca ser pago nem
expurgado. Frequência no experimento: NÃO VERIFICÁVEL (SQLite apagado).

### Decisão e justificativa

- **A recompensa tardia não distorce mais o ranking** (ver §2): o
  ranking oficial não usa o score, paga ou não. É a resposta
  estrutural ao item — não um remendo na ordem de aplicação.
- **Destino do órfão: baixa auditada, não transferência.** Quando o
  claim não pode ser aplicado ao membro (fora da população atual) nem
  ao registro episódico (sem `episode_memory` ou sem linha para o
  episódio), o coordenador o baixa como órfão:
  `CollectiveMemory.resolve_orphaned_reward()` marca o claim como
  aplicado (para de ser pendente) e registra a baixa em
  `orphaned_reward_claims` (record_id, autor, episódio, valor, motivo,
  instante), consultável por `orphaned_rewards()`. O coordenador
  expõe os órfãos da última chamada em `last_orphaned_rewards`.
- **Por que não pagar à linhagem/genoma:** a recompensa pertence ao
  primeiro descobridor (regras do projeto §3); creditar o valor a
  outro indivíduo seria atribuir-lhe um feito alheio — e, com o
  ranking estável, o pagamento não afeta a seleção de qualquer forma.
  O conhecimento validado **permanece** na memória coletiva; só o
  pagamento individual caduca.
- **Quando o registro episódico existe, o claim é aplicado a ele**
  (não é órfão): o registro persiste e a linhagem o conserva — é o
  caminho de experimentos gerenciados (com `EpisodeMemoryRepository`).
  O fluxo de exemplo (`run_a_to_b_population`) já marcava como
  aplicado mesmo sem a vida (log append-only); não foi alterado.

### Testes

Órfão entre gerações (baixa auditada, `pending_rewards()` vazio,
conhecimento continua validado, idempotente); claim creditado ao
registro episódico não é órfão; descoberta compartilhada paga 1× ao
primeiro observador (integração, idempotente).

---

## 5. Arquivos alterados

| Arquivo | Mudança |
|---|---|
| `src/neural_link_game/domain/scoring_table.py` | **Novo:** tabela oficial + `discovery_kind` + `reward_for_discovery` |
| `src/neural_link_game/domain/scoring.py` | `consume` usa a tabela por tipo (fallback legado); `discovery_kind` nos campos de contabilidade; docstring da política |
| `src/neural_link_game/memory/collective_memory.py` | Claims com valor da tabela; sem claim sem valor oficial; backfill v1 em Python; tabela `orphaned_reward_claims` + `resolve_orphaned_reward` + `orphaned_rewards` |
| `src/neural_link_game/memory/learning_memory.py` | Novo `validated_skill_count(individual_id)` |
| `src/neural_link_game/engine/episode.py` | B_FOUND: `_goal_semantic_cells()`, `_report_goal_found()`, flag por vida, detecção no movimento + fallback na vitória; comentário B_ENTERED na `phase-solution` |
| `src/neural_link_game/evolution/evaluation.py` | Chave reavaliável com `mission_milestones` + `validated_skills`; campos em `IndividualEvaluation`; **padrão `ranking_mode="stable"`** |
| `src/neural_link_game/evolution/coordinator.py` | **Padrão `ranking_mode="stable"`**; baixa de órfãos em `apply_pending_discovery_rewards`; `last_orphaned_rewards` |
| `src/neural_link_game/examples/run_a_to_b_population.py` | Comentário: ligação legível era o +100 (era +2) |
| `tests/test_fase_b_pontuacao_selecao.py` | **Novo:** 20 testes |
| `tests/test_musa_pending_rewards.py` | `phase-solution`: +2 → +100 (3 asserções + comentários) |
| `tests/test_collective_discovery_two_source_validation.py` | Tipo sintético `safe-route` → `item-collected` (+2; sem valor oficial não há claim) |
| `tests/test_evaluation_ranking.py` | Modo legado `"score"` passado explicitamente |
| `tests/test_stable_ranking.py` | Teste do formato histórico pede `"score"`; novo teste do padrão `stable` |
| `tests/test_fase_a_fundacao_integridade.py` | `spatial-cell`: +2 → +1 |
| `tests/test_example_run_a_to_b_helpers.py` | Tipo sintético `route-1` → `item-collected` (+2; sem valor oficial não há claim) |
| `tests/test_musa_access_class.py` | `spatial-cell`: +2 → +1; `discovery_kind` (rótulo, não conteúdo) na allowlist de detalhes |
| `tests/test_musa_alternate_spatial_representations.py` | `spatial-cell`: +2 → +1 |
| `tests/test_musa_cross_experiment_memory.py` | Tipo sintético `note-...` → `item-collected` (+2) |
| `tests/test_musa_victory_elimination.py` | `phase-solution`: +2 → +100 (score 42 → 140) |
| `tests/test_integration_consolidation.py` | `spatial-cell`: +2 → +1 |
| `tests/test_progress_feedback.py` | `spatial-cell`: +2 → +1 (teste renomeado) |
| `REGRAS_DO_PROJETO.md` | §3.1 tabela oficial; §3.3 +50/+100 e encontrar ≠ concluir; §4 critério oficial de seleção |
| `docs/F1A1_STABLE_FITNESS.md`, `docs/F1A3_REEVALUABLE_SELECTION.md` | Notas de atualização (Fase B) |
| `docs/forense-12x12/fase-B-pontuacao-selecao.md` | Este relatório |

## 6. Decisões técnicas (resumo)

1. **Padrão `stable` + marcos + competência** (P0-1): combinação
   justificada em §2. O `"score"` sobrevive como legado explícito.
2. **`objective-completion` sem claim**: o feito já é pago pela
   descoberta que o produziu; pagar de novo viola a regra 1.
3. **`door-opened`/`entity-activated` = mecanismo (+2)**, não uso de
   item (+3): descobrir o mecanismo ≠ aprender a utilizá-lo (regra 5);
   o +3 aguarda um produtor distinto de uso de item.
4. **B_FOUND via célula semântica, id `final-point-found`**: sem
   distância até B; sem o token `"goal"` (segredo de missão no bus).
5. **Órfão = baixa auditada, não transferência**: a recompensa
   pertence ao primeiro descobridor.
6. **Competência = contribuidor de habilidade validada** (contrato
   existente, sem novo sistema nem mudança de esquema).
7. **`ScorePolicy.new_discovery` (+2) mantido** como fallback legado
   para eventos sem tipo reconhecível; a tabela é a fonte oficial.

## 7. Testes — resultados reais

- **Focados (Fase B):** `pytest tests/test_fase_b_pontuacao_selecao.py -q` →
  **20 passed** (tabela, B_FOUND/B_ENTERED em episódios reais,
  seleção, competência, órfãos).
- **Arquivos existentes mais afetados** (ranking, claims, scoring,
  memória coletiva, Fase A, coordenador, exemplo run_a_to_b, acesso,
  consolidação): a primeira bateria focada teve 4 falhas e a primeira
  suíte completa teve 19 falhas — todas por valores antigos codificados
  nos testes (`spatial-cell` +2 → +1; `phase-solution` +2 → +100;
  tipos sintéticos sem valor oficial), corrigidas com justificativa
  documentada (§5); nenhuma falha de comportamento. A segunda suíte
  completa passou integralmente (ver abaixo).
- **Verificação do backfill v1** (script descartável `/tmp/dbg_v1_migration.py`,
  banco v1 sintético): claims `spatial-cell` → 1, `phase-solution` →
  100, `objective-completion` → sem claim.
- **Suíte completa:** `PYTHONPATH=src pytest tests -q` → **2.852 passed,
  68 subtests passed, 0 falhas, em 359,39 s** (base após Fase A: 2.831
  passed — exatamente +21: 20 testes novos da Fase B + 1 teste do novo
  padrão `stable`). A primeira execução completa teve 19 falhas, todas
  por valores antigos codificados nos testes (ver §5 e o texto acima);
  após os ajustes documentados, a segunda execução passou integralmente.
- **Ambiente:** `/tmp` (tmpfs 512M) estava 100% cheio no início desta
  fase (restos de outros trabalhos) e foi liberado durante a execução;
  uma tentativa de rodar os testes com `TMPDIR` no disco `/home`
  ficou presa em `wait_log_commit` (fsync patologicamente lento) e foi
  abortada — os números acima são do tmpfs. Não é um problema do
  código; é infraestrutura da VM (ver §8).

## 8. Limitações e riscos

1. **REACH por raio (P2-3) não foi redefinido.** Vencer sem entrar na
   célula de B continua possível (raio 0,95 no experimento; 1,5 na
   fase de referência com raio 1,0). B_FOUND e B_ENTERED são eventos
   separados por desenho, e o vencedor por raio recebe só +100 — é a
   semântica documentada, não um erro; mudar o REACH é decisão de
   desenho pendente.
2. **Competência é por padrão, não por indivíduo isolado** (§3): um
   contribuidor pode ter dado só 1 dos 3 sucessos. Não foi criado
   contador por contribuidor (mudaria o esquema); se a seleção
   precisar dessa granularidade, é trabalho futuro.
3. **Tipos sem produtor** (`enemy-found`, `enemy-defeated`,
   `item-used`): valores oficiais existem, mas nada os emite. Um
   experimento que espere esses pontos hoje recebe 0 — por desenho.
4. **O modo `"score"` legado continua disponível.** Qualquer fluxo
   que o peça explicitamente herda o viés forense (elite de novidade
   não-estacionária). O padrão está corrigido; o legado é uma escolha
   explícita, não um acidente.
5. **A decisão de órfãos assume que o registro episódico, quando
   existe, é o lugar certo do crédito.** Se um experimento futuro
   quiser creditar a linhagem viva, precisará de genealogia
   membro→descendente — fora desta fase.
6. **O furo da inatividade, o re-relato espacial e o custo do SQLite
   (P3-1) continuam** — são de outras fases.
7. **Infraestrutura de testes:** o disco `/home` apresentou fsync
   extremamente lento (`wait_log_commit`) durante esta fase; a suíte
   completa deve rodar com `TMPDIR` no tmpfs enquanto isso persistir.

## 9. Pendências (fora da Fase B)

- Produtores de `enemy-found` (+2), `enemy-defeated` (+10) e
  `item-used` (+3) — a tabela está pronta; falta o evento que os
  produz (Fase E ou futura; inimigos/derrota são tema da Fase E e de
  mecânicas de combate).
- Compartilhamento global de B e semântica chave/porta/teleporte
  (Fase E) — incluindo a visibilidade dos registros B_FOUND.
- Decisão de desenho P2-3 (REACH por célula ou documentar o raio).
- Aprendizagem durante a vida (Fase C), herança (Fase D),
  persistência/desempenho (Fase F).
- Atualizar `test_key_collection_cardinal_approach_is_blocked_at_the_touch_boundary`
  na branch do experimento (pendência da Fase A, inalterada).
- Re-rodar o experimento 12×12 contra o motor corrigido (não é
  objetivo desta fase).
