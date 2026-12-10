# FRENTE 2 — Evidência de implementação: F3.17 (`allow_legacy_namespace_adoption`)

Investigação somente leitura. Worktree: `~/workspace/nlg-f3-17-worktree`,
HEAD verificado `9b8b96d7ce4b4705b860fdf2b87812d4e9cc023d`
(branch `fix/forense-12x12-implementacao-2026-12-09`, base main `04fd932d`).
Nada foi alterado no worktree (`git status --short` vazio ao fim da investigação).
Data: 2026-12-09.

Referências antigas confirmadas deslocadas: `core_service.py:971` (citado no
briefing) é hoje `core_service.py:984`; `world_knowledge.py:222–230` continua
válido — a guarda está em `world_knowledge.py:222` e o `INSERT` do carimbo em
`world_knowledge.py:227–231`.

## 1. Onde o flag é definido / valor padrão

Único ponto de definição do parâmetro, com padrão `False`:

`src/neural_link_game/memory/world_knowledge.py:130` (`WorldKnowledgeMemory.__init__`):

```python
def __init__(
    self, database_path: str | Path, *,
    chat_database_path: str | Path | None = None,
    persistent_connection: bool = True,
    synchronous: str | None = None,
    experiment_id: str | None = None,
    allow_legacy_namespace_adoption: bool = False,
) -> None:
```

Não existe nenhuma outra definição do flag em `src/` nem em `lab/` — o grep
por `allow_legacy_namespace_adoption` em todo o repo devolve ocorrências só
em `src/neural_link_game/memory/world_knowledge.py`,
`src/neural_link_game/service/core_service.py` e em testes (ver §2).
Não há variável de ambiente, configuração, nem outro parâmetro com o mesmo
efeito. (Existem flags *distintas* com nome parecido — `allow_legacy`
em `experience_repository.py:210`, `generation_checkpoint_repository.py:30`,
`individual_repository.py:23` e `allow_legacy_interface` em
`domain/individual.py:145` — que NÃO são este flag e não são lidas nem
escritas por `WorldKnowledgeMemory`.)

Validação do valor no construtor, `world_knowledge.py:134–136`:

```python
if type(allow_legacy_namespace_adoption) is not bool:
    raise ValueError("allow_legacy_namespace_adoption deve ser booleano.")
if allow_legacy_namespace_adoption and experiment_id is None:
    raise ValueError(
        "A adoção de namespace legado exige experiment_id explícito."
    )
```

Guarda adicional de contexto único, `world_knowledge.py:156–162`:

```python
if (
    allow_legacy_namespace_adoption
    and self.chat_database_path != self.database_path
):
    raise ValueError(
        "A adoção de namespace legado exige um único arquivo para conhecimento e chat."
    )
```

O flag é guardado como atributo de instância em `world_knowledge.py:163`:

```python
self.allow_legacy_namespace_adoption = allow_legacy_namespace_adoption
```

## 2. Todos os pontos que LEEM o flag

Grep completo (`grep -rn "allow_legacy_namespace_adoption"` no repo, HEAD
`9b8b96d7`):

| Ocorrência | Papel |
|---|---|
| `src/neural_link_game/memory/world_knowledge.py:130` | definição, padrão `False` |
| `src/neural_link_game/memory/world_knowledge.py:134–136` | validação (bool + exige `experiment_id`) |
| `src/neural_link_game/memory/world_knowledge.py:157` | guarda de arquivo único |
| `src/neural_link_game/memory/world_knowledge.py:163` | armazenamento em `self` |
| `src/neural_link_game/memory/world_knowledge.py:222` | **única leitura de decisão** (ver abaixo) |
| `src/neural_link_game/service/core_service.py:984` | único ponto de produção que passa `True` |
| `tests/test_fase_g_validacao_integrada.py:1068, 1094, 1109` | teste PINNED da F3.17 (ver §5) |
| `tests/test_world_knowledge_round.py:327, 349, 356` | testes da regra de adoção |

**Não há mais nenhum leitor do flag em `src/` ou `lab/`.** Em particular,
nenhum outro repositório/serviço o lê: a decisão de aceitar ou recusar um
banco legado sem carimbo existe num único `if`, em
`world_knowledge.py:222`, dentro de `_ensure_experiment_namespace`:

```python
if has_history and not self.allow_legacy_namespace_adoption:
    raise ValueError(
        "Banco legado com histórico não pode receber experiment_id "
        "retroativamente; use um banco isolado."
    )
```

## 3. Quem LIGA o flag e quem o consome

### Quem liga (único ponto de produção)

`src/neural_link_game/service/core_service.py:981–985`, dentro de
`CoreService._new_session` (definição em `:974`):

```python
world_knowledge = WorldKnowledgeMemory(
    run_root / "world-knowledge.sqlite3",
    experiment_id=experiment_id,
    allow_legacy_namespace_adoption=True,
)
```

O valor `True` é **hard-coded** — não vem de parâmetro de `CoreService`,
de `params`, de manifesto, de variável de ambiente ou de qualquer opção
do chamador. Não há como desligá-lo pelo fluxo gerenciado: todo
`_Session` criado pelo `CoreService` nasce com o bypass ligado.

Origem: commit `c85e087d` ("Bind managed world knowledge to experiment
namespace", 2026-12-08), que introduziu o flag E já o ligou no
`CoreService` na mesma mudança — o diff desse commit mostra a troca de
`WorldKnowledgeMemory(run_root / "world-knowledge.sqlite3")` pela forma
com `experiment_id=experiment_id, allow_legacy_namespace_adoption=True`.
Ou seja: a regra de namespace e a sua dispensa nasceram juntas, e a
dispensa nunca foi opt-in por chamada.

### Quem consome

Só `WorldKnowledgeMemory._ensure_experiment_namespace`
(`world_knowledge.py:199–245`), chamado no fim do `__init__`
(`:192–195`):

```python
self._initialize()
if self.chat_database_path != self.database_path:
    self._initialize_chat_database()
self._ensure_experiment_namespace("main")
if self.chat_database_path != self.database_path:
    self._ensure_experiment_namespace("chat")
```

No fluxo gerenciado o `CoreService` não passa `chat_database_path`, logo
`chat_database_path == database_path` e só há a chamada `"main"`.

### Chamadores de `_new_session` (o ponto de ligação)

`grep -n "_new_session(" src/neural_link_game/service/core_service.py`
devolve exactamente dois chamadores:

- `:614` — `_experiments_create` (criação de experimento);
- `:909` — `_experiments_resume` (retomada de experimento persistido).

Ambos passam por `_new_session` e, portanto, ambos herdam o
`allow_legacy_namespace_adoption=True` incondicional.

## 4. Fluxo gerenciado vs fluxo direto

### Fluxo gerenciado (CoreService) — o bypass acontece aqui

`_experiments_create` (`core_service.py:586–618`) e `_experiments_resume`
(`core_service.py:851–914`) chamam `_new_session` (`:974–1001`), que
constrói o `WorldKnowledgeMemory` em
`runs/<experiment_id>/world-knowledge.sqlite3` **sempre** com
`allow_legacy_namespace_adoption=True` (`:984`). Não existe parâmetro,
opção ou ramo que desligue o flag neste fluxo.

### Fluxo direto (fora do CoreService) — a regra vale

O fluxo direto constrói `WorldKnowledgeMemory` sem passar o flag, logo
com o padrão `False`, e a guarda de `:222` recusa o banco legado com
histórico. Evidência:

`src/neural_link_game/examples/run_a_to_b_population.py:589–593`:

```python
world_knowledge = WorldKnowledgeMemory(
    args.memory_dir / "world-knowledge.sqlite3",
    chat_database_path=population_memory.chat_path,
    experiment_id=experiment_id,
)
```

Sem `allow_legacy_namespace_adoption` — e note-se que este fluxo usa
`chat_database_path` distinto, o que por si só inviabilizaria a adoção
(guarda de `world_knowledge.py:156–162`). Além disso, o fluxo direto
recusa reutilizar diretório com dados: `:577–580`

```python
if _memory_dir_has_data(args.memory_dir):
    memory_lock.close()
    parser.error(f"Diretório de memória não está vazio; não será reutilizado: {args.memory_dir}")
```

`src/neural_link_game/lab/storage_benchmark.py:52` também constrói sem o
flag (`WorldKnowledgeMemory(workdir / "world.sqlite3", **options)` com
`options` só com `persistent_connection`/`synchronous`, `:40–43`).

### Contraste dentro do próprio CoreService

O bypass vale **só** para `WorldKnowledgeMemory`. Os outros repositórios
construídos no mesmo fluxo gerenciado NÃO recebem o escape equivalente
(`_build_coordinator`, `core_service.py:944–973`):

- `FileGenerationCheckpointRepository(run_root, experiment_id=experiment_id)` (`:956–958`) — sem `allow_legacy` (padrão `False`, `generation_checkpoint_repository.py:30`);
- `EpisodeMemoryRepository(run_root / "episode-memory.sqlite3", experiment_id=experiment_id)` (`:959–961`) — sem `allow_legacy` (padrão `False`, `experience_repository.py:210`);
- `CollectiveMemory(run_root / "collective.sqlite3", experiment_id=experiment_id)` (`:966–968`) — não tem sequer o parâmetro.

Isto é confirmado pelo teste PINNED, que regista: "só para
`WorldKnowledgeMemory` — a `CollectiveMemory` não tem o flag"
(`tests/test_fase_g_validacao_integrada.py:1078–1079`).

## 5. Passo a passo: banco legado sem carimbo é adotado

Condição de entrada: ficheiro `runs/<novo-id>/world-knowledge.sqlite3`
já existe, **sem** `experiment_id` em `world_knowledge_metadata`, mas
**com** histórico em pelo menos uma de `cell_observations`,
`collective_messages`, `world_knowledge_operations`. ("Sem carimbo" =
`SELECT value FROM world_knowledge_metadata WHERE key='experiment_id'`
devolve nenhuma linha; "com histórico" = `SELECT 1 FROM <tabela> LIMIT 1`
devolve uma linha.)

Sequência exacta, no fluxo gerenciado (`CoreService._experiments_create`
ou `_experiments_resume` → `_new_session` → `WorldKnowledgeMemory(...)`
com `allow_legacy_namespace_adoption=True`):

1. **`__init__`** (`world_knowledge.py:126–192`): validações passam
   (`True` é bool; `experiment_id` não é `None`); `chat == database`
   (guarda de arquivo único passa); o flag é guardado em `self` (`:163`).
2. **`_initialize()`** (`:192`, definição `:840–902`): executa
   `CREATE TABLE IF NOT EXISTS` para `world_knowledge_metadata`,
   `world_knowledge_operations`, `cell_observations` e
   `collective_messages` — como o banco já existe, as tabelas e **todos
   os dados antigos são preservados intactos**; nada é apagado, copiado
   ou reescrito. Só é garantido `schema_version` em metadata.
3. **`_ensure_experiment_namespace("main")`** (`:195`, definição
   `:199–245`):
   - `:201–205`: lê o `experiment_id` armazenado → `None` (sem carimbo).
   - `:206–210`: como `stored is None` e `self.experiment_id is not None`,
     entra no ramo de adoção.
   - `:211–221`: verifica as três tabelas; `has_history == True`.
   - `:222`: **`if has_history and not self.allow_legacy_namespace_adoption`
     — com o flag `True`, a condição é falsa e o `ValueError` NÃO é
     levantado.** É aqui que o bypass acontece; é o único ponto de
     decisão (§2). Sem o flag, o erro seria:
     `"Banco legado com histórico não pode receber experiment_id
     retroativamente; use um banco isolado."`
   - `:227–231`: **o único write da adoção** — insere o carimbo do novo
     experimento:

     ```python
     connection.execute(
         "INSERT INTO world_knowledge_metadata(key,value) VALUES('experiment_id',?) "
         "ON CONFLICT(key) DO NOTHING",
         (self.experiment_id,),
     )
     ```

     Isto é um `INSERT` de **uma única linha de metadata**; nenhuma linha
     de `cell_observations`, `collective_messages` ou
     `world_knowledge_operations` é tocada, re-etiquetada, copiada ou
     redigida.
   - `:232–245`: re-lê o carimbo e confirma que é igual ao `experiment_id`
     pedido; caso contrário levanta `ValueError`.
4. **O que passa a ser legível:** todo o histórico antigo, tal como estava,
   passa a ser servido como conhecimento do novo experimento, sem
   qualquer distinção de origem — porque as leituras (`get_cell_knowledge`,
   `read_messages`, etc.) filtram por `map_id`/célula, não por
   `experiment_id` nas tabelas de dados. Prova executada pelo teste
   PINNED (`tests/test_fase_g_validacao_integrada.py:1062–1114`):
   um banco legado com uma observação de célula (`mapa-1`, célula
   `(3,4)`, `color=green`, `individual_id=agente-antigo`,
   `episode_id=ep-antigo`) é re-carimbado como `exp-novo` e depois
   `adopted.get_cell_knowledge(map_id="mapa-1", cell_x=3, cell_y=4)`
   devolve `color=green` com `individual_id=agente-antigo` e
   `episode_id=ep-antigo` (`:1093–1101`). O teste de unidade
   (`tests/test_world_knowledge_round.py:320–341`) prova o mesmo para o
   chat: após a adoção, `read_messages` devolve a mensagem legada
   (`payload={"finding": "kept"}`) e `SELECT COUNT(*) FROM
   collective_messages` continua `1` — a mensagem não foi duplicada nem
   apagada, só passou a pertencer ao novo namespace. O carimbo fica
   persistido: `SELECT value ... WHERE key='experiment_id'` devolve
   `("exp-a",)` (`test_world_knowledge_round.py:335–341`).
5. **Verificação, aviso ou registo no caminho: nenhum.**
   - `grep -rn "import logging|getLogger"` em `world_knowledge.py`,
     `core_service.py` e `lab/legacy_redaction.py` devolve **nada**
     (exit 1) — não há qualquer log neste caminho, nem no
     `_ensure_experiment_namespace` nem no `_new_session`.
   - Não há verificação de proveniência/conteúdo: o código só testa
     *existência* de histórico (`SELECT 1 ... LIMIT 1`), nunca o seu
     conteúdo, autor, geração ou mapa; não há quarentena, cópia de
     segurança, marca de adoção em metadata (só o `experiment_id` novo),
     nem distinção posterior entre linhas legadas e linhas novas.
   - A adoção é irreversível no próprio ficheiro: depois do `INSERT`,
     o banco fica indistinguível de um banco criado nativamente pelo
     novo experimento.

### Limites do bypass (também fixados em teste)

- Banco **já carimbado com outro experimento** é recusado mesmo COM o
  flag: `_ensure_experiment_namespace` `:206–210` levanta
  `"Banco de conhecimento já pertence a outro experimento; não é
  permitido reutilizá-lo sem o namespace correto."` — provado em
  `tests/test_fase_g_validacao_integrada.py:1103–1113` e em
  `tests/test_world_knowledge_round.py:343–344` (segundo carimbo
  `exp-b` recusado).
- Adoção exige `experiment_id` explícito (`:136`) e arquivo único
  (`:156–162`) — provado em
  `tests/test_world_knowledge_round.py:346–359`.

## 6. Migração não destrutiva já implementada — relação com o flag

### `lab/legacy_redaction.py` (módulo 38) — existe, mas NÃO se relaciona com o flag

`src/neural_link_game/lab/legacy_redaction.py` (funções
`redact_legacy_episode_files`, `:76`, e `redact_legacy_experiments_root`,
`:208`) é uma ferramenta de **operador**, manual, para ficheiros de
episódio JSON (`<exp>/episodes/*.json`, esquema v1 pré-módulo 16):

1. calcula o sha256 do original;
2. move o original para `<episodes>/_legacy_restricted/<nome>.json`
   (dir `0o700`, ficheiro `0o600`), verificando o hash após a mudança;
3. escreve no caminho original a visão redigida canónica
   (`recording.redacted_episode_document`, com a marca
   `redaction`/`legacy_unredacted`);
4. regista tudo no manifesto `_legacy_restricted/_redaction_manifest.json`.

Relação com o flag F3.17: **nenhuma, em código**.

- Não importa, não lê e não escreve `allow_legacy_namespace_adoption`,
  nem toca em `WorldKnowledgeMemory` ou em `world-knowledge.sqlite3`
  (grep por `legacy_redaction`/`WorldKnowledge` no ficheiro: zero
  referências; o ficheiro só importa `redacted_episode_document` de
  `engine.recording`).
- Âmbito disjunto: trata de **ficheiros de episódio JSON com o segredo
  (B) em claro no disco** (sonda do módulo 38), enquanto o flag trata
  de **bancos SQLite de conhecimento do mundo sem `experiment_id`**.
- Não é chamada por nenhum caminho de produção: o único uso documentado
  é o operador importar a função manualmente (docstring `:38–42`); não
  há chamada em `core_service.py`, `world_knowledge.py` ou qualquer
  outro módulo de `src/` (grep por `redact_legacy_episode_files` fora
  do próprio ficheiro e dos testes devolve só a definição e o
  `redact_legacy_experiments_root` interno).
- Não é um caminho de migração para o caso F3.17: não re-carimba bancos,
  não isola histórico por experimento e não é executada antes/durante a
  adoção — a adoção do §5 acontece sem ela.

### Outros mecanismos de migração verificados (nenhum cobre a F3.17)

- `src/neural_link_game/distribution/update.py` + `persistence/migrations.py`
  (`ProjectUpdateManager`, comando `migrate` em `__main__.py:29–32, 209–214`):
  migram **documentos** de projeto (versões de esquema de ficheiros),
  sem sobrescrever originais; não tocam em `world-knowledge.sqlite3`
  nem no flag.
- Os repositórios com `allow_legacy` (`experience_repository.py:210`,
  `generation_checkpoint_repository.py:30`, `individual_repository.py:23`)
  são escapes de **leitura explícita** de registos legados, com padrão
  `False`, e o `CoreService` não os liga (`_build_coordinator`,
  `core_service.py:944–973` — ver §4). São o padrão oposto ao do flag
  F3.17: o escape existe mas a produção não o activa por defeito.

### Conclusão do §6

Não existe nenhum caminho de migração não destrutiva implementado para o
caso da F3.17 (banco `world-knowledge.sqlite3` legado sem carimbo). O
único mecanismo existente é a própria adoção via flag — que é destrutiva
no sentido lógico (o histórico passa a pertencer ao novo experimento sem
registo da origem), embora não apague bytes — e a única ferramenta de
migração não destrutiva existente (`lab/legacy_redaction.py`) cobre outro
artefacto (ficheiros de episódio JSON) e não é invocada por nenhum fluxo.

## Resumo executivo (para o dossiê)

1. O flag só existe em `WorldKnowledgeMemory.__init__`
   (`world_knowledge.py:130`, padrão `False`); a única leitura de decisão
   é `world_knowledge.py:222` (`if has_history and not
   self.allow_legacy_namespace_adoption: raise ...`).
2. O único ponto de produção que o liga é `CoreService._new_session`
   (`core_service.py:984`, `allow_legacy_namespace_adoption=True`
   hard-coded), chamado por `_experiments_create` (`:614`) e
   `_experiments_resume` (`:909`) — ou seja, **todo o fluxo gerenciado**
   nasce com o bypass ligado, sem opção de desligar.
3. O fluxo direto (ex.: `examples/run_a_to_b_population.py:589–593`)
   não passa o flag (padrão `False`) e ainda recusa diretórios com dados
   (`:577–580`); nele a regra de namespace vale.
4. A adoção re-carimba com **um único `INSERT` em
   `world_knowledge_metadata`** (`world_knowledge.py:227–231`); nenhuma
   linha de dados é tocada. Todo o histórico antigo
   (`cell_observations`, `collective_messages`,
   `world_knowledge_operations`) passa a ser legível como do novo
   experimento — provado pelos testes PINNED
   (`test_fase_g_validacao_integrada.py:1062–1114`,
   `test_world_knowledge_round.py:320–344`).
5. Não há log, aviso, verificação de conteúdo, quarentena ou marca de
   origem nesse caminho (zero ocorrências de `logging`/`getLogger` nos
   três ficheiros relevantes).
6. `lab/legacy_redaction.py` (módulo 38) existe mas é ortogonal: migra
   ficheiros de episódio JSON, não bancos SQLite, não é chamada por
   nenhum fluxo e não se relaciona com o flag. Não há migração não
   destrutiva para o caso F3.17.
7. Fechar a F3.17, como o próprio teste PINNED regista
   (`test_fase_g_validacao_integrada.py:1078–1082`), é remover o flag do
   `CoreService` (ou documentá-lo como migração explícita com teste de
   contaminação) e inverter as asserções COM FLAG.
