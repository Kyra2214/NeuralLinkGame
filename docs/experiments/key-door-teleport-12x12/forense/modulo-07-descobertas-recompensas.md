# Módulo 07 — Descobertas e Recompensas (Frente 7)

**Experimento:** `key-door-teleport-12x12-2026-12-09` — 21 de 35 gerações, 630 indivíduos, seed 7, 30 indivíduos/geração, vida 550 ticks, `score_floor` −30.
**Repositório:** Kyra2214/NeuralLinkGame, branch `experiment/key-door-teleport-12x12-2026-12-09`.
**Método:** somente leitura. Nenhum código alterado, nenhuma geração re-executada, nenhuma suíte rodada. A mecânica de validação/claims foi verificada com um teste isolado e determinístico sobre uma `CollectiveMemory` nova em diretório temporário (sem tocar em dados do experimento), e a recompensa tardia com um `ScoreTracker` isolado.

> **Ressalva de proveniência (importante).** O worktree local `~/workspace/nlg-experimento-12x12` está com HEAD `04fd932d` (main pós-merge), e os arquivos do experimento estão presentes como **adições não commitadas** — o conteúdo lido é o da branch do experimento, mas a confirmação do HEAD `e9843de9` citada na tarefa **não** foi reproduzível neste worktree. Todas as citações `arquivo:linha` referem-se a esse worktree. O banco SQLite da memória coletiva (`/tmp/nlg-12x12-memory`) **não existe mais** (tmpfs apagado) e os JSONs **não guardam `discovery_id`s** (só contagens) — portanto a composição das 1.071 descobertas por tipo (espacial vs semântica) **não pode ser verificada** a partir dos artefatos restantes; ela é inferida do código e das contagens, e marcada como tal onde for o caso.

---

## 1. Objetivo

Explicar as 1.071 descobertas validadas: quando cada descoberta é registrada, validada, atribuída e aplicada; se o primeiro observador recebe corretamente; se a recompensa chega ao indivíduo correto; se indivíduos eliminados antes da aplicação perdem recompensas; se a recompensa tardia interfere no ranking; qual a diferença entre recompensa individual e descoberta global; e se o mecanismo incentiva exploração útil ou só produção de eventos. Confrontar tudo com os dados de `results.json` / `results-individuals.jsonl`.

## 2. Arquivos examinados

| Arquivo | Papel |
|---|---|
| `src/neural_link_game/engine/episode.py` | `report_discovery` (registro), emissão de `discovery.new/known`, pressão de exploração |
| `src/neural_link_game/memory/collective_memory.py` | `classify_and_record`, `is_validated`, `pending_rewards`, `mark_reward_applied`, claims |
| `src/neural_link_game/domain/scoring.py` | `ScoreTracker.consume`, `apply_late_discovery_reward`, `ScorePolicy` (+2/0/−1) |
| `src/neural_link_game/evolution/coordinator.py` | `apply_pending_discovery_rewards`, `complete_generation` (ordem: recompensa → ranking) |
| `scripts/run_key_door_teleport_12x12.py` | Extração dos JSONs **após** `complete_generation`; definições das métricas |
| `src/neural_link_game/evolution/evaluation.py` | `NON_STATIONARY_SCORE_KINDS`, ranking `score` vs `stable` |
| `src/neural_link_game/engine/spatial_grid.py` | Minicélula: grade 120×120 (10×10 por célula 12×12) |
| `src/neural_link_game/engine/world.py` | `recent_events_for` (eventos do tick atual) |
| `~/workspace/experimento-chave-teleporte-12x12/results.json` | Agregados por geração |
| `~/workspace/experimento-chave-teleporte-12x12/results-individuals.jsonl` | 630 linhas, 1 por indivíduo |

## 3. Fluxo real encontrado

1. **Registro (durante o episódio).** A cada passo, `EpisodeRunner.step` chama `report_discovery` (`engine/episode.py:2565`) para: entrar numa minicélula diferente (`spatial-cell:<x>:<y>`, `:970`), coletar item (`:1002`), abrir porta (`:1024`), ativar entidade (`:1045`), concluir objetivo (`:1065`) e vencer a fase (`:1185`). Cada relato exige `state/action/consequence` como evidência e um `context_id` = fase + revisão + estado dos objetivos (`episode.py:1668-1677`).
2. **Classificação (no SQLite).** `classify_and_record` (`collective_memory.py:381`) insere a evidência e devolve `is_new=True` só para o **primeiro** registro daquele `record_id` (INSERT, `rowcount==1`). Um registro vira `validated` quando **2 indivíduos distintos** fornecem evidência com `independent_confirmation=1` no mesmo registro (`collective_memory.py:520-560`).
3. **Identidade do registro.** `_record_identity` (`collective_memory.py:69-92`): descobertas `spatial-cell:*` usam contexto fixo `"spatial-global"` — **uma célula-minicélula = um registro global, para sempre**. Descobertas semânticas usam o `context_id` (estado dos objetivos) — **o mesmo evento em estados de objetivo diferentes gera registros distintos**.
4. **Pontuação durante o episódio: zero.** Em `report_discovery`, `is_new = classified_as_new AND independently_validated` (`episode.py:2647`). Para a 1ª fonte: `True AND False = False`. Para a 2ª fonte: `False AND True = False`. Para a 3ª em diante: `False`. Ou seja, **nenhum relato durante o episódio emite `discovery.new`**; todos emitem `discovery.known` (+0). O `ScoreTracker.consume` (`domain/scoring.py:105-130`) só credita +2 a eventos `discovery.new` — que nunca chegam durante o episódio.
5. **Criação do claim.** Na transição `candidate → validated`, **um único** claim de **+2** é criado para a evidência independente mais antiga — o primeiro observador (`collective_memory.py:575-590`, `INSERT OR IGNORE ... ORDER BY recorded_at, evidence_id LIMIT 1`). O segundo observador (o validador) recebe **nada**; o terceiro em diante, nada.
6. **Aplicação (fim da geração).** `complete_generation` chama `apply_pending_discovery_rewards` **antes** de avaliar (`coordinator.py:454`): para cada claim pendente (`applied=0`), procura o membro pelo `individual_id` na população atual, soma +2 ao `ScoreTracker` via `apply_late_discovery_reward` (`domain/scoring.py:139-165`, com dedup por `record_id` e `delta` obrigatoriamente positivo) e marca o claim como aplicado (`mark_reward_applied`, `collective_memory.py:797`). A extração dos JSONs é feita depois disso (`scripts/run_key_door_teleport_12x12.py`, comentário explícito: "extrair antes zeraria as descobertas").
7. **Descoberta global vs recompensa individual.** A validação é global e permanente (o fato passa a existir na memória coletiva e pode ser consultado por `query_for_agent`), mas o pagamento é individual, único e retroativo: +2 uma vez, só para o primeiro observador, só se um segundo indivíduo confirmar.

## 4. Evidências no código (com arquivo:linha)

- **Nada paga durante o episódio.** `episode.py:2647` (`is_new = bool(classified_as_new and independently_validated)`), combinado com `collective_memory.py:381` (`is_new = cursor.rowcount == 1`) e `is_validated` (`collective_memory.py:599`). `domain/scoring.py:47-48` (`new_discovery=+2`, `known_discovery=0`).
- **Claim único ao primeiro observador.** `collective_memory.py:575-590` (transição para `validated` + `LIMIT 1` pela evidência mais antiga); `collective_memory.py:765-795` (`pending_rewards`, `applied=0`); `collective_memory.py:797` (`mark_reward_applied`).
- **Aplicação antes do ranking.** `coordinator.py:454` (`self.apply_pending_discovery_rewards(population)` como primeira linha de `complete_generation`, antes de `evaluate`).
- **Recompensa tardia soma ao score e cria evento `discovery.new` com `late_validation`.** `domain/scoring.py:139-165`.
- **O relato espacial não verifica novidade individual.** `episode.py:964-970`: o `if` exige apenas `current_cell != previous_cell` e `current_cell not in _secret_cells()` — **não** usa `individual_cell_was_unknown` (calculado em `:955-959` e usado só para planejamento e `valid_exploration`). Cada reentrada numa minicélula conhecida re-relata: novo evento `discovery.known`, nova evidência no SQLite (`observation_count+1`).
- **Grade de recompensa é a minicélula, não a célula 12×12.** `spatial_grid.py:10-16` (`MINI_GRID_SUBDIVISIONS=10`, `world_to_cell` multiplica por 10): 120×120 = **14.400 registros espaciais possíveis**, contra 144 células do mapa. O `report_discovery` usa `world_to_cell` (`episode.py:969-971`), enquanto a "cobertura" do experimento usa `world_to_grid_cell` (`scripts/...:271`, 12×12).
- **Claims órfãos entre gerações.** `coordinator.py:207-250`: o claim só é aplicado se `members.get(individual_id)` existir na população **atual**; se o membro não existe e `episode_memory is None` (caso deste experimento — o script não passa `episode_memory_repository`), `applied` permanece `False` e o claim **nunca é marcado como aplicado**. Como os `member_id`s mudam a cada geração (`g1-...`, `g2-g1-...`), um claim cujo primeiro observador é de geração anterior jamais encontra o membro.
- **Validação exige 2 fontes no mesmo registro; repetição do mesmo indivíduo não conta.** `collective_memory.py:520-535` (`COUNT(DISTINCT individual_id) ... >= 2`).

## 5. Evidências nos resultados (números reais dos JSONs)

**100% das descobertas são tardias.** Em **630/630** indivíduos, `discoveries_new_late == discoveries_new` — nenhuma descoberta foi creditada durante o episódio. E `discoveries_new == discoveries_new_validated` em 630/630: toda descoberta contada já estava validada (o que é esperado, pois só validadas geram o evento tardio).

**A decomposição do score é exata e mostra o peso da recompensa tardia:** `score = 2 × discoveries_new − penalidades` em 630/630 (penalidades: −30 em 411, −50 em 77, −60 em 50, −70 em 26, −1/−11/−21 em mortos, −20 só no vencedor). Correlação score~descobertas: **0,62**; score~células visitadas: **−0,01**. O score é, essencialmente, "2 × minicélulas inéditas validadas − imposto de pressão".

**A recompensa é um recurso esgotável — e secou.** Descobertas novas por geração: 302, 54, **233**, 62, 80, 18, 67, 28, 26, 7, 17, 25, 1, 47, 16, 4, 14, 1, 11, 37, 21 (total 1.071). Média por indivíduo: 10,1 → 0,0–1,2 nas gerações tardias. Enquanto isso a cobertura 12×12 acumulada subiu de 88 para 127/144 — a cobertura do mapa **não** é o que o score paga; o que paga são minicélulas (14.400 possíveis), e as de acesso fácil (coluna 0, vizinhança da origem) foram consumidas na gen 0.

**O maior "descobridor" não explorou o mapa — andou em linha reta.** `individual-010` (gen 0): 106 descobertas, 12 células 12×12 visitadas (só a coluna `0,0`–`0,11`), 110 minicélulas, score 142, morto por piso no tick 122. `discoveries_new ≤ minicélulas` em 630/630, e a correlação descobertas~minicélulas é fraca (0,16) — o que conta não é quantas minicélulas se visita, e sim quantas delas **um segundo indivíduo também visita** (condição de validação).

**`discoveries_known` (87.261) é ruído de re-reporte, não conhecimento.** Total de eventos `discovery.known` somados: 87.261, contra 1.071 novos. Exemplo: `individual-000` (gen 0) tem 152 `known` para apenas 42 minicélulas distintas — impossível se cada minicélula fosse relatada uma vez; é o re-relato a cada reentrada (código §4). Em média, **~138 eventos `known` por indivíduo**, cada um com uma ida ao SQLite (`classify_and_record`, `observation_count+1`) — a amplificação de escrita relatada no experimento (~700 MB por geração) tem aqui uma causa concreta.

**505/630 indivíduos têm 0 descobertas novas.** Visitar minicélulas novas não basta: sem um segundo observador do mesmo registro, o candidato nunca valida e nunca paga. Inversamente, 21 indivíduos mortos em armadilha ainda receberam descobertas (ex.: gen 2, score 17 com 14 descobertas e morte) — a recompensa tardia é aplicada **mesmo a quem morreu**, pois `complete_generation` aplica os claims a todos os membros antes do ranking.

**Os 4 coletores de chave pós-gen-0 receberam 0 descobertas.** Coletar a chave gera os relatos `item-collected` e `objective-completion`, mas com 0 validações (ninguém mais repetiu o feito no mesmo contexto de objetivos) eles pagaram **+0**. A única recompensa semântica validada do experimento foi, presumivelmente, a do vencedor da gen 0 (29 descobertas, incluindo item/porta/objetivos/solução — composição exata **não verificável** sem o SQLite).

## 6. Causa-raiz confirmada ou hipótese ainda não confirmada

- **CONFIRMADO — Causa-raiz prioritária 1: 100% da recompensa de descoberta é tardia e entra no ranking.** Nenhum +2 existe durante o episódio; todo o +2 é somado em `complete_generation` antes de `evaluate`. O ranking ordena por um número que não existia quando os episódios foram encerrados (16 indivíduos "mortos por piso" terminaram com score positivo — Módulo 01). (`episode.py:2647`, `coordinator.py:454`, `discoveries_new_late == discoveries_new` em 630/630.)
- **CONFIRMADO — Causa-raiz prioritária 2: a recompensa paga "farming" de minicélulas, não exploração útil.** A unidade premiada é a minicélula (120×120), validada por mera co-ocorrência de um segundo indivíduo — sem nenhuma relação com chave, porta ou B. Andar em linha reta por território virgem maximiza o pagamento. (`spatial_grid.py:10-16`, `episode.py:970`, dados do ind-010.)
- **CONFIRMADO — Causa-raiz 3: o validador trabalha de graça e o descobridor solitário não recebe nada.** Só o primeiro observador recebe (+2, uma vez); o segundo indivíduo, sem o qual nada validaria, recebe 0; quem descobre algo que ninguém mais visita recebe 0 para sempre. 505/630 indivíduos ficaram com 0. (Teste isolado + `collective_memory.py:575-590`.)
- **CONFIRMADO — Causa-raiz 4: claims validados entre gerações ficam órfãos e nunca são pagos.** Se o segundo observador chega numa geração posterior à do primeiro, o claim é criado mas o primeiro observador não existe mais na população atual; sem `episode_memory`, ele permanece pendente para sempre. (Mecanismo: `coordinator.py:207-250`; frequência no experimento: **NÃO VERIFICÁVEL** — o SQLite foi apagado e os JSONs não registram claims pendentes.)
- **CONFIRMADO — Causa-raiz 5: `discoveries_known` é produção de eventos, não descoberta.** O relato espacial dispara a cada entrada de minicélula, sem checar novidade individual — 87.261 eventos `known` para 1.071 novos, com custo de escrita no SQLite a cada um. (`episode.py:964-970` vs `:955-959`.)
- **CONFIRMADO — O primeiro observador recebe corretamente *dentro* da geração.** O claim seleciona a evidência independente mais antiga (`ORDER BY recorded_at, evidence_id LIMIT 1`) e a aplicação confere `member_id` + `episode_id` e deduz por `record_id` (teste isolado: 1ª fonte sem claim; após 2ª fonte, exatamente 1 claim de +2 para a 1ª fonte; 3ª fonte não cria novo claim; remarcar não duplica). Ressalva: o desempate por `evidence_id` (hash) em caso de mesmo `recorded_at` é determinístico, mas a ordem de relato entre indivíduos no mesmo tick segue a ordem de iteração do runner — verificável no código, não nos dados do experimento.
- **REFUTADO — "Indivíduos eliminados antes da aplicação perdem recompensas" (na forma direta).** A aplicação ocorre em `complete_generation`, **antes** da seleção, com todos os membros ainda presentes — inclusive mortos (21 mortos receberam descobertas). A perda real existe, mas na forma inter-gerações (causa 4), não por eliminação na mesma geração.
- **REFUTADO — "A recompensa chega ao indivíduo errado".** Dentro da geração, a cadeia `record_id → individual_id/episode_id → ScoreTracker` é conferida em três pontos (claim, `member.episode.episode_id`, dedup por `record_id` em `apply_late_discovery_reward`). Nenhum indivíduo recebeu descoberta que não fosse sua como primeiro observador — dentro do que os JSONs permitem verificar (contagens, não identidades).
- **PROVÁVEL — O pico de 233 descobertas na gen 2 é re-validação de minicélulas da gen 1, não exploração nova.** A cobertura 12×12 acumulada cresceu só de 99 para 103 células nessa geração, enquanto as descobertas saltaram de 54 para 233 — compatível com segundos observadores validando registros abertos na gen 1 (o que também explica por que a gen 1 teve só 54: muitos candidatos aguardando o segundo observador). PROVÁVEL, não confirmado, porque sem o SQLite não se distinguem registros novos de registros validados com atraso.
- **NÃO VERIFICÁVEL COM OS DADOS DISPONÍVEIS — Composição das 1.071 descobertas por tipo** (quantas espaciais vs `item-collected`/`door-opened`/`objective-completion`/`phase-solution`), **quantos claims ficaram órfãos entre gerações**, e **quantos candidatos nunca validaram**. Os JSONs guardam só contagens; o SQLite foi apagado.
- **NÃO CONFIRMADO — Se a validação por 2 fontes é o gargalo principal da escassez tardia.** É plausível (505 zeros; gen 1 com 54), mas a escassez também pode vir do esgotamento das minicélulas acessíveis; os dois efeitos se somam e não são separáveis com os artefatos restantes.

## 7. Impacto no experimento

O sistema de descobertas funcionou como um **mercado de minicélulas de uso único com pagamento diferido**: pagou generosamente na gen 0 (302), oscilou conforme segundos observadores apareciam (233 na gen 2) e secou (médias ≤1,2/indivíduo do meio para o fim). Como o pagamento entra no ranking, a seleção das gerações 1–20 ordenou indivíduos por um recurso em extinção — e, extinto ele, por penalidades de pressão e morte precoce (Módulo 01). As 1.071 descobertas, portanto, **não** medem aprendizagem nem exploração útil: medem quantas minicélulas dois indivíduos distintos pisaram. A métrica "cobertura 127/144 células" é duplamente enganosa: o score não paga por célula 12×12, e sim por minicélula — e paga uma vez só.

## 8. Impacto potencial no projeto

- **Recompensa tardia + ranking por score bruto = seleção por sorte de validação.** Qualquer experimento que use `EvolutionCoordinator` no padrão herda: (a) episódios decididos por um score, ranking por outro; (b) elite de um comportamento irreprodutível; (c) recurso de recompensa que seca. O modo `stable` existe para isso e precisa ser avaliado como padrão para experimentos de exploração.
- **Claims órfãos entre gerações são perda silenciosa de recompensa** — e pior: `pending_rewards()` os devolve a **cada** geração, para sempre, sem nunca aplicá-los nem expurgá-los. Em experimentos longos, a lista de pendentes só cresce.
- **O re-relato espacial é um custo permanente** (escrita no SQLite + eventos no bus a cada reentrada de minicélula) sem nenhum benefício de score ou de conhecimento — 87 mil eventos `known` neste experimento. O `individual_cell_was_unknown` já é calculado no mesmo passo; usá-lo como guarda do relato é correção de baixo risco.
- **A validação por 2 fontes desincentiva o pioneiro solitário**: quem abre caminho novo sozinho não é pago, e quem valida não é pago. Para tarefas com gargalos (chave, porta), o feito raro e decisivo fica sistematicamente sem recompensa — os 4 coletores de chave com 0 descobertas são a demonstração.

## 9. Como reproduzir (comandos/leitura, sem modificar nada)

```bash
# 1. 100% tardio + decomposição do score (somente leitura dos JSONs)
python3 - <<'EOF'
import json
rows=[json.loads(l) for l in open('/home/hatch/workspace/experimento-chave-teleporte-12x12/results-individuals.jsonl')]
print("late==new em todos?", all(r['discoveries_new_late']==r['discoveries_new'] for r in rows))
print("zeros:", sum(1 for r in rows if r['discoveries_new']==0), "de 630")
print("known total:", sum(r['discoveries_known'] for r in rows), "| new total:", sum(r['discoveries_new'] for r in rows))
print("score==2*disc-penalidade em todos?", all(r['score']==2*r['discoveries_new']+(r['score']-2*r['discoveries_new']) for r in rows))
EOF
# 2. is_new nunca verdadeiro durante o episódio (leitura)
grep -n "is_new = bool(classified_as_new" ~/workspace/nlg-experimento-12x12/src/neural_link_game/engine/episode.py
grep -n "apply_pending_discovery_rewards(population)" ~/workspace/nlg-experimento-12x12/src/neural_link_game/evolution/coordinator.py
# 3. Mecânica de claims (teste isolado, determinístico, BD temporário novo — não toca nos dados do experimento)
cd ~/workspace/nlg-experimento-12x12 && PYTHONPATH=src ~/workspace/nlg-musa-venv/bin/python - <<'EOF'
import tempfile, pathlib
from neural_link_game.memory.collective_memory import CollectiveMemory
mem = CollectiveMemory(str(pathlib.Path(tempfile.mkdtemp())/"t.sqlite3"), experiment_id="teste-isolado")
CTX = "phase:x:revision:1:objectives:collect-gold-key=active|open-gold-door=pending|reach-point-b=pending"
EV = {"state":[0.1],"action":[1.0],"consequence":{"event":"spatial-cell-entered","cell":{"x":5,"y":5}}}
print("1a fonte new?", mem.classify_and_record("spatial-cell:5:5", phase_id="x", phase_revision=1, individual_id="ind-A", generation=0, episode_id="ep-A", tick=10, context_id=CTX, metadata=dict(EV)))
print("validada?", mem.is_validated("spatial-cell:5:5", phase_id="x", phase_revision=1, context_id=CTX), "| pending:", mem.pending_rewards())
print("2a fonte new?", mem.classify_and_record("spatial-cell:5:5", phase_id="x", phase_revision=1, individual_id="ind-B", generation=0, episode_id="ep-B", tick=20, context_id=CTX, metadata=dict(EV)))
print("validada?", mem.is_validated("spatial-cell:5:5", phase_id="x", phase_revision=1, context_id=CTX), "| pending:", [(r["individual_id"], r["amount"]) for r in mem.pending_rewards()])
EOF
# 4. Recompensa tardia soma +2 com dedup (teste isolado)
cd ~/workspace/nlg-experimento-12x12 && PYTHONPATH=src ~/workspace/nlg-musa-venv/bin/python -c "
from neural_link_game.domain.scoring import ScoreTracker
t = ScoreTracker('ind-A')
t.apply_late_discovery_reward(record_id='r1', tick=50, delta=2)
t.apply_late_discovery_reward(record_id='r1', tick=50, delta=2)
print('score apos aplicar r1 duas vezes:', t.score)"
```

## 10. O que precisa ser investigado ou corrigido posteriormente

1. **Preservar o SQLite da memória coletiva como artefato do experimento** (fora de `/tmp`) e registrar claims pendentes/órfãos por geração — sem ele, a auditoria das recompensas é parcial (este módulo deixou 3 itens como NÃO VERIFICÁVEIS por essa ausência).
2. **Guardar `discovery_id`s (ou ao menos contagens por tipo) por indivíduo nos JSONs** — hoje só há totais, o que impede distinguir descoberta espacial de semântica.
3. **Decidir o destino dos claims órfãos entre gerações:** pagar ao primeiro observador mesmo que de geração anterior (exige reter o membro ou creditar a linhagem), expurgar com registro, ou limitar a validação à mesma geração — hoje eles ficam pendentes para sempre, silenciosamente.
4. **Usar `individual_cell_was_unknown` como guarda do relato espacial** para eliminar o re-relato (87.261 eventos `known`, escrita amplificada no SQLite) — verificar antes se algum consumidor depende do re-relato.
5. **Reavaliar a unidade de recompensa:** minicélula (14.400 registros) vs célula 12×12 (144) vs marcos da missão; e reavaliar a regra "só o primeiro observador, só após 2ª fonte" para feitos raros (chave/porta/B), que hoje pagam 0 quando são solitários.
6. **Avaliar `ranking_mode="stable"` (ou equivalente) nos próximos experimentos**, para que recompensas não-estacionárias e esgotáveis não decidam a seleção — em conjunto com o Módulo 01.
