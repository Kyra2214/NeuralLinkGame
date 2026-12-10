# Fase D — Memória Coletiva e Herança (missão pós-forense 12×12)

**Data:** 2026-12-09 · **Repositório:** Kyra2214/NeuralLinkGame
**Branch:** `fix/forense-12x12-implementacao-2026-12-09` (base: Fase C `b1b0109e`)
**Base de evidência:** `~/workspace/investigacao-forense-12x12/` (relatório
consolidado e módulo 02), `docs/forense-12x12/fase-A-fundacao-
integridade.md`, `fase-B-pontuacao-selecao.md`, `fase-C-aprendizagem-
individual.md`, `REGRAS_DO_PROJETO.md`.
**Natureza:** implementação dos itens P1-1 (canal de transmissão, parte
herança) e P1-4 (linhagem) da lista priorizada do relatório consolidado
(§3), restrita à herança de linhagem. Nada fora do escopo da Fase D foi
alterado: sem compartilhamento global de B nem semântica de
chave/porta/teleporte (Fase E), sem persistência/desempenho (Fase F).

## Estado das entregas

| Item | Entrega | Estado |
|---|---|---|
| 1. Herança de conhecimento validado | Mapa + habilidades validadas/refutadas do pai ao filho, no `breed` | **Implementado · Testado · Validado em integração** |
| 2. Não transmitir resultados | Placar, rota, trajetória e recompensas ficam com o pai (testado) | **Implementado · Testado · Validado em integração** |
| 3. Memória coletiva por experimento | Isolamento verificado + recuperação pelo descendente | **Implementado · Testado · Validado em integração** |
| 4. Arquitetura 2+X | Nenhum banco novo; herança nos artefatos da vida, no reprodutor | **Implementado · Testado** |
| 5. Demonstração comportamental | Filho com herança decide diferente do controle sem herança, sem rota pronta; estratégia refutada custa mais para validar | **Implementado · Testado · Validado em integração** |
| 6. Segredo de B na herança | Célula de B (e de qualquer alvo) fora do mapa herdado, em 3 camadas | **Implementado · Testado · Validado em integração** |

"Validado em integração" aqui significa: testes focados + suíte completa na
branch (ver §8). O experimento 12×12 NÃO foi re-rodado nesta fase.

---

## 1. Herança de conhecimento — CAUSA RAIZ

O módulo 02 da forense classificou a cadeia experiência → registro →
consolidação → **herança → recuperação → decisão → comportamento** assim:
os três primeiros elos funcionavam (1.071 descobertas validadas, 127/144
células de cobertura); a herança era **parcial — só pesos do cérebro**;
a recuperação e a decisão **quebravam** (`memory_decision_policy = None`,
`inherited_knowledge = ()`, mapa sensor desligado). O filho nascia com só
os pesos do pai: o clone exato da elite reproduzia o comportamento do pai
e perdia a recompensa (142 → −50), porque a recompensa era novidade global
já consumida — e nada do que o pai *sabia* atravessava o nascimento.

A Fase C ligou o canal conhecimento→decisão **dentro** da vida (sensor de
mapa individual + `LearnedSkillSensor` + estagnação, com o cérebro a
decidir por contexto, nunca por replay). Faltava a cadeia **entre** vidas.
A Fase D liga-a no único lugar onde ela pode viver sem um sistema
concorrente: o reprodutor (`breed` / `breed_replacement`), o mesmo lugar
onde os pesos já viajavam.

### O que já existia e foi reutilizado (nada duplicado)

- `episode.inherited_knowledge` + `spatial_map_knowledge` + semeadura
  preguiçosa do `IndividualSpatialMap` (origem `"memory"` vs `"own"`) —
  o mecanismo de herança de registros espaciais, até aqui só usado pelo
  exemplo `run_a_to_b_population.py` via `load_inheritance()`.
- `LearningMemoryRepository(database_path, inherited_records=())` — o
  construtor já aceitava habilidades herdadas (kind `"learned-skill"`)
  e `query()` já as devolvia como contexto; a Fase D acrescenta a
  entrada pós-construção (o repositório do filho nasce na fábrica antes
  de o reprodutor conhecer o pai) e a exportação.
- `PopulationMemoryManager.load_inheritance()` — **não** foi ligado ao
  fluxo evolutivo. Decisão documentada: ele é um sistema de slots +
  consolidação + herança canónica desenhado para o ciclo de vida do
  exemplo (com persistência própria); ligá-lo ao coordenador seria uma
  mudança de arquitetura de persistência — tema da Fase F — e não é
  preciso para a herança de linhagem, que viaja nos artefactos da
  própria vida do pai. A Fase D usa o caminho leve (artefactos do pai →
  artefactos do filho, no `breed`) e regista a consolidação canónica
  como pendência (§7).
- `CollectiveMemory` com `experiment_id` obrigatório e recusa de
  reabertura com outro experimento (módulo 36) — verificado, não alterado.

### Implementação

**Novo `evolution/inheritance.py`** — `transfer_inheritance(pai, filho)`
+ `build_inherited_map_records(pai)`:

- **Mapa:** células visitadas pelo pai nesta vida + registos
  `spatial-cell` que o próprio pai herdou (a cadeia **acumula**: o neto
  recebe o que o avô sabia, com o `original_source_id` de quem primeiro
  conheceu a célula — a primeira fonte vence por chave, como
  `IndividualSpatialMap.origin`). O filho recebe os registos em
  `episode.inherited_knowledge`; a semeadura preguiçosa põe-nas no mapa
  com origem `"memory"` na primeira observação. Se o mapa já estiver
  semeado quando a transferência acontece, as células entram diretamente
  (`add_known`) — a semeadura é one-shot.
- **Habilidades validadas:** `LearningMemoryRepository.validated_skills()`
  exporta as linhas `validated` do banco do pai agregadas com as que ele
  próprio herdou (soma de evidências, união de contribuidores, por
  (contexto, ação)); o filho recebe-as via `inherit_validated_skills()`
  para `_inherited_skills` — **só memória, fora do banco**. O sensor
  passa a sugeri-las; o filho não as conta como competência própria
  (`validated_skill_count` continua a ler só o banco — regra da Fase B
  preservada) nem as regista como experiência pessoal.
- **Habilidades refutadas:** `refuted_skills()` exporta as linhas
  `refuted` do banco do pai (que já incluem as refutadas que ele herdou
  — a linhagem negativa acumula sem fonte extra); o filho semeia-as via
  `inherit_refuted_skills()` como linhas `refuted` no seu banco, com os
  contribuidores do pai. O sensor nunca as sugere; o filho precisa
  superar o saldo herdado (sucessos > falhas) para validar a mesma
  (contexto, ação); uma falha isolada do filho acumula sobre a linha
  herdada (ela já existe — sem a semente, a falha isolada não criaria
  memória, por contrato).
- **Resumo de proveniência:** cada transferência devolve um dicionário
  (`parent_id`, `map_cells`, `map_cells_carried_forward`,
  `map_cells_from_parent_visits`, `secret_cells_excluded`,
  `validated_skills`, `refuted_skills`, `skills_skipped`) e fica
  guardado no evento `"born"` do filho (`history`) — a linhagem é
  auditável depois, sem persistência nova.

**Fiação no reprodutor (`evolution/breeding.py`):** `breed()` transfere
para cada filho depois de anexar o cérebro (o resumo vai para o evento
de nascimento); `breed_replacement()` faz o mesmo no ciclo temporal.
Sem repositório de aprendizagem no filho (aprendizagem individual
desligada), as habilidades são ignoradas — não há canal até à decisão —
e o resumo regista `skills_skipped`; o mapa viaja mesmo assim (é semeado
sob demanda se o sensor for ligado depois).

### O que é transmitido e o que não é

| Transmitido (conhecimento validado, com proveniência) | Não transmitido (resultados) |
|---|---|
| Mapa espacial conhecido (visitas do pai + herdado por ele) | Pontuação acumulada (`ScoreTracker` do filho nasce zerado) |
| Áreas descobertas (células semânticas visitadas, sem alvo) | Rota pronta até B / sequência fixa de movimentos |
| Habilidades validadas (contexto → ação, 3+ sucessos) | Solução automática para o mundo |
| Estratégias que falharam (refutadas, como evidência negativa) | Recompensas já recebidas pelo ancestral (claims caducam com ele — Fase B) |
| Consequências observadas (sucessos/falhas/recompensa agregados) | Trajetória e histórico bruto (só o `"born"` + resumo) |
| Competências comprovadas (só via validadas — o contador mede o próprio) | Decisão substituída (o cérebro decide; `last_memory_decision` é `None`) |
| Contexto para interpretar experiências (`context_hash` opaco + ação) | Célula de B e de qualquer alvo de objetivo (ver §2) |

---

## 2. Revisão de segredo de B (antes de transmitir qualquer mapa)

Três camadas independentes, verificadas em teste com o pai a entrar
mesmo na célula de B:

1. **O mapa do pai nunca contém células secretas** — `_record_spatial_
   visit` não as regista (módulo 04). Testado: o pai entra na célula de
   B e `visited_cell_set()` não a contém.
2. **A herança filtra de novo** — `build_inherited_map_records` exclui
   qualquer célula em `_secret_cells()` do pai (B, chave e porta — todas
   as células de alvo de objetivo, não só B) e qualquer registo herdado
   que a traga; o contador `secret_cells_excluded` vai para o resumo.
   Testado: um registo antigo/importado com a célula de B é excluído
   (`secret_cells_excluded == 1`).
3. **A visão espacial filtra na leitura** — `spatial_map_knowledge`
   exclui células secretas (módulos 04/11), por isso nem um registo que
   chegasse semearia o mapa do filho. Testado: com só o registo secreto,
   `spatial_map_knowledge == ()`.

Habilidades validadas: só `context_hash` (sha256 de sensores em [-1, 1])
+ ação em [-1, 1] — nenhuma coordenada de mundo viaja na herança, e uma
habilidade é um mapeamento local (contexto → ação), não uma rota: o filho
pode ignorá-la (são 3 entradas entre 50). Os registos `final-point-found`
(B_FOUND, Fase B) **não** viajam na herança — a política de visibilidade
desses registos é decisão da Fase E, e aqui só se transmite mapa e
habilidades, nunca o facto de B ter sido encontrado. A semântica de
chave/porta/teleporte também fica fora: as células da chave e da porta
são secretas pelo mesmo portão (`_secret_cells()`), por isso o mapa
herdado é "território explorado", não "onde estão os objetos da missão".

---

## 3. Memória coletiva — CAUSA RAIZ E VERIFICAÇÃO

A forense (§4.8, §10.9) deixou o isolamento por `experiment_id` como
**não verificável no artefacto** (o SQLite do experimento perdeu-se) e
frágil por desenho (ficheiro separado + carimbo, sem filtro nas
consultas). O módulo 36 já tinha endurecido a abertura (o construtor
exige `experiment_id` ou `allow_unscoped=True` explícito; reabrir um
ficheiro com outro experimento levanta `ValueError`). A Fase D verifica
o comportamento, não o redesenha:

- **Isolamento testado:** a mesma descoberta espacial, validada por duas
  fontes no experimento A, é recuperável via `query_for_agent` na memória
  de A e **invisível** na memória de B (`query_for_agent == ()`,
  `is_validated is False`, `pending_rewards() == ()`); reabrir o ficheiro
  de A com o experimento B é recusado; reabrir com A continua a ver o
  facto (durável).
- **Recuperação pelo descendente:** o descendente ligado à memória do
  seu experimento recupera o facto validado (`query_for_agent` devolve o
  registo `validated`); ligado à memória de outro experimento, nada.
- **Arquitetura:** a memória coletiva continua a ser o acervo durável por
  experimento (um ficheiro por experimento + carimbo de namespace). A
  herança de linhagem é o canal que traz o conhecimento validado para a
  decisão — **não** um compartilhamento global: `memory_decision_policy`
  continua desligado por desenho (Fase C), e nenhum `query_for_agent`
  alimenta o cérebro. O compartilhamento global é Fase E.

**Proveniência (origem distinguida em todos os registos):**

- mapa: origem `"memory"` (herdado) vs `"own"` (visitado nesta vida) vs
  `"chat"` — `origin_counts()` distingue; `spatial_map_knowledge` marca
  `"source": "ancestral"` + `original_source_id`;
- habilidades: `contributors_json` preserva os ancestrais; o filho só
  entra nos contribuidores quando ele próprio contribui;
- memória coletiva: `discovery_evidence` guarda `individual_id` /
  `generation` / `episode_id` / `tick` por evidência;
- linhagem: o evento `"born"` guarda `parent_ids` + o resumo da herança.

**Informação recebida NÃO vira experiência pessoal:** entrar numa célula
herdada não cria consequência `cell.new_for_individual` nem linha no
repositório do filho (testado: stats inalterados ao entrar na célula
herdada; linhas novas só ao entrar em célula realmente nova). Habilidades
herdadas não entram em `stats()` nem em `validated_skill_count` do filho.

---

## 4. Evidência comportamental (não só armazenamento)

Medida em teste, não declarada por rótulo:

- **Cérebro fixo decide diferente com herança (peça central):** o filho
  é o clone elite do pai (0 mutações, pesos idênticos) e, no mesmo
  nascimento, decide para a direção da habilidade herdada — enquanto o
  controlo com o mesmo cérebro e sem herança decide (0, 0). A decisão do
  filho é **idêntica** à de um gémeo com o mesmo cérebro e a mesma herança
  semeada à mão (equivalência exata), e `last_memory_decision is None`
  (contexto, nunca replay nem rota).
- **Percepção herdada:** no nascimento, a fração conhecido/total do mapa
  do filho é > 0 e o mapa conhece as células do pai (origem `"memory"`),
  contra 0 no controlo de mapa vazio — o território herdado chega aos 20
  sensores do mapa.
- **Estratégia refutada herdada como evidência negativa:** o sensor nunca
  sugere a habilidade refutada pelo pai, e o filho precisa de **6
  sucessos** para validá-la contra **3** do controlo sem herança (saldo
  herdado 1 sucesso / 5 falhas + 1 falha isolada do filho); uma falha
  isolada do filho acumula sobre a linha herdada.
- **Acumulação entre gerações (integração, vidas reais):** filhos nascem
  com o mapa e as habilidades dos pais; netos recebem células que os avós
  conheceram (`map_cells_carried_forward >= 1`) — a cadeia acumula, não
  recomeça cega. Em nenhuma geração o herdado conta como competência
  própria nem o placar viaja (sempre 0 no nascimento).

Achado durante a fase (não previsto no desenho inicial): o trajeto reto
valida habilidades depressa — o contexto sensorial repete-se o suficiente
para 3 sucessos no mesmo (contexto, ação) — o que explica que o pai
valide 2 habilidades numa vida curta de deslize, e que o filho valide a
sua própria habilidade em 3 passos ao andar em linha reta. É o mesmo
mecanismo da Fase C (deslize na parede), não um defeito novo; os testes
afirmam a equivalência em vez do valor exato da habilidade mais forte.

---

## 5. Decisões técnicas (resumo)

1. **Herança no reprodutor, não no coordenador:** o `breed` já era o
   lugar onde os pesos viajavam; a herança de conteúdo entra ali, sem
   mudar a assinatura do `breed` nem o coordenador. A fábrica continua a
   criar filhos com repositórios próprios (a capacidade, Fase C); o
   conteúdo chega depois, por filho, com o pai conhecido.
2. **Caminho leve, sem `PopulationMemoryManager`:** ver §1 — a
   consolidação canónica fica como pendência para a Fase F; duplicar o
   sistema de slots/consolidação para a herança de linhagem seria um
   sistema concorrente.
3. **Validada em memória, refutada no banco:** a assimetria é deliberada
   — a validada é contexto consultável sem virar experiência pessoal; a
   refutada precisa de persistir como ponto de partida do saldo de
   evidência (senão a falha isolada do filho não acumularia e a refutação
   seria esquecida). Ambas preservam os contribuidores ancestrais.
4. **Primeira fonte vence:** uma célula herdada e depois visitada pelo
   pai mantém o `original_source_id` original — a origem é a da primeira
   vez que a célula passou a ser conhecida, como no mapa individual.
5. **Sem filtro novo por `experiment_id` nas consultas coletivas:** o
   isolamento verificado é o existente (ficheiro + carimbo + construtor
   obrigatório, módulo 36); um filtro por coluna exigiria migração de
   esquema e é trabalho da Fase F, não desta fase.
6. **O `memory_decision_policy` continua desligado:** a recuperação
   coletiva alimenta a decisão só via herança de linhagem (sensor), nunca
   por substituição de ação nem por leitura direta de `discovery_id`
   (que carrega coordenadas) pelo cérebro.

---

## 6. Arquivos alterados

- `src/neural_link_game/evolution/inheritance.py` — **novo:**
  `transfer_inheritance`, `build_inherited_map_records`, revisão de
  segredo e resumo de proveniência.
- `src/neural_link_game/memory/learning_memory.py` —
  `validated_skills()`, `refuted_skills()`, `inherited_skills()`,
  `inherit_validated_skills()`, `inherit_refuted_skills()`,
  `_validate_inherited_payload()` (falha alto em carga inválida).
- `src/neural_link_game/evolution/breeding.py` — transferência em
  `breed()` e `breed_replacement()` + resumo no evento `"born"`;
  comentários da Fase C atualizados.
- `src/neural_link_game/evolution/population.py` — docstring de
  `_wire_individual_learning` atualizada (o repositório por vida agora
  recebe herança como contexto, não como experiência).
- `tests/test_fase_d_memoria_coletiva_heranca.py` — **novo:** 11 testes.
- `tests/test_fase_c_aprendizagem_individual.py` — 1 teste atualizado
  (o filho já não nasce com o repositório vazio: a asserção passa a ser
  de proveniência — nenhuma linha o lista como contribuidor).
- `REGRAS_DO_PROJETO.md` — §4: nota de herança (conhecimento validado
  com proveniência; placar/rota/recompensas não viajam; B fora).
- `docs/forense-12x12/fase-D-memoria-coletiva-heranca.md` — este relatório.

---

## 7. Limitações, riscos e pendências

- **Casamento exato de contexto (herdado da Fase C):** a habilidade
  herdada só é sugerida quando o contexto sensorial do filho casa
  exatamente (0,1) com o do pai. Em mapas pequenos o contexto muda a
  cada tick e a validação/herança é rara; generalização por similaridade
  continua a ser trabalho futuro.
- **Consolidação canónica por ligar:** `PopulationMemoryManager` /
  `IndividualMemory` continuam só no exemplo. Sem consolidação, a herança
  vive só enquanto o processo e os repositórios por vida vivem — a
  durabilidade inter-gerações fora do processo é tema da Fase F.
- **Sem memória de "evitar" só por falhas:** por contrato (Fase C) — a
  experiência negativa só corrige hipóteses existentes. A herança de
  refutadas atenua isto para estratégias que o pai já tentou, mas uma
  estratégia que o pai nunca tentou com sucesso continua sem registo.
- **Filtro de isolamento por coluna:** ver decisão 5 em §5 — o isolamento
  depende de ficheiro por experimento + carimbo; um ficheiro partilhado
  por dois experimentos continua a ser recusado na abertura, mas as
  consultas não filtram por `experiment_id`.
- **A célula da chave empurra o agente na física** ao entrar (observado
  ao sondar o teste de segredo) — fora do escopo; o teste ao vivo mira B.
- **Regressão F3.17** continua aberta (fora do escopo desta fase).
- **O experimento 12×12 NÃO foi re-rodado** — a validação é por testes
  focados + suíte completa, não por nova evolução.
- **Sem prova de segredo total contra codificador adaptativo** (módulo
  12): o canal é contextual e os valores vivem em [-1, 1], mas a
  limitação continua a valer para qualquer canal de memória.

## 8. Testes

**Arquivo novo:** `tests/test_fase_d_memoria_coletiva_heranca.py` — 11
testes, **11 passed** (focados, ~18 s):

- Repositório (exportar/agregar validadas, herdar como contexto sem virar
  experiência, rejeitar carga inválida, refutada nunca sugerida e a
  custar 6 sucessos vs 3 do controlo, falha isolada a acumular sobre a
  linha herdada).
- Mapa e segredo (pai entra em B sem a registar; registo antigo com B
  excluído na herança e filtrado na leitura).
- Transferência (proveniência, origem `"memory"`, sem placar/rota/
  trajetória; célula herdada não é experiência pessoal; sem repositório
  de aprendizagem as habilidades são ignoradas mas o mapa viaja).
- Decisão do descendente (clone elite decide com a herança, controlo
  decide (0,0), equivalência exata com o gémeo, perceção herdada no mapa).
- Memória coletiva (isolamento por experimento + recuperação pelo
  descendente + recusa de reabertura com outro experimento).
- Integração (duas gerações reais: filhos com mapa/habilidades herdadas;
  netos com células dos avós; nada conta como competência própria).

**Teste existente atualizado:** `tests/test_fase_c_aprendizagem_
individual.py::test_learning_population_runs_two_generations` — o filho
já não nasce com o repositório vazio; a asserção é agora de proveniência
(`validated_skill_count == 0`, `stats()["validated"] == 0`, nenhuma linha
o lista como contribuidor), com nota de Fase D.

**Suíte completa:** `PYTHONPATH=src ~/workspace/nlg-musa-venv/bin/pytest tests -q`
— **2.889 passed, 68 subtests passed, 0 falhas, em 677,74 s**. Base após
Fase C: 2.878 passed → +11 testes novos da Fase D, exatamente. A primeira
rodada focada teve 5 falhas, todas de asserção nos testes novos (ver §4):
corrigidas com justificativa documentada; nenhuma falha de comportamento
nem de testes existentes. O teste da Fase C atualizado passou sem mais
alterações.
