# Módulo 05 — Teleporte

**Frente 5 da investigação forense do experimento 12×12 (chave, porta e teleporte)**
Experimento: `key-door-teleport-12x12-2026-12-09` · 21 de 35 gerações · 630 indivíduos · mapa 12×12 (144 células) · seed 7 · vida 550 ticks · piso de score −30.
Par de teleporte `tp-1`: pad A (9,4) ↔ pad B (3,8). Ambos `dangerous: False`, `cooldown_steps: 1`.
Data da investigação: 2026-12-09. Somente leitura: nenhum código foi alterado, nenhum experimento foi re-executado, nenhuma memória foi modificada.

> **Nota de escopo / divergência de HEAD.** A tarefa indicava o HEAD `e9843de9` no branch `experiment/key-door-teleport-12x12-2026-12-09`. O worktree local `~/workspace/nlg-experimento-12x12` estava com HEAD `04fd932d` (merge da main). Verifiquei por `git diff e9843de9 HEAD -- src/`: o código de `src/` é **idêntico** entre os dois commits, exceto pela ausência em `04fd932d` do arquivo `src/neural_link_game/examples/key_door_teleport_12x12.py` (cenário do experimento, presente só em `e9843de9`). O script do runner e o cenário foram lidos via `git show e9843de9:...` para `/tmp`, sem checkout e sem modificação. A memória coletiva SQLite do experimento (`/tmp/nlg-12x12-memory`) **não existe mais** (tmpfs limpo). Os usos de teleporte nos JSONs são **inferidos da trajetória** (salto ≥ 2 células 12×12 entre ticks consecutivos), não lidos do evento `entity.teleported` — ver §3.1.

## Classificação usada

Cada conclusão traz um rótulo: **CONFIRMADO** (código + dados concordam), **PROVÁVEL** (evidência forte, mas com uma inferência), **NÃO CONFIRMADO** (hipótese sem prova), **REFUTADO** (evidência contrária), **NÃO VERIFICÁVEL COM OS DADOS DISPONÍVEIS** (faltam dados e não há como obtê-los sem novo experimento).

---

## 1. Objetivo

Explicar os 166 usos de teleporte por 140 indivíduos (22%): o agente consegue identificar os teletransportadores? Percebe seus destinos? Aprende a relação entre os dois pontos? Usa de forma vantajosa? Causa aprisionamento? Cooldown e rearme funcionam corretamente? Ficar sobre o pad impede o rearme? O conhecimento sobre teleporte é herdado? O uso aumenta a exploração ou apenas desloca aleatoriamente? Confrontar: 166 usos vs 1 vitória sem teleporte; destino (9,4) com 122 usos vs (3,8) com 44.

**Quantidade de ativações não é prova de uso inteligente** — por isso este módulo procura, nos dados, evidências de decisões que melhoram o comportamento.

## 2. Arquivos examinados

| Arquivo | Papel |
|---|---|
| `src/neural_link_game/engine/scenario.py` | `ScenarioSystem._process_teleporters` (linhas 522–612), ordem de processamento (`update`) |
| `src/neural_link_game/domain/interactions.py` | `TeleporterLink` (37–60), `TrapState` (87–109), `Health` (118–138) |
| `src/neural_link_game/domain/elements.py` | `ElementDefinition("teleporter", ...)` (142) |
| `src/neural_link_game/engine/phase_loader.py` | Construção do teleporte: zona circular raio 0,4 + `TeleporterLink` (303–311); armadilha (raio 0,5) |
| `src/neural_link_game/domain/sensors.py` | `RaySensor`, `ProximitySensor`, `ContactSensor`, `_entity_category_code` (733–746) |
| `src/neural_link_game/engine/episode.py` | `step` (894), `decide` (1488), `_record_spatial_visit` (1817), `report_discovery` (2565), flags desligadas (505, 534, 536, 552) |
| `src/neural_link_game/engine/individual_map.py` | Mapa individual (só células; sem registro de ligação entre pads) |
| `src/neural_link_game/memory/collective_memory.py` | Classificação de descobertas (nenhum tipo de descoberta para teleporte) |
| `src/neural_link_game/domain/movement.py`, `domain/individual.py` | Velocidade 0,1 unidade/tick; raio do agente 0,5 |
| `scripts/run_key_door_teleport_12x12.py` (em `e9843de9`, via `git show`) | Detecção de teleporte por salto na trajetória; `visited_cells_list` ordenada |
| `src/neural_link_game/examples/key_door_teleport_12x12.py` (em `e9843de9`) | Pads (9,4)/(3,8); armadilhas adjacentes (8,4) e (4,8) |
| `~/workspace/experimento-chave-teleporte-12x12/results.json`, `results-individuals.jsonl`, `map.json` | Dados do experimento |

## 3. Fluxo real encontrado

### 3.1 Como um "uso de teleporte" é medido (e o que isso implica)

Os JSONs **não** registram o evento `entity.teleported`. O runner infere o teleporte da trajetória: salto de **≥ 2 células 12×12 entre dois ticks consecutivos** (o agente anda no máximo ~1 célula por tick). Cada uso registra `{tick, from, to}` com as células 12×12 antes/depois do salto. Consequências para a leitura dos dados:

- `from` **não** é a célula do pad: é a célula onde estava o centro do agente no tick anterior ao salto. Como o pad tem zona de raio 0,4 e o agente tem raio 0,5, a sobreposição (distância centro a centro ≤ 0,9) acontece com o centro do agente ainda na célula vizinha — por isso os `from` mais comuns são (2,7), (3,7) e (2,8), vizinhos do pad (3,8), e (10,4), (9,5), (8,4), vizinhos do pad (9,4).
- `visited_cells_list` é **ordenada alfabeticamente** (`sorted(...)` no runner) — não há ordem temporal de visita nos JSONs. Não é possível dizer, só com os JSONs, quais células foram visitadas antes ou depois de um teleporte específico, nem reconstruir a trajetória. Toda análise "antes/depois" neste módulo é feita por **conjuntos de células visitadas** (o indivíduo visitou ou não a região), nunca por ordem. **CONFIRMADO** (código do runner).
- Um salto ≥ 2 células só pode ser teleporte neste mapa (não há outro deslocamento descontínuo). Falso positivo é improvável; falso negativo é possível se o agente teleportar e o salto medido em células 12×12 for < 2 (impossível aqui: os pads distam 6 colunas e 4 linhas). **PROVÁVEL** que a contagem de 166 seja exata.

### 3.2 Mecânica do teleporte (código)

`ScenarioSystem._process_teleporters` (`engine/scenario.py:522-612`), executado a cada tick em `ScenarioSystem.update`, **depois** de `_process_traps`:

1. Para cada agente, calcula os teleportes cuja zona circular ele sobrepõe (distância centro a centro ≤ raio da zona + raio do agente = 0,4 + 0,5 = **0,9**).
2. Se não sobrepõe nenhum: **rearma** todo teleporte cujo `tick - last_trigger_tick > cooldown_steps` (cooldown = 1).
3. Se sobrepõe algum: só dispara se `link.armed` **e** `tick - last_trigger_tick > cooldown_steps`. Ao disparar: desarma **origem e destino** (`armed = False`, `last_trigger_tick = tick` nos dois), move o agente para a posição do destino, zera velocidade e aceleração, emite `entity.teleported` (classe `RESTRICTED`). Se o destino fosse `dangerous`, emitiria `entity.died` — **neste mapa `dangerous: False` nos dois pads**.
4. `TeleporterLink` (`domain/interactions.py:37-60`): `target_entity_id` (o outro pad), `dangerous = False`, `cooldown_steps = 1`, `last_trigger_tick = -2`, `armed = True` (iniciais).

**Ficar sobre o pad impede o rearme? Sim — por desenho, e é o comportamento correto.** Enquanto o agente sobrepõe um pad desarmado, o ramo de rearme (passo 2) nem é executado; o pad só rearma depois que o agente sai da sobreposição **e** o cooldown passou. Isso impede o loop infinito de teleporte no mesmo tick e o "pingue-pongue" imediato (o destino também é desarmado no disparo). **CONFIRMADO.** Detalhe menor: enquanto o agente sobrepõe **qualquer** pad, o rearme de **todos** os pads é adiado naquele tick (o `continue` do ramo de sobreposição pula o laço de rearme) — com um só agente, o efeito é só um atraso de rearme igual ao tempo parado sobre o pad; irrelevante com cooldown 1.

**Cooldown e rearme funcionam corretamente. CONFIRMADO** (leitura do código; não há contador de rearmes nos JSONs para confirmação empírica independente, mas o comportamento observado é compatível: 3 indivíduos usaram o teleporte 3 vezes, 20 usaram 2 vezes — reuso existe, logo o rearme acontece; e nenhum indivíduo teleportou duas vezes no mesmo tick ou em ticks consecutivos — não há pares de usos com `tick` igual ou adjacente que indicariam falha de rearme; o menor intervalo observado entre dois usos do mesmo indivíduo é de 17 ticks).

### 3.3 O que o cérebro percebe do teleporte: praticamente nada

- **Raios:** o teleporte é um alvo circular (`CircularZone`) e aparece nos raios como **categoria 6** — o código default de `_entity_category_code` (`domain/sensors.py:733-746`) para qualquer tipo sem categoria própria. Categoria 6 não significa "teleporte": significa "outra coisa". O cérebro vê "há algo desconhecido a ≤ 6 unidades na direção do raio k", sem identidade, sem saber que é um pad, sem saber para onde leva.
- **Proximidade:** o `ProximitySensor` deste experimento só monitora `("enemy", "key", "door", "trap")` (`domain/sensors.py`, `default_agent_sensors`). **Teleporte não está na lista** — não há sinal de distância ao pad mais próximo.
- **Contato/eventos:** o `ContactSensor` só lê `entity.died` e `collision.resolved` (`domain/sensors.py:228`). O evento `entity.teleported` (classe `RESTRICTED`) **não é lido por nenhum sensor**. O cérebro não recebe nenhum sinal de "acabei de teleportar" — percebe apenas, no tick seguinte, que os raios e a velocidade mudaram abruptamente.
- **Mapa individual e memória:** `_record_spatial_visit` (`engine/episode.py:1817`) registra **células** visitadas — a célula de destino entra no mapa como qualquer outra. **Não existe registro da ligação entre os pads** em lugar nenhum: nenhum tipo de descoberta para teleporte (`report_discovery` só cobre `spatial-cell`, `item-collected`, `door-opened`, `entity-activated`, `objective-completion`, `phase-solution`), nenhuma entrada no mapa individual, nenhuma mensagem coletiva. E, neste experimento, o sensor de mapa individual estava **desligado** (`engine/episode.py:536`), o chat estava desligado e a memória não alimenta a decisão — de modo que mesmo o conhecimento de células (incluindo as dos pads) nunca chegaria ao cérebro. **CONFIRMADO: o conhecimento sobre teleporte não é herdado de forma utilizável** — não há o que herdar (não há representação da ligação) e não há canal para herdar (sensor de mapa desligado).

**Em resumo: o agente não consegue identificar os teletransportadores, não percebe seus destinos e não pode aprender a relação entre os dois pontos — porque o sistema não lhe dá nenhuma representação disso.** O que ele pode aprender, no máximo, é uma associação estatística fraca ("quando os raios mostram categoria 6 nesta direção e eu ando para lá, minha posição muda muito") — sem identidade, sem destino e sem memória entre ticks (rede feedforward). **CONFIRMADO** (código); o comportamento nos dados (§5) é compatível com uso acidental, não deliberado.

### 3.4 Geometria que importa: cada pad está grudado numa armadilha

- Pad (9,4), centro (9,5; 4,5). Armadilha (8,4), centro (8,5; 4,5). Distância entre centros: **1,0**.
- Pad (3,8), centro (3,5; 8,5). Armadilha (4,8), centro (4,5; 8,5). Distância entre centros: **1,0**.
- Raio da zona da armadilha: 0,5 (`engine/phase_loader.py`, default para `trap`); raio do agente: 0,5. Contato = distância ≤ 0,5 + 0,5 = **1,0**.
- **Aterrissar em qualquer um dos pads é aterrissar exatamente na fronteira de contato da armadilha vizinha.** No tick seguinte (armadilhas são processadas antes dos teleportes, e o agente age antes do cenário), se o agente não se afastar o suficiente, a armadilha dispara: dano 1,0, `Health` máximo 3,0 (`domain/interactions.py:118-138`) — **3 acionamentos matam**. A armadilha só rearma quando o agente sai da área (distância > `max(0,5; trigger_range 1,0) + 0,5 = 1,5`, `engine/scenario.py`, `_process_traps`). **CONFIRMADO** (geometria + código).

## 4. Evidências no código (arquivo:linha)

- Disparo, desarme de origem+destino, cooldown, evento: `engine/scenario.py:522-612`.
- Rearme só fora da sobreposição e após cooldown: `engine/scenario.py:549-558` (ramo `if not overlapping`).
- `TeleporterLink`: `domain/interactions.py:37-60` (`cooldown_steps = 1`, `armed = True`, `last_trigger_tick = -2`).
- Construção (zona raio 0,4; `dangerous` do mapa): `engine/phase_loader.py:303-311`; definição do elemento: `domain/elements.py:142`.
- Raios veem teleporte como categoria 6: `domain/sensors.py:346` (`RaySensor`, ignora só `"goal"`), `domain/sensors.py:733-746` (`_entity_category_code`, sem entrada `teleporter`).
- Proximidade sem teleporte: `domain/sensors.py:272` (`ProximitySensor`), lista em `default_agent_sensors`.
- Nenhum sensor lê `entity.teleported`: `domain/sensors.py:228` (`ContactSensor` só lê `entity.died`/`collision.resolved`); o evento é emitido em `engine/scenario.py:583-592` com `AccessClass.RESTRICTED`.
- Nenhuma descoberta/memória de teleporte: `engine/episode.py:948-980` e `1010-1073` (tipos de `report_discovery`); `engine/individual_map.py` (só células).
- Velocidade 0,1/tick, raio 0,5: `engine/episode.py:617-630`, `domain/individual.py:36-56`.
- Armadilha: dano 1,0, rearma só com saída da área: `engine/scenario.py:439-520` (`_process_traps`); `Health` 3,0: `domain/interactions.py:118-138`.
- Detecção de teleporte nos resultados: runner, `_extract_individual` (salto ≥ 2 células entre ticks consecutivos); `visited_cells_list` ordenada (`sorted(...)`).

## 5. Evidências nos resultados (números reais dos JSONs)

### 5.1 Volume e assimetria: 166 usos, mas concentrados no tempo e no sentido

| Métrica | Valor |
|---|---|
| Indivíduos com ≥ 1 teleporte | **140/630 (22,2%)** |
| Usos totais | **166** (117 inds × 1; 20 × 2; 3 × 3) |
| Destino (9,4) | **122 (73,5%)** |
| Destino (3,8) | **44 (26,5%)** |
| Tick do primeiro teleporte: mediana | **89**; 105/140 primeiros teleportes entre os ticks 80–100 |
| Usos com tick < 100 | 103/166 (62%) |
| Usos por geração | g0–g5: 4, 3, 5, 1, 0, 2; g6–g20: 17, 9, 9, 11, 12, 10, 6, 11, 6, 13, 7, 7, 9, 10, 14 |

- **Assimetria (9,4) vs (3,8) é geometria, não preferência.** O pad (3,8) fica no quadrante sudoeste, na direção da deriva inicial a partir de A (0,0): distância em linha reta 8,54 unidades ≈ **85 ticks** a 0,1/tick — exatamente a mediana observada (89). O pad (9,4) só é alcançado por quem já está no leste (ou por quem teleportou para lá). Os `from` confirmam: para (9,4), `from` = (2,7) 77×, (3,7) 26×, (2,8) 19× (vizinhança do pad (3,8)); para (3,8), `from` = (9,5) 15×, (10,4) 12×, (10,3) 7×, (8,4) 6×, (8,5) 4× (vizinhança do pad (9,4)). **CONFIRMADO.**
- **O salto de usos na geração 6 (de 2 para 17) não tem causa identificada.** Os usuários de teleporte das gerações ≥ 6 descendem de muitos ancestrais-raiz distintos (nenhum ancestral concentra os casos), o que exclui uma única linhagem "teleportadora". Hipóteses (linhagem de elite com viés sudoeste, memória coletiva acumulada, deriva) não são distinguíveis com os JSONs. **NÃO CONFIRMADO** (ver §6.4).

### 5.2 O teleporte desloca — e o deslocamento aparece nos números

| Métrica | Usuários de teleporte (n=140) | Não-usuários (n=490) |
|---|---|---|
| Células 12×12 visitadas (média) | **17,41** | 10,21 |
| Mini-células visitadas (média) | **142,8** | 84,5 |
| Descobertas novas (média) | 2,26 | 1,54 |
| Score médio | **−18,87** | −33,82 |
| Colisões (média) | 126,9 | 167,2 |
| `final_tick` médio | 232,0 | 219,1 |
| Presos (`stuck`) | 56/140 (40,0%) | 263/490 (53,7%) |
| Presos que se recuperaram | 24/56 | 101/263 |

- **O teleporte é praticamente o único acesso à região nordeste.** Indivíduos teleportados para (9,4) visitaram em média **3,69** células da região NE (colunas 8–11, linhas 0–5); não-usuários, **0,01** — quase ninguém chega lá a pé, embora o caminho exista (o canto NE livre nunca foi visitado por ninguém: células (9,0), (9,1), (10,0), (10,1), (11,0), (11,1) estão entre as 17 nunca visitadas). O teleporte entrega o agente no leste; ele explora um pouco ao redor (média 3,69 de 24 células da região) e não avança ao canto. **CONFIRMADO.**
- **Ida e volta sem rumo:** 23 indivíduos usaram **os dois sentidos** (teleportaram para (9,4) e para (3,8)) — pingue-pongue entre os pads. **CONFIRMADO.**
- **Correlação não é decisão:** usuários de teleporte visitam mais células (correlação usos × visitadas = 0,456), mas a direção causal é ambígua — é preciso já ter caminhado até o sudoeste para alcançar o pad (3,8). O teleporte seleciona os indivíduos que já exploraram mais; não se pode afirmar que ele *cause* a exploração adicional. **PROVÁVEL** que haja efeito causal parcial (o acesso ao NE é quase exclusivo via teleporte), mas a magnitude não é separável com estes dados.

### 5.3 O teleporte não ajudou na missão — e o vencedor não o usou

- **Vitória:** 1/630, geração 0, **0 teleportes**.
- **Chave:** 5 coletas. Dos 3 portadores de chave que usaram teleporte, **todos teleportaram DEPOIS da coleta** (chave nos ticks 119–146; primeiro teleporte nos ticks 220–223). Nenhum indivíduo coletou a chave depois de teleportar. Os outros 2 portadores nunca teleportaram. **CONFIRMADO: nenhum uso de teleporte contribuiu para alcançar a chave.**
- **Porta/B:** 0 usuários de teleporte visitaram as células do cômodo de B (10,11)/(11,11). 18 usuários visitaram células de aproximação da porta (9,11)/(10,10), contra 9 não-usuários — chegar perto da porta depois de teleportar não se converteu em entrada (a porta exige a chave, e nenhum deles a tinha ao chegar lá; verificar ordem exigiria a trajetória, não persistida — **NÃO VERIFICÁVEL** se algum deles tinha a chave naquele momento).
- **Célula da chave (6,6):** visitada por 3/140 usuários e 2/490 não-usuários — diferença proporcionalmente pequena e sem relação temporal demonstrável com o teleporte.

### 5.4 O teleporte mata: 64 das 65 mortes são de usuários de teleporte

Este é o achado mais forte da frente:

| Métrica | Valor |
|---|---|
| Mortes totais | **65** (todas `reason = objective_or_agent_failure`; 0 mortes por inimigo, por desenho) |
| Mortes entre usuários de teleporte | **64/140 (45,7%)** |
| Mortes entre não-usuários | **1/490 (0,2%)** |
| Mortes com `death_tick` após o primeiro teleporte | **55/64**; mediana de `death_tick − primeiro teleporte` = **+39 ticks** |
| Visitas a células de armadilha (8,4)/(4,8) | usuários: 26 e 22; não-usuários: **0 e 0** |

- **Mecanismo (código + geometria, §3.4):** aterrissar num pad é aterrissar a 1,0 unidade da armadilha vizinha — exatamente o limite de contato (0,5 + 0,5). No tick seguinte, se o agente não se afastar, sofre 1,0 de dano; com `Health` 3,0, **3 acionamentos matam**. A armadilha rearma quando o agente se afasta > 1,5 e pode atingi-lo de novo — e o agente, sem sensor de armadilha confiável a curta distância (o `ProximitySensor` só mostra o alvo mais próximo entre 4 tipos; a armadilha some se um inimigo estiver mais perto), tende a permanecer na vizinhança do pad.
- **Cautela:** 9 dos 64 morreram no tick do primeiro teleporte ou antes (nunca chegaram a teleportar depois de morrer — ou morreram no mesmo tick registrado). A granularidade de tick entre trajetória e eventos tem possível defasagem de 1 tick (a trajetória é registrada após `finish_step`), por isso mortes no "mesmo tick" do teleporte não permitem afirmar a ordem exata dos eventos naquele tick. Além disso, visitar a *célula* da armadilha não é necessário para o contato (basta estar a ≤ 1,0) — por isso apenas 16/64 mortos registraram visita à célula da armadilha. A atribuição é **PROVÁVEL** (não CONFIRMADO): a associação estatística é extrema (45,7% vs 0,2%), o mecanismo geométrico é confirmado no código, e 55/64 mortes ocorrem depois do primeiro teleporte — mas a prova por indivíduo exigiria o log de eventos `trap.triggered` por tick, que não foi persistido nos JSONs.
- **Consequência para a leitura dos 166 usos:** cada teleporte é também uma entrega numa zona de dano. O "uso" do teleporte tem um custo de sobrevivência que o score não mostra diretamente (morte = −1; o custo real é o fim do episódio).

## 6. Causa-raiz confirmada ou hipótese ainda não confirmada

### CONFIRMADO — C1. O teleporte é usado por acidente, não por decisão
O agente não tem representação do pad, do destino ou da ligação (C2). Os teleportes concentram-se nos ticks 80–100, compatíveis com a deriva em linha reta desde A até o pad sudoeste (85 ticks previstos, 89 observados). A assimetria (9,4) 122 vs (3,8) 44 é explicada pela posição dos pads, não por escolha. **Quantidade de ativações ≠ uso inteligente.**

### CONFIRMADO — C2. Não existe representação aprendível da relação entre os pads
Raios dão categoria 6 (indistinguível de "outra coisa"); proximidade ignora teleporte; nenhum sensor lê `entity.teleported`; nenhuma descoberta, memória ou mapa registra a ligação; o sensor de mapa estava desligado. Um agente **não pode** aprender "o pad (3,8) leva a (9,4)" com os sinais disponíveis. Qualquer melhora futura no uso do teleporte exige primeiro criar essa representação (sensor, memória ou ambos) — não basta mais gerações.

### CONFIRMADO — C3. Cooldown e rearme funcionam corretamente
Desarme de origem+destino no disparo, rearme só fora da sobreposição e após o cooldown, sem retrigger sobre o pad, sem morte por teleporte (`dangerous: False`). Nenhuma evidência de loop infinito, bounce-back imediato ou teleporte duplo no mesmo tick.

### PROVÁVEL — C4. O teleporte entrega o agente numa armadilha (custo de sobrevivência)
Geometria exata (1,0 = limite de contato), 64/65 mortes entre usuários, 55/64 após o primeiro teleporte, 0/490 não-usuários visitaram células de armadilha. A morte por armadilha após teleporte é o mecanismo mais plausível para a quase-totalidade das mortes do experimento. A ressalva é a granularidade dos dados (sem log de `trap.triggered` por indivíduo), por isso **PROVÁVEL** e não CONFIRMADO.

### PROVÁVEL — C5. O teleporte aumenta o deslocamento, mas não a exploração orientada
Usuários visitam mais células e são o único acesso ao NE — mas 23 fazem pingue-pongue entre os pads, nenhum chega a B, nenhum usa o teleporte para buscar a chave, e o ganho de cobertura no NE (3,69 células) é pequeno diante da região (24 células). O teleporte funciona como **deslocamento aleatório de longo alcance**, não como ferramenta de exploração: ele muda onde o agente está, sem mudar como ele decide.

### NÃO CONFIRMADO — H1. O salto de usos na geração 6 é aprendizagem
Usos por geração saltam de 2 (g5) para 17 (g6) e permanecem altos (6–17/g). Sem uma linhagem única dominante e sem dados de pesos/memória, não dá para distinguir aprendizagem (genomas com viés sudoeste selecionados) de artefato (memória coletiva acumulada, deriva da seleção por mini-células). Requer análise de linhagem com os genomas — fora dos dados disponíveis.

### REFUTADO — R1. "O teleporte ajudou a chegar a B / à chave"
O vencedor usou 0 teleportes; nenhum portador de chave teleportou antes da coleta; nenhum usuário de teleporte entrou no cômodo de B. **REFUTADO.**

### REFUTADO — R2. "O cooldown/rearme está quebrado (loop de teleporte)"
Não há teleportes em ticks consecutivos pelo mesmo indivíduo, nem uso duplo no mesmo tick; o mecanismo de desarme duplo + rearme fora da sobreposição está correto no código. **REFUTADO.**

### NÃO VERIFICÁVEL COM OS DADOS DISPONÍVEIS — N1. Ordem temporal fina (o que o agente fez logo após teleportar)
`visited_cells_list` é um conjunto ordenado alfabeticamente; a trajetória não foi persistida. Não é possível saber, por indivíduo, quais células foram visitadas após cada teleporte, nem se algum agente voltou ao pad deliberadamente, nem a ordem exata entre teleporte e morte no mesmo tick. Requer re-execução com persistência de trajetória/eventos — fora do escopo.

## 7. Impacto no experimento

1. **Os 166 usos são ruído de deriva, não evidência de competência.** Interpretá-los como "o agente aprendeu a usar o teleporte" seria falso: o sistema não fornece os sinais necessários para aprender.
2. **O teleporte distorceu a métrica de cobertura:** a região NE só aparece na cobertura global por causa dele (não-usuários: 0,01 célula NE em média). Sem o teleporte, a cobertura acumulada seria menor — e a leitura "88% do mapa descoberto" depende de um mecanismo que os agentes não controlam.
3. **O teleporte foi o principal vetor de mortalidade:** 64/65 mortes. Como a morte encerra o episódio (`objective_or_agent_failure`, `final_tick` médio dos mortos 160,6), o teleporte encurtou a vida dos indivíduos que mais exploravam — um viés que contamina todas as outras métricas (cobertura, descobertas, score) contra os exploradores.
4. **O aumento de usos nas gerações 6–20 coincide com a queda do melhor score** (ver Módulo 03): mais teleporte, mais mortes por armadilha, menos tempo de vida útil — correlação observada, causalidade não isolada, mas coerente com C4.

## 8. Impacto potencial no projeto

1. **Colocar um pad a 1,0 unidade de uma armadilha (exato limite de contato) é um defeito de desenho de mapa, não de IA.** Qualquer agente que use o teleporte "corretamente" é punido. Em mapas futuros, pads e armadilhas precisam de separação maior que a soma dos raios — ou a armadilha precisa de `trigger_range`/zona distinta do contato físico.
2. **Sem representação, não há aprendizagem de teleporte.** Se o projeto quiser agentes que usem teleporte deliberadamente, é preciso: (a) um sensor que identifique o pad (categoria própria nos raios e/ou entrada de proximidade); (b) um registro da ligação origem→destino (descoberta/memória); (c) um sinal de "teleportei" na observação. Hoje nenhum dos três existe.
3. **A métrica de "usos de teleporte" deve ser acompanhada de "mortes pós-teleporte" e "cobertura pós-teleporte".** Contar ativações isoladamente superestima competência e esconde custo.
4. **A ordem de processamento (`_process_traps` antes de `_process_teleporters`) merece atenção:** o agente que pisa no pad é avaliado contra armadilhas na posição antiga e, no tick seguinte, contra a armadilha do destino — sem nenhum tick de "graça" após o salto. Se a intenção for que o teleporte seja seguro, o destino precisa de uma janela de imunidade ou de distância mínima de perigos.
5. **Nada aqui sugere atalho para B:** nenhum destino de teleporte fica dentro do cômodo de B (a única entrada continua sendo a porta), e nenhum uso levou a B. O teleporte, como implementado, é um risco — não um vazamento.

## 9. Como reproduzir (comandos/leitura, sem modificar nada)

```bash
# 1. Ler a mecânica do teleporte
sed -n '522,612p' ~/workspace/nlg-experimento-12x12/src/neural_link_game/engine/scenario.py
sed -n '37,60p' ~/workspace/nlg-experimento-12x12/src/neural_link_game/domain/interactions.py

# 2. Confirmar que nenhum sensor identifica o teleporte
grep -n "teleport" ~/workspace/nlg-experimento-12x12/src/neural_link_game/domain/sensors.py
# (nenhuma ocorrência: nem RaySensor, nem ProximitySensor, nem ContactSensor o mencionam)
grep -n "entity.teleported" -r ~/workspace/nlg-experimento-12x12/src/neural_link_game --include=*.py
# (só a emissão em engine/scenario.py; nenhum sensor ou memória o consome)

# 3. Recalcular as estatísticas deste módulo a partir dos JSONs (somente leitura)
python3 - <<'EOF'
import json, statistics, collections, math
rows = [json.loads(l) for l in open('/home/hatch/workspace/experimento-chave-teleporte-12x12/results-individuals.jsonl')]
tp = [r for r in rows if r['teleport_uses']]; nt = [r for r in rows if not r['teleport_uses']]
print('usos:', sum(len(r['teleport_uses']) for r in rows), 'indivíduos:', len(tp))
to = collections.Counter(tuple(t['to']) for r in rows for t in r['teleport_uses'])
print('destinos:', to)
first = [min(t['tick'] for t in r['teleport_uses']) for r in tp]
print('primeiro teleporte: mediana', statistics.median(first), '| entre 80-100:', sum(1 for t in first if 80 <= t <= 100))
print('mortes: tp', sum(r['deaths'] for r in tp), 'não-tp', sum(r['deaths'] for r in nt))
print('visitadas: tp %.2f não-tp %.2f' % (statistics.mean([r['visited_cells'] for r in tp]), statistics.mean([r['visited_cells'] for r in nt])))
print('distância A->pad(3,8): %.2f unidades = %.0f ticks a 0,1/tick' % (math.hypot(3, 8), math.hypot(3, 8) * 10))
EOF

# 4. Conferir a geometria pad-armadilha no mapa
python3 -c "
import json; m = json.load(open('/home/hatch/workspace/experimento-chave-teleporte-12x12/map.json'))
for b in m['grid']['blocks']:
    if b['type'] in ('teleporter','trap'): print(b['type'], (b['col'], b['row']))
print('distância pad->armadilha: 1,0 = raio armadilha 0,5 + raio agente 0,5 (limite exato de contato)')"
```

## 10. O que precisa ser investigado ou corrigido posteriormente

1. **Separar pads de armadilhas** no mapa (distância > 1,0 entre centros, com margem) ou documentar explicitamente que o teleporte é uma armadilha — hoje o desenho pune o uso "correto" do teleporte e contamina a mortalidade do experimento.
2. **Persistir trajetória e eventos por tick** (`entity.teleported`, `trap.triggered` com tick e posição) nos próximos experimentos, para que a atribuição teleporte→morte e a análise antes/depois sejam feitas por indivíduo, não por conjunto de células.
3. **Criar representação de teleporte antes de medir "uso inteligente":** categoria própria nos raios, entrada de proximidade para teleporte, sinal de teleporte na observação e um tipo de descoberta/memória para a ligação origem→destino. Sem isso, mais gerações não ensinam o uso.
4. **Investigar o salto de usos na geração 6** com os genomas e a linhagem (H1): verificar se há um ancestral comum com viés sudoeste ou se é efeito da memória coletiva — requer os checkpoints da população, não apenas os JSONs.
5. **Medir o teleporte com métricas de resultado** (cobertura nova após o salto, aproximação da chave/porta após o salto, mortes em N ticks após o salto), não com contagem de ativações.
6. **Revisar a ordem trap→teleporte e a ausência de janela pós-salto:** avaliar se o agente deve ter ao menos 1 tick para se afastar do destino antes da avaliação de armadilhas — ou se a punição imediata é o comportamento desejado do mapa.
7. **Não usar `visited_cells_list` como trajetória** (lista ordenada alfabeticamente, sem ordem temporal) — limitação que afetou as Frentes 3 e 5 igualmente.
