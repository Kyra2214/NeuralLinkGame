# Módulo 16 — EpisodeRecorder: gravação de episódios sem expor B

**Data:** 2026-12-08
**Branch de trabalho:** `fix/musa-comparative-findings-2026-12-08`
**Base:** módulos 01–15 (branch da Musa em `45b8ae06`)
**Commit correspondente:** `a4cc42b7f0ddf07e49e2544e63e397a410558daf` (push único final, módulo 16, 2026-12-08)

## Problema original

O `EpisodeRecorder` assinava `"*"` com todas as classes e guardava
`event.to_dict()` completo no arquivo de auditoria. Um evento declarado
PUBLIC com `goal_distance` ou a célula de B no payload ia inteiro para
o JSON do episódio — e de lá para o SQLite da memória episódica
(`record_json`), para os arquivos do experimento
(`experiments/<exp>/episodes/<id>.json`) e para o HTML do observatório
espacial, que renderiza o payload de cada evento na linha do tempo da
vida. O arquivo de auditoria era o último caminho persistido com o
segredo em claro: os módulos 13/14/15 tinham fechado o journal, a
mensagem de erro e a fila de retry do EventBus, mas a gravação do
episódio continuava guardando envelopes completos — caminho aberto
documentado como limitação nos relatórios dos módulos 06 (§ Limitações,
item 3) e 13 (§ Limitações, item 4).

## Causa técnica

Revalidado linha por linha em `src/neural_link_game/engine/recording.py`
(antes deste módulo) e empiricamente com sonda (valores 137/211/307):

1. **Assinatura total** (linha 51): `attach()` faz
   `event_bus.subscribe("*", self._record_event,
   allowed_access=frozenset(AccessClass))` — o recorder é o único
   assinante `"*"` com **todas** as classes. O outro assinante `"*"` é o
   coletor do `LiveRunService` (`service/live_run.py:147`), que assina
   só `{PUBLIC, INDIVIDUAL, RESTRICTED}` (visão do operador ao vivo,
   em memória, sem persistência) — não é caminho de gravação.
2. **Persistência do envelope completo** (linhas 186–189): `_record_event`
   appendava `event.to_dict()` — payload e consequence integrais, sem
   filtro, sem redação, sem distinguir classe declarada de classe de
   conteúdo. Um evento PUBLIC declarado com `goal_distance 307` no
   payload era gravado inteiro.
3. **Escritores do arquivo**: `EpisodeRecorder.to_json()` →
   `encode_document("episode_record", SCHEMA_VERSION, ...)` →
   `EpisodeRunner.result()` (`engine/episode.py:2888`, `record_json`) →
   `ExperimentRepository.record_generation`
   (`lab/repository.py:84-89`, arquivo
   `experiments/<exp>/episodes/<episode_id>.json`) e
   `EpisodeMemoryRepository.save_episode` (SQLite, `record_json`). O
   mesmo `to_dict()` alimenta `EpisodeResult.events` e, via
   `record_generation`, as `discoveries` dos documentos de geração
   (`lab/repository.py:93-127`).
4. **Leitores do arquivo**: `lab/replay.py` (só metadados e ações);
   `lab/observability.py` (`replay_spec`/`run_replay`, só metadados e
   ações); `lab/dashboard.py:66` (`inspect`, devolve o payload ao
   operador); `lab/repository.py` (`read_episode`, `export_episode_json`,
   `export(include_raw_episodes)`); `persistence/experience_repository.py`
   (importação/exportação do `record_json`); e
   `examples/render_spatial_map.py::load_life_history` — o único que
   **publica** o conteúdo: renderiza `event.payload` de cada evento no
   HTML do observatório ("Histórico integral das vidas"). Nenhum deles
   redigia ou marcava nada: um arquivo antigo sem redação era lido em
   claro por todos.
5. **Sem logging do recorder**: verificado — `recording.py` não tem
   nenhuma chamada de log; o caminho do arquivo
   (`experiments/<experiment_id>/episodes/<episode_id>.json`) incorpora
   só experiment/episode ids, sem conteúdo de B (identificadores em
   geral são tema do módulo 19; nada de novo encontrado aqui).

Verificado e JÁ SEGURO (não precisou de correção, só de prova):

- **Observações gravadas** (`record_observation`, `episode.py:893`):
  o vetor é a observação do próprio indivíduo — sensores (sensores de
  objetivo são proibidos na construção: `goal_vector` e proximidade de
  goal levantam `ValueError` em `domain/sensors.py:670-679`), decisão
  do chat, mapa individual (semeado filtrado, módulo 11), contexto de
  oferta (pula a célula secreta, módulo 08) e flag de publicação. Não
  há bloco derivado de B; os valores são floats opacos do indivíduo,
  necessários à auditoria do replay.
- **Trajetória e estados** (`record_position`, `record_individual_states`):
  posições próprias do indivíduo e snapshot (posição, sensores,
  saúde, inventário, contratos — sem mapa nem memória). É dado do
  próprio indivíduo, necessário à verificação do replay
  (`trajectory_matches`) e ao mapa espacial — não é B, e o arquivo
  nunca é entregue a agentes. Residual: a trajetória de um episódio
  vitorioso permite inferir a vizinhança de B — o mesmo que o mapa
  espacial já plota para o operador (ver Limitações, item 5).
- **Metadados do registro** (`individual_diagnostics`,
  `planning_summary`): contagens (`visited_cells` é um inteiro, não
  células) e resumo do planejador "sem coordenadas ocultas"
  (`engine/individual_planning.py:224-235`).
- **`discovery_id` continua em claro — por desenho, não por descuido**:
  o payload projetado de `discovery.new` é
  `{individual_id, discovery_id "spatial-cell:{x}:{y}", context_id,
  globally_validated}` e classifica como PUBLIC pela política do módulo
  01 — o `discovery_id` é identidade da descoberta, não conteúdo
  (módulos 06/11), e o módulo 04 garante que a célula-objetivo nunca
  vira descoberta (visita não registrada, descoberta suprimida). O
  arquivo continua listando as células públicas visitadas — o mesmo que
  o mapa espacial plota. Mudar o classificador aqui recusaria as
  descobertas ao coletor ao vivo (o reparo do módulo 11) e está fora do
  escopo; fica registrado como fronteira verificada.

## Solução implementada

### Política de registro adotada

**Redação por metade no arquivo único — sem arquivo separado restrito.**
Decisão e justificativa: um segundo arquivo (só eventos secretos, com
acesso restrito) exigiria impor a separação em cada leitor (replay,
repositório, importação, observatório, exportação) e no sistema de
arquivos — o recorder não tem nenhum mecanismo de ACL e os arquivos
são copiados por `_write_json`/SQLite sem controle de acesso. A
precedente dos módulos 13/15 já resolveu o mesmo problema no journal
com redação por metade no mesmo artefato, e a redação preserva tudo o
que a auditoria precisa (correlação) sem criar um segundo canal para
guardar. O arquivo continua único, no mesmo lugar, no mesmo formato —
só sem o conteúdo secreto.

| Dado | Tratamento | Justificativa |
|---|---|---|
| Envelope/metadados do evento (sequence, tick, nome, experiment/episode_id, actor/target/decision/action_id, classe declarada, provenance) | **Em claro** | Correlação e auditoria; é metadado, não conteúdo (mesma fronteira dos módulos 13/15). Identificadores não são classificados (módulo 19). |
| Metade (payload ou consequence) de conteúdo PUBLIC | **Em claro** | Conteúdo público legítimo continua funcionando (replay, importação, observatório). |
| Metade de conteúdo não-PUBLIC (INDIVIDUAL/RESTRICTED/DEBUG/MISSION_SECRET) | **Redigida**: substituída pelo marcador `{"redacted": True}` | O segredo não viaja no arquivo; o marcador preserva a existência e a posição do evento na linha do tempo. |
| Evento de conteúdo secreto, qualquer que seja a classe declarada | **Redigido** | A fronteira é a classe do CONTEÚDO, não a declarada: PUBLIC declarado com `goal_distance` é gravado redigido; MISSION_SECRET declarado com payload PUBLIC continua em claro. |
| Observações, ações, traces, trajetória, estados, metadados do episódio | **Em claro** | Dado do próprio indivíduo / contagens, sem conteúdo de B (verificado acima); necessário ao replay determinístico. |

### 1. Redação na escrita (versão 2 do esquema)

`EpisodeRecorder.SCHEMA_VERSION` passa a **2**. `_record_event`
persiste `redacted_event(event).to_dict()` — a visão redigida pública
nova em `engine/events.py` (módulo 16), um wrapper fino sobre o
`_redacted_event` que os módulos 13/15 já aplicavam ao journal:
**uma só política, sem segunda classificação**. A assinatura `"*"` com
todas as classes é mantida: o recorder precisa *ver* tudo para auditar
(nome, sequência, tick de eventos secretos inclusive) — o que muda é o
que é *persistido*. `EpisodeResult.events` herda a redação via
`to_dict()`, e as `discoveries` dos documentos de geração passam a
receber os eventos já redigidos (o payload projetado de descoberta é
PUBLIC e continua em claro — ver acima).

### 2. Leitura: legado tratado como restrito e marcado

Novas funções em `engine/recording.py`:

- `redact_recorded_event(event_dict)` — versão em dicionário da mesma
  política (cada metade classificada com `classify_payload`, módulo 01;
  não-PUBLIC vira `{"redacted": True}`). Idempotente: o marcador
  classifica como PUBLIC, então reaplicar não muda nada — um arquivo
  gravado com redação não pode ser "des-redigido" na leitura. Serve
  aos eventos legados, que chegam como dicionários e podem ser parciais
  (não exige envelope completo como `WorldEvent.from_dict`).
- `redacted_episode_document(document)` — visão legível de um documento
  já decodificado. Documentos sem envelope `episode_record` voltam como
  estão (opacos). Para envelopes, redige os eventos e, se a versão for
  diferente de 2 (legado ou ausente), marca o payload com
  `"redaction": {"schema_version", "legacy_unredacted": true,
  "events_redacted_on_read": true}`. O documento armazenado nunca é
  alterado — a marca vive só na visão de leitura.
- `load_episode_record(record_json)` — ponto de leitura canônico:
  decodifica o envelope e devolve o payload pela visão redigida
  (legado: redigido + marcado; v2: idempotente, sem marcador). Levanta
  `ValueError` para JSON inválido, tipo diferente de `episode_record`
  ou payload ausente/inválido.

### 3. Leitores ligados à política

- `lab/repository.py::read_episode` — devolve o documento pela visão
  redigida. Cobre `dashboard.inspect`, `export_episode_json`,
  `export(include_raw_episodes)` e `observability._load_individual_record`
  (que só usam metadados/ações). Documentos sem envelope voltam como
  estão (os acessores de teste pré-envelope continuam byte-fiéis).
- `examples/render_spatial_map.py::load_life_history` — passa a ler via
  `load_episode_record`: o HTML do observatório nunca mais publica o
  segredo de um arquivo antigo. O banco continua aberto somente leitura.
- `lab/replay.py` e `persistence/experience_repository.py` — aceitam
  as versões `{1, 2}`. O replay só usa metadados e ações, que a redação
  não toca; a importação preserva os bytes (append-only, sem reescrever
  história) e a leitura redige os legados.

### 4. Arquivos antigos não são reescritos

Por princípio (o mesmo do módulo 04 para o banco compartilhado):
nenhum arquivo de gravação antigo é apagado ou reescrito. A proteção
vale para gravações novas (redigidas na escrita) e para a leitura
(redigidas e marcadas). Um arquivo legado continua contendo o segredo
em disco — quem o abre direto no editor o vê; quem o lê pelos pontos
de leitura do projeto recebe a visão restrita.

## Arquivos alterados/criados

| Arquivo | Alteração |
|---|---|
| `src/neural_link_game/engine/events.py` | `redacted_event()` pública (wrapper de `_redacted_event`, mesma redação por metade dos módulos 13/15) para a gravação persistir a mesma visão do journal |
| `src/neural_link_game/engine/recording.py` | `SCHEMA_VERSION` 1 → 2; `_record_event` persiste a visão redigida; `redact_recorded_event()`, `redacted_episode_document()`, `load_episode_record()` (leitura restrita + marca de legado); comentário do `attach` atualizado |
| `src/neural_link_game/lab/replay.py` | `supported_schema_versions` `{1}` → `{1, 2}` |
| `src/neural_link_game/persistence/experience_repository.py` | `_EPISODE_RECORD_SCHEMA_VERSIONS` `{1}` → `{1, 2}` (+ comentário) |
| `src/neural_link_game/lab/repository.py` | `read_episode` devolve a visão redigida (`redacted_episode_document`) |
| `src/neural_link_game/examples/render_spatial_map.py` | `load_life_history` lê via `load_episode_record` |
| `tests/test_musa_episode_recorder.py` | **criado** — 18 testes |
| `tests/test_episode_replay.py` | **alterado como mudança intencional** (ver abaixo): versão rejeitada 2 → 3 |
| `tests/test_episode_memory_repository.py` | **alterado como mudança intencional** (ver abaixo): versão rejeitada 2 → 3 |
| `audit-notes/musa-comparative-findings-2026-12-08/module-16-episode-recorder.md` | **criado** — este documento |
| `IMPLEMENTACAO-RESUMO.md` (nesta pasta, fora da branch) | Módulo 16 na tabela de commits/módulos/achados; totais atualizados |
| `RELATORIO-FINAL-AUDITORIA-COMPARATIVA.md` (fora da branch) | Adendo do módulo 16 na reavaliação |

## Mudanças intencionais em testes existentes

Duas, ambas consequência direta da versão 2 passar a ser suportada —
o intento dos testes ("versão não suportada é rejeitada") é preservado,
só o número da versão rejeitada muda:

1. `tests/test_episode_replay.py`,
   `test_unsupported_schema_version_is_rejected`: `schema_version = 2`
   → `3` (a versão 2 agora é aceita pelo replay).
2. `tests/test_episode_memory_repository.py`,
   `test_import_rejects_invalid_internal_episode_envelopes_atomically`
   (parametrização): o caso `schema_version 2` → `3` (a versão 2 agora
   é aceita na importação).

Nenhum outro teste existente precisou de alteração: o teste de envelope
(`test_episode_recorder_persists_the_full_event_envelope`) usa conteúdo
PUBLIC com classe declarada INDIVIDUAL e continua gravado integralmente;
os testes de repositório/observatório usam registros sem envelope ou com
eventos PUBLIC.

## Testes novos

`tests/test_musa_episode_recorder.py` — 18 testes (valores secretos
distintivos 137 / 211 / 307, buscados no JSON gravado e nos dicionários
lidos):

1. Evento PUBLIC declarado com conteúdo secreto gravado: payload
   `{"redacted": True}`; metadados de correlação presentes (sequence,
   tick, nome, experiment/episode_id, classe declarada); nenhum valor
   secreto no `to_json()`.
2. Redação por metade: consequence secreta redigida, payload PUBLIC
   em claro.
3. Evento de conteúdo PUBLIC gravado em claro, com round-trip
   `to_json()` fiel.
4. Evento MISSION_SECRET com conteúdo secreto: redigido.
5. Evento MISSION_SECRET com conteúdo PUBLIC: em claro (a fronteira é
   o conteúdo, não a classe declarada).
6. Evento INDIVIDUAL com conteúdo PUBLIC (forma do teste de envelope):
   em claro, com ids e provenance.
7. `to_dict()` devolve a visão redigida; a visão em `WorldEvent` e a
   visão em dicionário coincidem (uma só política).
8. Redação idempotente (reaplicar não muda nada).
9. Replay a partir de arquivo com redação: episódio real de 6 passos
   com evento secreto publicado no meio — `schema_version` 2, segredo
   ausente do `record_json`, replay reproduz o episódio (timeout, 6
   ticks), segredo ausente do registro produzido pelo replay e do
   `result.events`.
10. Importação de registro redigido: segredo ausente do `record_json`
    importado; evento público intacto.
11. Importação de registro legado (v1, com segredo): aceita (bytes
    preservados, append-only); a leitura via `load_episode_record`
    redige e marca como legado.
12. Leitura de arquivo legado: evento secreto redigido, evento público
    em claro, metadados preservados, marcador
    `legacy_unredacted: True`, segredo ausente do payload lido.
13. Leitura v2: sem marcador de legado; releitura da visão é idêntica
    (não há como "des-redigir").
14. `load_episode_record` rejeita JSON inválido, tipo errado e payload
    inválido (`ValueError`).
15. `redacted_episode_document` ignora documentos sem envelope (opacos).
16. `read_episode` do repositório redige arquivo legado em disco e o
    marca — e o arquivo em disco não é reescrito (continua v1, com o
    segredo nos bytes).
17. `load_life_history` do observatório espacial redige o registro
    legado do SQLite (o HTML não publica o segredo).
18. `SCHEMA_VERSION` do recorder é 2, no `to_json()` e na classe.

## Testes executados

Ambiente: venv `/home/hatch/workspace/nlg-musa-venv/bin/python`,
`PYTHONPATH=src`, na worktree.

```text
PYTHONPATH=src python -m pytest -q tests/test_musa_episode_recorder.py \
    tests/test_event_envelope.py tests/test_episode_replay.py \
    tests/test_episode_memory_repository.py tests/test_experiment_repository.py \
    tests/test_spatial_map_observatory.py tests/test_lab_observability.py
# 198 passed

PYTHONPATH=src python -m pytest -q
# 2516 passed, 33 subtests passed
```

Suíte completa verde: **2.516 passed** (base do módulo 15: 2.498 + 18
novos), 33 subtests, 0 falhas. Também executados: `git diff --check` —
aprovado.

## Limitações restantes

1. **Arquivos legados continuam com o segredo em disco.** É a
   contrapartida intencional de não reescrever história: quem abre o
   JSON ou o SQLite diretamente vê o payload antigo. A proteção vale
   para gravações novas e para a leitura pelos pontos do projeto
   (`load_episode_record`, `read_episode`, `load_life_history`). Uma
   migração que reescrevesse arquivos antigos exigiria decisão
   documentada do usuário — não foi feita aqui.
2. **Acessores brutos fora dos pontos de leitura.** `EpisodeMemoryRepository`
   guarda o `record_json` como bytes (append-only) e
   `ExperimentRepository` escreve o `record_json` via `record_generation`
   sem passar por `read_episode` — o que é correto para a escrita (o
   `record_json` novo já nasce redigido). Quem ler o `record_json`
   direto do SQLite, sem passar por `load_episode_record`, recebe os
   bytes armazenados — para arquivos novos, já redigidos; para legados,
   com o segredo. A regra para consumidores futuros é: renderizar,
   exportar ou compartilhar eventos de um registro exige
   `load_episode_record` (ou `read_episode`).
3. **A gravação em memória (`_events`) guarda a visão redigida, mas o
   barramento vivo continua com o evento inteiro** — fronteira do
   processo, a mesma dos módulos 13–15: quem tem acesso à memória do
   processo vê o payload. O que este módulo garante é que **nenhuma
   superfície persistida** o exponha.
4. **`discovery_id` ("spatial-cell:{x}:{y}") continua em claro** — por
   desenho (ver "Verificado e JÁ SEGURO"): é identidade pública da
   descoberta (módulos 06/11) e a célula-objetivo nunca vira descoberta
   (módulo 04). O arquivo lista células públicas visitadas — o mesmo
   que o mapa espacial plota. Se um dia a política do módulo 01 passar
   a classificar `discovery_id` como coordenada, a gravação herda a
   mudança sem tocar neste módulo (usa o mesmo classificador).
5. **Trajetória vitoriosa permite inferir a vizinhança de B.** É dado
   do próprio indivíduo, necessário ao replay e ao mapa — não é B, e o
   arquivo nunca é entregue a agentes. A inferência exige o operador
   (que define B) e equivale à que o mapa espacial já oferece. Não há
   redação que preserve o replay e remova essa inferência; fica como
   residual explícito.
6. **Identificadores do envelope não são classificados** (limitação já
   registrada nos módulos 10/13): um identificador que codifique B não
   é barrado aqui — a redação cobre payload e consequence, não a
   identidade. O caminho do arquivo incorpora só experiment/episode ids
   (verificado); o tema geral é do módulo 19.
7. **Fronteiras fora do escopo, documentadas como follow-up (não
   corrigidas aqui):** `world.recent_events`
   (`engine/world.py:50–51,135`) devolve WorldEvents inteiros a
   qualquer leitor direto; `dispatch_pending()` (`engine/events.py`)
   devolve os eventos despachados ao chamador — mesma fronteira de
   confiança do `recent_events` (módulo 17). A regressão F3.17 continua
   aberta.
