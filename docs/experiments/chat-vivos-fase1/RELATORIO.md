# Fase 1 — Chat dos vivos: relatório de implementação

Data: 2026-12-10. Branch: `fix/chat-vivos-2026-12-10` (a partir da `main`
`a9cd7cc3`, worktree `~/workspace/nlg-chat-vivos-worktree`). Nada enviado ao
git (sem push/merge/PR). Base: `PLANO-CORRECOES.md` Fase 1 e `RELATORIO.md`
§6 do re-run parcial 12×12 com flags ligadas.

## Problema (confirmado no código, não só no plano)

1. Ninguém preenchia `_pending_collective_map_messages`: o produtor
   "area-discovery" foi descontinuado em `c851b47c` ("Compartilhar
   descobertas como evidências sem coordenadas") e nada o substituiu. O
   consumidor existia e funcionava em testes (oferta injetada → aceite
   marca origem `"chat"`), mas nenhuma oferta chegava em produção.
2. `world_knowledge_memory` era sempre `None` no caminho do runner
   (o script do re-run 12×12 nunca o ligava; a factory e o coordenador
   nem aceitavam o parâmetro) — `_ingest_collective_messages` retornava
   de imediato e nenhuma mensagem semântica era publicada nem ingerida
   durante a vida.
3. Evidência: 0 registros `accepted_from_chat` em 661 bancos. **Achado
   adicional desta fase:** esses 661 bancos eram os SQLite de
   *learning* (`memory/learning/*.sqlite3`), não memórias individuais —
   e o runner do re-run também nunca ligava `individual_memory` nos
   membros. Ou seja, mesmo com o chat funcionando, o registro
   `accepted_from_chat` nunca poderia existir naquele run: faltavam o
   produtor E a memória individual ligada. A fiação da memória
   individual continua sendo feita pelo chamador (padrão do exemplo
   `run_a_to_b_population.py`, via `PopulationMemoryManager`); a factory
   não a liga (fora do escopo da Fase 1 — é a memória privada da vida,
   com ciclo de slots próprio).

## Decisão de desenho: não reabrir coordenadas no chat semântico

O caminho óbvio — republicar "area-discovery" pelo
`WorldKnowledgeMemory` — foi **rejeitado deliberadamente**: o sanitizador
(`sanitize_for_agent`, módulos 01/11/19/21) remove coordenadas de
payloads de chat por desenho, e `WorldKnowledgeMemory._validate_message`
rejeita "area-discovery" explicitamente. Reabrir esse caminho
desfaria as proteções de segredo de missão.

Em vez disso, a oferta nasce do registro **validado** na memória
coletiva (a mesma coluna dedicada `spatial_cell_json` que já guarda a
célula de B, lida só com a capability do avaliador) e é **puxada** pelo
vivo em `_ingest_collective_messages`. Nenhum mecanismo paralelo: o
consumidor (`_pending_collective_map_messages` → features de decisão
por chat → `_resolve_spatial_chat_choice` → `accept_collective_map_message`)
é o legado, sem alteração; o produtor é o registro validado; a
distribuição é o puxão.

## O que foi implementado

1. **`CollectiveMemory.validated_spatial_offers()`**
   (`src/neural_link_game/memory/collective_memory.py`): devolve os
   registros `spatial-cell:<x>:<y>` com status `validated` (duas fontes
   individuais distintas) e célula na coluna dedicada, ordenados pela
   primeira observação, cada um com a proveniência do PRIMEIRO
   descobridor (quem leva os pontos). Exige a capability do avaliador,
   como `validated_final_point`. `final-point-found` (B) **nunca** é
   oferta — B é semeado por `validated_final_point`, nunca via chat.
   Helpers `_is_cell_int` / `_parse_spatial_cell` (não existiam na
   `main`; existiam só no worktree do re-run).
2. **Produtor no episódio** (`src/neural_link_game/engine/episode.py`):
   o relato de descoberta de célula espacial agora repassa
   `spatial_cell` ao classificador, para a célula viver na coluna
   dedicada (nunca no payload, nunca no bus). Células secretas nem
   chegam ao relato (portão existente).
3. **Puxão pelos vivos** (`EpisodeRunner._pull_validated_map_offers`,
   chamado no início de `_ingest_collective_messages`, antes do retorno
   por falta de memória semântica — o canal de ofertas vive na memória
   coletiva validada, não no chat semântico): no máximo 1× a cada 25
   ticks (`FINAL_POINT_RECHECK_TICKS`, mesma cadência da semeadura de
   B), primeira puxada imediata. Exclui ofertas do próprio indivíduo,
   já pendentes, já resolvidas e de células secretas (defesa em
   profundidade). Formato legado de oferta (`message_id` estável
   derivado do `record_id`, `message_type: "map-offer"`, célula em
   `payload["area"]`, `classification: "green"`, `discovery_id` e
   proveniência do primeiro descobridor). O cérebro decide aceitar ou
   ignorar, como antes — oferta é informação, nunca comando.
4. **Fiação da `WorldKnowledgeMemory` no runner**
   (`src/neural_link_game/evolution/population.py`,
   `src/neural_link_game/evolution/coordinator.py`):
   `PopulationFactory.create(..., world_knowledge_memory=...)` e
   `EvolutionCoordinator(..., world_knowledge_memory=...)` ligam a
   memória em todos os membros com `collective_communication_enabled =
   True` (modo contínuo). Sem ela, o padrão continua `None` e nada
   muda — o chat é opt-in. Metadados da população passam a registrar
   `neural_interface.world_knowledge_chat`. O `begin_generation` do
   coordenador religa a cada geração (cobre os nascidos por reprodução).
   Com a memória ligada, a publicação semântica que já existia no fim
   de `report_discovery` (experience-note sem coordenadas) passa a
   fluir em vida.

## Escopo honesto: o que as ofertas NÃO carregam (ainda)

- **Só células espaciais comuns validadas.** Na `main`, só
  `final-point-found` (B) e `spatial-cell` têm célula guardada. Chave,
  inimigo, armadilha e teleporte **não** viram ofertas com célula
  nesta fase: na `main` a chave e a porta são células secretas
  (`_secret_cells()` = alvos dos objetivos) e os demais relatos não
  passam célula ao classificador — a localização validada desses
  elementos é o trabalho do worktree do re-run (não portado; pertence
  à Fase 2, que liga os leitores coletivos ao sensor tipado).
  `trap-found` sequer existe na `main` (criá-lo mexeria na tabela de
  pontuação — proibido aqui). As ofertas carregam a célula e a
  proveniência; o TIPO do marco (o que há na célula) ainda não chega
  ao sensor — isso é a Fase 2.
- **B nunca entra no chat.** B continua sendo compartilhado pela
  semeadura (`_seed_validated_final_point`, a cada 25 ticks em vida e
  no nascimento), após validação por duas fontes. Nenhuma pista sobre B
  antes da descoberta legítima: verificado por teste.
- **A célula aceita é registrada como uma entrada do mapa** (o mesmo
  comportamento do fluxo legado de area-discovery): `add_known((x, y),
  ORIGIN_CHAT)`. A granularidade semântica vs. minicélula desse registro
  é pré-existente e não foi alterada aqui.
- **Sem teto de ofertas pendentes** (como o fluxo legado): no 12×12 o
  máximo é 144 registros; observado no smoke: 33 entregues, nenhuma
  explosão. Se um cenário maior validar milhares de células, um teto
  com descarte das mais antigas pode ser necessário — registrado como
  aberto, não implementado.

## Provas

### Testes novos — `tests/test_chat_vivos_fase1.py` — 13/13

- Leitor: oferta validada carrega célula + primeiro descobridor; nada
  antes da segunda fonte; leitor exige capability do avaliador; B
  validado nunca vira oferta (e `validated_final_point` continua
  devolvendo a célula).
- Ponta a ponta com movimento real: dois episódios andam juntos para o
  leste pelo `step()` (relato natural de descoberta); um terceiro, vivo
  e sem nunca ter visitado a célula, recebe a oferta no `observe()`,
  o cérebro a vê nas features de chat, aceita pelo caminho real da
  decisão (`_resolve_spatial_chat_choice(1.0)`), incorpora ao mapa com
  origem `"chat"` e registra `accepted_from_chat` com o remetente; a
  oferta aceita não volta no puxão seguinte.
- Sem oferta antes da validação; recém-nascido continua semeando B
  (origem `"memory"`).
- Fiação: factory sem memória mantém o chat desligado (opt-in
  preservado); com memória, todos os membros ligados + metadados;
  coordenador religa a cada geração; chat semântico flui em vida
  (experience-note de A chega a B no `observe()`).
- Regressão permanente (gaps 2 e 3 da auditoria, §7): aceite sem
  `individual_memory` (mapa com origem `"chat"`, nenhum registro
  `accepted_from_chat` por desenho); aceite via `decide()` cerebral
  real da factory; recém-nascido puxa e utiliza o conhecimento
  coletivo em vida sem herança do reprodutor (ver "Decisão de desenho"
  abaixo).

### Smoke — `docs/experiments/chat-vivos-fase1/smoke_chat_vivos.py` — PASS (todos os critérios)

População real (factory + coordenador, cérebros aleatórios, sem
cérebro scriptado), fase de referência, 1 geração × 4 indivíduos,
seed 7, vida 200, com `individual_memory` ligada via
`PopulationMemoryManager` (padrão do exemplo):

| medida | valor |
|---|---|
| ofertas espaciais validadas | 15 |
| membros que receberam ofertas | 4/4 |
| ofertas entregues a vivos | 33 |
| células com origem "chat" no mapa (aceites) | 17 |
| ofertas ignoradas pelo cérebro | 16 |
| registros `accepted_from_chat` | 17 |
| mensagens semânticas recebidas em vida | 62 |
| B validado | não (ninguém chegou a B em 1 geração curta — esperado) |

Uma primeira rodada maior (2 gerações × 6 indivíduos, vida 400) foi
interrompida pelo limite de 600 s da VM lenta, mas seus artefatos já
provavam o canal: 17 ofertas validadas, 485 mensagens semânticas e
**24 registros `accepted_from_chat`** nas 6 memórias individuais.

### Suíte completa

Não concluída nesta janela da VM (disco lento: 2,5 GB de escrita
SQLite no subconjunto; a suíte completa não cabe no tempo restante).
Resultado parcial registrado (log em `~/tmp-nlg/full-suite.log`):
1.387 testes executados, **1 falha** em
`test_f317_no_migration_mechanism_exists` (posição 1309/2995) e 1
skip — todo o resto passou. A falha era **regressão minha**: o smoke
estava em `scripts/smoke_chat_vivos.py` e o teste F3.17 proíbe a
string `world_knowledge` em qualquer script de `scripts/` (guarda
anti-migração). Causa raiz: localização do arquivo, não o mecanismo
de chat. Correção: smoke movido para
`docs/experiments/chat-vivos-fase1/smoke_chat_vivos.py`; o arquivo
`test_f317_migration_contamination.py` re-rodado fica **7 passed,
1 skipped**. Para fechar o critério, re-rodar a suíte completa com:
`TMPDIR=~/tmp-nlg PYTHONPATH=src pytest tests/ -q -p no:cacheprovider`
(baseline da `main` `a9cd7cc3`: 2.984 passed, 1 skipped, 0 falhas;
nesta branch: 2.995 testes coletados = 2.985 + 10 novos).
Subconjuntos já verdes: `test_collective_chat`,
`test_individual_map`, `test_collective_flags`,
`test_collective_discovery_two_source_validation`,
`test_progress_feedback`, `test_musa_interface_contracts` (60 passed);
`test_fase_e_mundo_interacoes`, `test_fase_g_validacao_integrada`,
`test_fase_d_memoria_coletiva_heranca`,
`test_integration_consolidation`, `test_fase_b_pontuacao_selecao`
(**97 passed em 31 min**, 0 falhas);
`test_fase_a_fundacao_integridade` + `test_fase_b_pontuacao_selecao`
(44 passed, 0 falhas); `test_f317_migration_contamination`
(7 passed, 1 skipped); `test_chat_vivos_fase1` (10 passed).

## Commits (branch `fix/chat-vivos-2026-12-10`)

- `bd5cac79` feat(chat-vivos): leitor de ofertas de mapa validadas na
  memória coletiva
- `20d952f9` feat(chat-vivos): produtor de ofertas de mapa + puxão
  pelos vivos
- `e4ca7923` feat(chat-vivos): ligar WorldKnowledgeMemory no caminho
  do runner
- `87f11cb9` test(chat-vivos): integração ponta a ponta da Fase 1
  (10 testes)
- (smoke + este relatório: commits seguintes)

## Aberto para a validação da Fase 1

1. Rodar a suíte completa e registrar o resultado aqui. — FECHADO pela
   auditoria (`AUDITORIA-FASE1.md` §6): **2.994 passed, 1 skipped,
   0 falhas** em 1h26, log `~/tmp-nlg/full-suite-audit.log`. **FECHADO
   DE NOVO com os 3 testes de regressão permanentes (decisão de
   Alexandre, 2026-12-10, antes de qualquer Fase 2): 2.997 passed,
   1 skipped, 68 subtests passed, 0 falhas, em 5.763,15 s (1:36:03),
   EXIT=0, log `~/tmp-nlg/full-suite-fase1-final.log`** (2.998 testes
   coletados = 2.995 da auditoria + 3 novos, exatamente como esperado).
   Incidente: a primeira tentativa desta rodada foi morta por SIGTERM
   do runtime aos ~45 min, em ~66% e sem nenhuma falha visível até
   ali; o log parcial foi preservado em
   `~/tmp-nlg/full-suite-fase1-final.tentativa1-morta-66pct.log` e a
   rodada foi relançada do zero. **Nenhuma regressão: Fase 1 validada
   no conjunto inteiro.**
2. Decidir se a factory/coordenador devem ligar `individual_memory`
   (para o `accepted_from_chat` existir em runs do runner sem o
   padrão do exemplo) — hoje só o smoke e o exemplo ligam; o script
   do re-run 12×12 não liga.
3. Fase 2 (não iniciada): leitores coletivos → marcos tipados no mapa
   (chave/inimigo/armadilha/teleporte), com a decisão de segredo da
   chave já tomada no re-run mas ainda fora da `main`.

## Decisão de desenho — transmissão do conhecimento (Alexandre, 2026-12-10)

- O conhecimento validado **permanece na memória coletiva**.
- Os indivíduos **vivos** podem recebê-lo pelo chat (ofertas validadas).
- Os **recém-nascidos** recebem acesso ao conhecimento coletivo herdado
  — via memória coletiva, não por cópia de cada aceite individual.
- A **aceitação individual, isoladamente, NÃO transforma uma informação
  em verdade coletiva**: aceitar não cria nem promove registro validado.
  Isso evita duplicação e propagação de conhecimento não validado.
- Consequência: o reprodutor **NÃO precisa herdar cada célula aceita
  via chat**. A transmissão se preserva pela memória coletiva, DESDE QUE
  o novo indivíduo consiga efetivamente consultar e utilizar esse
  conhecimento — **provado** pelo teste
  `test_newborn_pulls_validated_collective_knowledge_in_life`: o
  recém-nascido (sem visitas próprias, sem herança do reprodutor) puxa
  a oferta no `observe()`, aceita, usa (origem `"chat"`) e consulta
  (`query_world_cell_knowledge` → `known_to_individual`), enquanto as
  ofertas validadas permanecem exatamente as mesmas antes e depois do
  aceite.
- `individual_memory` continua desligada por padrão: ela não é
  necessária para receber/interpretar/utilizar o chat em vida (provado
  por `test_live_acceptance_without_individual_memory`); só é necessária
  para o registro auditável/persistido do aceite.
