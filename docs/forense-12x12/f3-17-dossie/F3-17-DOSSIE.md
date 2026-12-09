# DOSSIÊ DE REVISÃO PARA FECHAMENTO DA F3.17

**Regressão:** bypass de adoção retroativa de namespace no `CoreService`
(`allow_legacy_namespace_adoption=True`)
**Repositório:** Kyra2214/NeuralLinkGame
**Base de verificação:** branch `fix/forense-12x12-implementacao-2026-12-09`,
HEAD `9b8b96d7` (base main `04fd932d`), verificada em 2026-12-09
**Natureza deste documento:** investigação e documentação SOMENTE.
Nenhum código foi alterado, nenhuma branch/commit/push/merge foi feito,
a F3.17 NÃO foi corrigida e nenhum teste foi invertido.
**Decisão de encerramento:** pertence ao usuário (Alexandre).
Este dossiê reúne as evidências para que ele a revise.

**Arquivos deste dossiê** (`~/workspace/f3-17-dossie-fechamento-2026-12-09/`):
- `F3-17-DOSSIE.md` — este relatório principal (síntese).
- `evidencia-contrato.md` — Frente 1: contrato e fontes da regra.
- `evidencia-implementacao.md` — Frente 2: caminho real do flag no código.
- `evidencia-testes-reproducao.md` — Frente 3: testes existentes e
  reprodução executada da sonda de revalidação.

**Como ler as referências:** `arquivo:linha` refere-se ao HEAD `9b8b96d7`
salvo indicação contrária. Caminhos de código são relativos à raiz do
repositório; caminhos de dossiê são relativos a
`~/workspace/f3-17-dossie-fechamento-2026-12-09/`.

---

## 0. Resumo executivo

1. **A regra violada:** um banco de memória com histórico e sem marcador
   de experimento **não pode receber `experiment_id` retroativamente**;
   deve-se usar um banco isolado. Texto exato (código):
   "Banco legado com histórico não pode receber experiment_id
   retroativamente; use um banco isolado."
   (`src/neural_link_game/memory/experiment_namespace.py:61-62`,
   `src/neural_link_game/memory/world_knowledge.py:224-225`).
2. **A violação (F3.17):** `src/neural_link_game/service/core_service.py:984`
   liga `allow_legacy_namespace_adoption=True` — literal hard-coded — na
   construção do `WorldKnowledgeMemory` de **todo o fluxo gerenciado**
   (criação e retomada). É o único `=True` em `src/`; o padrão do
   parâmetro é `False` (`world_knowledge.py:130`). Os demais bancos
   (`CollectiveMemory`, `PopulationMemoryManager`,
   `CollectiveExperienceDeposit`) aplicam a regra sem válvula.
3. **O efeito, provado por execução:** um banco legado sem carimbo é
   re-carimbado com um único `INSERT` de metadata
   (`world_knowledge.py:227-231`) e todo o seu histórico
   (`cell_observations`, `collective_messages`,
   `world_knowledge_operations`) passa a ser legível como conhecimento
   do novo experimento, sem marca de origem, sem log e sem verificação
   de proveniência. Reproduzido nesta investigação inclusive pelo fluxo
   gerenciado real (`experiments.create`), caminho que nenhum teste
   commitado cobre.
4. **O que NÃO está provado:** que o histórico adotado efetivamente
   alimente indivíduos e influencie decisões/pontuação do novo
   experimento (não existe teste de contaminação). Legibilidade ≠
   contaminação demonstrada.
5. **Compatibilidade do fecho:** remover o flag do `CoreService` muda
   um único caminho observável — criação/retomada de experimento cujo
   `runs/<exp>/world-knowledge.sqlite3` já exista como banco legado com
   histórico passaria de "adoção silenciosa" a `ValueError`. Experimentos
   novos e bancos já carimbados com o mesmo experimento não são afetados.
   A retomada (`experiments.resume`) com banco legado é o caminho de
   maior risco e o menos coberto por testes.
6. **Recomendação técnica (§6):** o fecho seguro exige (a) remover o
   flag do `CoreService` (ou documentá-lo como migração explícita),
   (b) inverter o teste PINNED e acrescentar um teste do bypass via
   `CoreService`, e (c) um teste de contaminação ou a delimitação
   explícita de que a contaminação não foi demonstrada. O encerramento
   em si é decisão do usuário.

---

## 1. CONTRATO — a regra que a F3.17 viola

### 1.1 A regra, no código

A regra existe como código executável no helper partilhado
`ensure_experiment_namespace()`:

- `src/neural_link_game/memory/experiment_namespace.py:25` (docstring):
  "Persiste o namespace e rejeita divergência ou marcação retroativa
  de histórico."
- Regra 1 — banco já marcado por outro experimento é rejeitado
  (`experiment_namespace.py:38-45`): "Banco de memória já pertence a
  outro experimento; não é permitido reutilizá-lo sem o namespace
  correto."
- Regra 2 — banco legado com histórico NÃO pode receber `experiment_id`
  retroativamente (`experiment_namespace.py:58-63`): **"Banco legado com
  histórico não pode receber experiment_id retroativamente; use um banco
  isolado."** O helper **não tem parâmetro de exceção** — a rejeição é
  incondicional quando há histórico sem marcador. "Histórico", para o
  helper (`experiment_namespace.py:6-17`): tabelas `discoveries`,
  `discovery_evidence`, `validation_history`,
  `discovery_reward_claims`, `archive_cursor`, `archive_operations`,
  `context_aggregates`, `context_aggregate_batches`, `discrete_events`.

A mesma regra, replicada no `WorldKnowledgeMemory`
(`src/neural_link_game/memory/world_knowledge.py:201-242`):

- Docstring de `_ensure_experiment_namespace()` (`:205`): "Impede abrir
  um acervo marcado por outro experimento ou sem identidade."
- Regra 1 (`:207-210`): "Banco de conhecimento já pertence a outro
  experimento; não é permitido reutilizá-lo sem o namespace correto."
- Regra 2 (`:222-226`) — **esta é a guarda que a F3.17 desliga**:

```python
if has_history and not self.allow_legacy_namespace_adoption:
    raise ValueError(
        "Banco legado com histórico não pode receber experiment_id "
        "retroativamente; use um banco isolado."
    )
```

"Histórico" aqui (`:213-221`): linhas em `cell_observations`,
`collective_messages` ou `world_knowledge_operations`.

A regra nos outros bancos — sem nenhuma válvula equivalente:

- `PopulationMemoryManager`
  (`src/neural_link_game/memory/population_memory.py:710-724`): rejeita
  outro experimento e rejeita adoção retroativa com histórico em
  `knowledge_records`, `knowledge_evidence`, `consolidation_batches`
  ou arquivos `individual-*.sqlite3` ("use um diretório isolado").
  **Não existe parâmetro `allow_legacy_namespace_adoption` neste banco.**
- `CollectiveMemory`
  (`src/neural_link_game/memory/collective_memory.py:776`): usa o helper
  partilhado (`import` na linha 22). O seu próprio flag é outro
  (`allow_unscoped`, linhas 155/189-202: "ferramenta de operador /
  teste"), não uma adoção legada. Grep por `allow_legacy` em
  `collective_memory.py`, `experience_deposit.py` e
  `experiment_artifacts.py` retorna vazio.
- `CollectiveExperienceDeposit`
  (`src/neural_link_game/memory/experience_deposit.py:71`): também usa o
  helper partilhado, sem válvula.

**Conclusão:** a regra é aplicada sem exceção em `CollectiveMemory`,
`PopulationMemoryManager`, `CollectiveExperienceDeposit` e no helper
partilhado. Só o `WorldKnowledgeMemory` tem a válvula — e só o
`CoreService` a liga.

### 1.2 A regra, nos documentos

Primeira formulação —
`audit-notes/module-00-05-memory-experiment-isolation.md:7`:

> "Memórias legadas sem namespace continuam suportadas para não alterar
> silenciosamente experimentos históricos. Porém, um banco já marcado
> com `experiment_id` exige a mesma identidade; abrir sem identidade ou
> com outro experimento falha. **Não é permitido anexar uma identidade
> retroativamente a um banco legado que já tenha histórico no heritage
> ou slots individuais.**"

O que a regra exige: (a) cada experimento isolado do seu próprio acervo
(herança, chat coletivo, observações de células, slots individuais);
conhecimento de um experimento anterior não pode passar a alimentar
indivíduos do atual; (b) adoção legada permitida **nunca, se houver
histórico**; bancos legados *sem* histórico continuam suportados
(política aditiva: chamadas sem `experiment_id` continuam funcionando);
(c) exceções documentadas: **nenhuma** neste documento.

Extensão ao `WorldKnowledgeMemory` —
`audit-notes/module-00-06-memory-access-namespace.md:13`:

> "- rejeita anexar identidade retroativamente a banco legado com
> histórico;"

Reafirmação mais recente —
`audit-notes/musa-comparative-findings-2026-12-08/module-36-cross-experiment-memory.md:76`:

> "- histórico legado não ganha namespace retroativamente;"

### 1.3 O registro da F3.17 na auditoria comparativa

Definição —
`audit-notes/consolidation-2026-12-08/RELATORIO-FINAL-AUDITORIA-COMPARATIVA.md:169`
(§7):

> "**F3.17 — bypass de adoção retroativa de namespace no `CoreService`**
> (commit `c85e087d`, `allow_legacy_namespace_adoption=True`). A branch
> criou a regra "banco legado com histórico não pode receber
> `experiment_id` retroativamente" e, no mesmo movimento, abriu uma
> exceção explícita nela no fluxo gerenciado. Conhecimento de um
> experimento anterior pode ser re-etiquetado como pertencente ao
> experimento atual e passar a alimentar indivíduos dele — contaminação
> cruzada com carimbo de legitimidade. Escopo restrito (só
> `WorldKnowledgeMemory`, só via `CoreService`), sem teste de
> contaminação."

Recomendação P0 correspondente
(`RELATORIO-FINAL-AUDITORIA-COMPARATIVA.md:218`):

> "3. **Fechar a regressão F3.17 (P0).** Remover
> `allow_legacy_namespace_adoption=True` do `CoreService` ou
> documentá-la como migração explícita com teste de contaminação — não
> como flag silenciosa no caminho gerenciado."

Análise detalhada —
`audit-notes/consolidation-2026-12-08/03-autonomia-planejamento-generalizacao.md:270-278`
(§8): a branch criou a regra e, no mesmo movimento, abriu a exceção no
caminho gerenciado, "sem que o módulo correspondente (00-26) ou o
MASTER-PLAN justifiquem por que o `WorldKnowledgeMemory` do serviço
merece a exceção que os outros bancos não têm", e regista: "Não existe
teste que exercite `allow_legacy_namespace_adoption=True` no caminho do
`CoreService` com banco legado contaminado — os testes de fronteira
cobrem a rejeição, não a exceção."

Outras confirmações: `01-vazamento-B-sensores-sanitizacao.md:166`
("Escape hatch no namespace gerenciado"; risco prático baixo porque o
diretório é `runs/<experiment_id>/`);
`02-memoria-decisao-aprendizagem.md:366` (válvulas `allow_legacy*` como
superfície de contorno do isolamento; item F2-13 "Isolamento entre
experimentos", status **PARCIAL**);
`consolidacao-04-integracao-manus-musa.md:90-117` (revalidação: "PRESENTE
E ABERTA"; "Nenhum módulo 01–20 o tocou"; alcance do bypass restrito a
reuso/retomada — formulação imprecisa, corrigida na Fase B, ver §9: o
bypass também dispara em `experiments.create` com banco pré-semeado);
`module-20-data-boundary-audit.md:128,255-256`
("ABERTA, revalidada").

### 1.4 A versão concorrente: a justificação do módulo 00-26 e do MASTER-PLAN

Módulo 00-26 —
`audit-notes/module-00-26-managed-world-knowledge-experiment-namespace.md:17`:

> "A chamada gerenciada ativa `allow_legacy_namespace_adoption=True`
> apenas para o banco único em
> `runs/<experiment_id>/world-knowledge.sqlite3`. A identidade vem do
> contexto canônico do serviço, não do conteúdo arbitrário da memória."

E na secção "Auditoria" do mesmo ficheiro: "A aplicação simples do
construtor vinculado não seria compatível com todos os dados gerenciados
existentes: o verificador rejeita, corretamente, adicionar identidade
retroativamente a um banco legado com histórico. Como versões anteriores
do `CoreService` criavam esses bancos sem marcador, a correção precisou
distinguir essa migração confiável e aditiva dos usos standalone ou
externos que não têm o mesmo contexto canônico." E na secção "Correção":
"A adoção acrescenta somente `experiment_id` em
`world_knowledge_metadata`, sem reescrever, descartar ou misturar
observações e mensagens."

O relatório do módulo 00-26 **não menciona contaminação entre
experimentos** nem regista a exceção como risco; o seu teste de regressão
("cria uma sessão sobre um banco legado com mensagem, confirma a
preservação da mensagem e a gravação do namespace") consagra a adoção
como comportamento desejado.

MASTER-PLAN —
`audit-notes/MASTER-PLAN-consolidated-architecture-audit-2026-12-07.md:568`
(§10, módulo 0.26): "Para não bloquear bancos gerenciados anteriormente
sem marcador nem descartar seus dados, o serviço usa um opt-in restrito
de adoção do legado no arquivo único
`runs/<experiment_id>/world-knowledge.sqlite3`."

O MASTER-PLAN **não regista a F3.17 como problema** — divergência D5
(`consolidacao-04-integracao-manus-musa.md:175`) e decisão D-1
(`:223`, pendente, de maior prioridade).

### 1.5 Conflitos explícitos entre as versões da regra

**C1 — Regra sem exceção vs. exceção "deliberada e restrita".**
Versão A (regra): módulos 00-05 e 00-06, código
(`experiment_namespace.py:58-63`, `world_knowledge.py:222-226`,
`population_memory.py:720-724`) e módulo 36: banco legado com histórico
não pode receber `experiment_id` retroativamente — sem exceção
documentada. Versão B (exceção): módulo 00-26 e MASTER-PLAN: o opt-in é
"restrito", "migração confiável e aditiva". **O que decide o conflito no
código:** a Versão B vence na prática, mas só para o
`WorldKnowledgeMemory` via `CoreService` — porque `core_service.py:984`
liga o flag. A restrição alegada ("apenas para bancos gerenciados
anteriormente") **não é verificada pelo código**:
`_ensure_experiment_namespace()` (`world_knowledge.py:201-242`) não
distingue um banco criado por uma versão anterior do `CoreService` de
qualquer outro banco legado sem marcador colocado em
`runs/<experiment_id>/world-knowledge.sqlite3`; a única barreira é o
caminho do diretório. A alegação "apenas acrescenta o marcador, sem
misturar observações e mensagens" é literalmente verdadeira sobre a
escrita, mas omite o efeito de leitura: o histórico antigo passa a ser
servido como conhecimento do novo experimento (provado pelo teste PINNED
da Fase G e reproduzido nesta investigação, §5). Nenhum dos dois
documentos justifica por que o `WorldKnowledgeMemory` merece a exceção
que os outros bancos não têm.

**C2 — "Legado sem namespace continua suportado" vs. "legado com
histórico não pode ser adotado".** Não é uma contradição real, mas uma
distinção que os documentos nem sempre explicitam: o módulo 00-05
permite **usar** bancos legados sem identidade, mas proíbe
**anexar-lhes uma identidade retroativamente** quando têm histórico. A
F3.17 viola a segunda metade, não a primeira.

**C3 — Deriva de linhas.** As auditorias de 2026-12-08 citam
`core_service.py:971` para o flag; no HEAD `9b8b96d7` ele está em
`:984`. Conteúdo idêntico; deriva apenas de inserções posteriores.
`world_knowledge.py:222-230` é estável entre as auditorias e o HEAD
atual.

### 1.6 Lacunas no contrato

- **`REGRAS_DO_PROJETO.md` não contém a regra.** Grep por `namespace`,
  `experiment_id` e `isolamento` devolve **0 ocorrências** (verificado
  nesta investigação). A regra vive só no código e nas notas de
  auditoria — não no documento de regras do projeto.
- **"Invariante 3"** (invocado em
  `03-autonomia-planejamento-generalizacao.md:276` como o invariante
  violado) **não tem definição localizada** em nenhum documento
  pesquisado. Existe o item F2-13 ("Isolamento entre experimentos",
  status PARCIAL), mas não se pode afirmar equivalência.
- **Nenhum documento define critério de elegibilidade** para adoção
  legada (proveniência, janela, migração explícita) nem teste de
  contaminação.

Detalhe completo: `evidencia-contrato.md` (§1–§10, índice de 22 fontes).

---

## 2. IMPLEMENTAÇÃO — o caminho real do flag hoje

### 2.1 Definição e padrão

Único ponto de definição, com padrão `False` —
`src/neural_link_game/memory/world_knowledge.py:130`
(`WorldKnowledgeMemory.__init__`):

```python
allow_legacy_namespace_adoption: bool = False,
```

Não existe nenhuma outra definição do flag em `src/` nem em `lab/`; não
há variável de ambiente, configuração ou outro parâmetro com o mesmo
efeito. (Flags *distintos* com nome parecido — `allow_legacy` em
`experience_repository.py:210`, `generation_checkpoint_repository.py:30`,
`individual_repository.py:23` e `allow_legacy_interface` em
`domain/individual.py:145` — NÃO são este flag e não são lidos nem
escritos por `WorldKnowledgeMemory`.)

Validação no construtor (`world_knowledge.py:134-136`): o valor deve ser
bool; com `True` exige `experiment_id` explícito. Guarda adicional
(`:156-162`): com o flag, exige um único arquivo para conhecimento e
chat. O flag é guardado em `self` (`:163`).

### 2.2 Todos os pontos que leem o flag

Grep completo no repo (HEAD `9b8b96d7`): o flag aparece só em
`world_knowledge.py`, `core_service.py` e testes. A **única leitura de
decisão** é `world_knowledge.py:222`, dentro de
`_ensure_experiment_namespace` (`:199-245`), chamado no fim do
`__init__` (`:192-195`).

### 2.3 Quem liga e quem consome

Único ponto de produção —
`src/neural_link_game/service/core_service.py:981-985`, dentro de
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
do chamador. Não há como desligá-lo pelo fluxo gerenciado: toda sessão
criada pelo `CoreService` nasce com o bypass ligado.

Origem: commit `c85e087d` ("Bind managed world knowledge to experiment
namespace", 2026-12-08), que introduziu o flag E já o ligou no
`CoreService` na mesma mudança — a regra de namespace e a sua dispensa
nasceram juntas, e a dispensa nunca foi opt-in por chamada.

Chamadores de `_new_session`: `:614` — `_experiments_create`
(criação); `:909` — `_experiments_resume` (retomada). Ambos herdam o
`True` incondicional.

Consumidor: só `WorldKnowledgeMemory._ensure_experiment_namespace`
(`world_knowledge.py:199-245`).

### 2.4 Fluxo gerenciado vs. fluxo direto

**Gerenciado (CoreService) — o bypass acontece aqui.** `_experiments_create`
(`core_service.py:586-618`) e `_experiments_resume` (`:851-914`)
chamam `_new_session` (`:974-1001`), que constrói o
`WorldKnowledgeMemory` em `runs/<experiment_id>/world-knowledge.sqlite3`
**sempre** com `allow_legacy_namespace_adoption=True` (`:984`). Não
existe parâmetro, opção ou ramo que desligue o flag neste fluxo.

**Direto (fora do CoreService) — a regra vale.** O fluxo direto constrói
`WorldKnowledgeMemory` sem passar o flag (padrão `False`):
`src/neural_link_game/examples/run_a_to_b_population.py:589-593`
(sem o flag; e usa `chat_database_path` distinto, o que por si só
inviabilizaria a adoção) e ainda recusa reutilizar diretório com dados
(`:577-580`). `src/neural_link_game/lab/storage_benchmark.py:52`
também constrói sem o flag.

**Contraste dentro do próprio CoreService:** o bypass vale **só** para
`WorldKnowledgeMemory`. Os outros repositórios construídos no mesmo
fluxo (`_build_coordinator`, `core_service.py:944-973`) NÃO recebem o
escape equivalente: `FileGenerationCheckpointRepository` (`:956-958`),
`EpisodeMemoryRepository` (`:959-961`) e `CollectiveMemory` (`:966-968`,
que nem sequer tem o parâmetro).

### 2.5 Passo a passo: o que acontece com um banco legado sem carimbo

Condição de entrada: ficheiro
`runs/<novo-id>/world-knowledge.sqlite3` já existe, **sem**
`experiment_id` em `world_knowledge_metadata`, mas **com** histórico em
pelo menos uma de `cell_observations`, `collective_messages`,
`world_knowledge_operations`.

1. **`__init__`** (`world_knowledge.py:126-192`): validações passam
   (`True` é bool; `experiment_id` não é `None`); o flag é guardado em
   `self` (`:163`).
2. **`_initialize()`** (`:192`, definição `:840-902`): executa
   `CREATE TABLE IF NOT EXISTS` — como o banco já existe, as tabelas e
   **todos os dados antigos são preservados intactos**; nada é apagado,
   copiado ou reescrito.
3. **`_ensure_experiment_namespace("main")`** (`:195`, definição
   `:199-245`): `:201-205` lê o `experiment_id` armazenado → `None`
   (sem carimbo); `:206-210` entra no ramo de adoção; `:211-221`
   verifica as três tabelas — `has_history == True`; **`:222` — com o
   flag `True`, a condição é falsa e o `ValueError` NÃO é levantado.
   É aqui que o bypass acontece; é o único ponto de decisão.**
   `:227-231` — **o único write da adoção**, um `INSERT` de uma única
   linha de metadata:

   ```python
   connection.execute(
       "INSERT INTO world_knowledge_metadata(key,value) VALUES('experiment_id',?) "
       "ON CONFLICT(key) DO NOTHING",
       (self.experiment_id,),
   )
   ```

   Nenhuma linha de `cell_observations`, `collective_messages` ou
   `world_knowledge_operations` é tocada, re-etiquetada, copiada ou
   redigida. `:232-245` re-lê o carimbo e confirma a igualdade.
4. **O que passa a ser legível:** todo o histórico antigo, tal como
   estava, passa a ser servido como conhecimento do novo experimento,
   sem qualquer distinção de origem — porque as leituras filtram por
   `map_id`/célula, não por `experiment_id` nas tabelas de dados.
5. **Verificação, aviso ou registo no caminho: nenhum.** Grep por
   `import logging`/`getLogger` em `world_knowledge.py`,
   `core_service.py` e `lab/legacy_redaction.py` devolve **nada** — não
   há qualquer log neste caminho. Não há verificação de
   proveniência/conteúdo (o código só testa *existência* de histórico),
   quarentena, cópia de segurança, marca de adoção em metadata (só o
   `experiment_id` novo), nem distinção posterior entre linhas legadas
   e linhas novas. A adoção é irreversível no próprio ficheiro: depois
   do `INSERT`, o banco fica indistinguível de um banco criado
   nativamente pelo novo experimento.

**Limites do bypass (fixados em teste):** banco **já carimbado com outro
experimento** é recusado mesmo COM o flag (`:206-210`). Adoção exige
`experiment_id` explícito (`:136`) e arquivo único (`:156-162`).

### 2.6 Migração não destrutiva — não existe para o caso F3.17

`src/neural_link_game/lab/legacy_redaction.py` (módulo 38) existe, mas é
**ortogonal**: migra ficheiros de episódio JSON
(`<exp>/episodes/*.json`) para `_legacy_restricted/` + visão redigida,
é ferramenta manual de operador, não é chamada por nenhum fluxo e não
toca em `WorldKnowledgeMemory`/SQLite nem no flag. `distribution/update.py`
migra documentos de projeto, sem relação. **Não existe migração não
destrutiva para o caso F3.17** — o único mecanismo é a própria adoção
via flag, que é destrutiva no sentido lógico (o histórico passa a
pertencer ao novo experimento sem registo da origem), embora não apague
bytes.

Detalhe completo: `evidencia-implementacao.md` (§1–§6).

---

## 3. TESTES — o que existe, o que prova, o que não prova

### 3.1 Inventário — 5 testes tocam a F3.17

Busca: `grep -rn "F3.17\|allow_legacy_namespace_adoption\|legacy_namespace\|namespace_adoption" tests/ src/ docs/`.
Não há nenhum outro teste com `allow_legacy_namespace_adoption`. **[Corrigido
na Fase B — ver §9: o inventário original listava 4 testes e omitia o n.º 5,
que exercita o flag via `CoreService`.]**

| # | Teste | O que prova | O que NÃO prova |
|---|---|---|---|
| 1 | `tests/test_fase_g_validacao_integrada.py:1062` — `test_f317_legacy_namespace_adoption_bypass_still_open_PINNED` (teste de documentação da Fase G) | Sem o flag, a re-etiquetagem é recusada; com o flag, o banco é re-carimbado e a célula antiga (`agente-antigo`/`ep-antigo`, `(3,4)`, `color=green`) fica legível como `exp-novo`; banco já carimbado é recusado mesmo com o flag | O caminho do `CoreService`; contaminação a jusante (legibilidade ≠ uso por indivíduos); a mensagem de chat (só a célula); a retomada de runs |
| 2 | `tests/test_world_knowledge_round.py:313` — `test_legacy_world_knowledge_history_requires_explicit_adoption` | O mesmo bypass, no canal de mensagens (`collective_messages`); carimbo persistido verificado por SQL direto; reabertura com `exp-b` recusada | O caminho do `CoreService`; contaminação a jusante; o caso da célula |
| 3 | `tests/test_world_knowledge_round.py:303` — `test_world_knowledge_namespace_is_enforced_on_reopen` | O namespace é imposto na reabertura para bancos já carimbados (o limite do bypass) | Nada sobre bancos legados sem carimbo nem sobre o flag — é o teste da regra "normal", não da exceção |
| 4 | `tests/test_world_knowledge_round.py:346` — `test_legacy_namespace_adoption_requires_explicit_single_database_context` | As guardas do construtor: o flag exige `experiment_id` explícito e arquivo único | O comportamento de adoção em si (nenhum banco legado é adotado aqui) |
| 5 | `tests/test_core_service.py:215` — `test_managed_world_knowledge_adopts_legacy_history_and_reopens_in_namespace` (teste de regressão do módulo 00-26; **acrescentado ao inventário na Fase B**) | O bypass **no fluxo gerenciado**: banco legado pré-semeado em `runs/<exp>/world-knowledge.sqlite3` é adotado por `experiments.create` (mensagem legada legível, carimbo gravado) e confirmado após `experiments.run_generation` e `experiments.resume` em novo `CoreService` | Contaminação a jusante; `experiments.resume` **directo** sobre banco legado (sem create prévio que adote); o caso da célula (coberto pelo teste 1) |

Menções que NÃO são testes da F3.17:
`tests/test_musa_data_boundary_audit.py:29` ("F3.17" só na docstring,
como limitação registada); `docs/forense-12x12/fase-G-validacao-integrada.md:189-198`
(documentação da revalidação, não teste).

Âmbito confirmado no código: o flag existe só em `WorldKnowledgeMemory`
(`world_knowledge.py:130`, defeito `False`); a `CollectiveMemory` não o
tem; o único chamador com o flag ligado é `CoreService._new_session`
(`core_service.py:984`).

### 3.2 Testes executados (resultados reais)

Ambiente: `~/workspace/nlg-musa-venv/bin/pytest` com `PYTHONPATH=src`,
o mesmo usado no relatório da Fase G. Worktree
`~/workspace/nlg-f3-17-worktree`, HEAD `9b8b96d7`. Nenhum arquivo do
repositório foi alterado (`git status` limpo ao fim).

Os 4 testes do flag:

```text
tests/test_fase_g_validacao_integrada.py::test_f317_legacy_namespace_adoption_bypass_still_open_PINNED PASSED [ 25%]
tests/test_world_knowledge_round.py::test_world_knowledge_namespace_is_enforced_on_reopen PASSED [ 50%]
tests/test_world_knowledge_round.py::test_legacy_world_knowledge_history_requires_explicit_adoption PASSED [ 75%]
tests/test_world_knowledge_round.py::test_legacy_namespace_adoption_requires_explicit_single_database_context PASSED [100%]
4 passed in 2.81s
```

Os dois arquivos completos (vizinhança):

```text
40 passed in 28.20s
```

(22 testes em `test_fase_g_validacao_integrada.py` + 18 em
`test_world_knowledge_round.py`.)

**Suíte completa NÃO rodada** nesta investigação (2.962 testes, ~626 s
segundo o relatório da Fase G) — fora do âmbito pedido; nenhuma
afirmação deste dossiê depende dela.

### 3.3 Lacunas de cobertura (factos)

1. **[Corrigido na Fase B — ver §9.]** O teste de regressão do módulo 00-26
   (`tests/test_core_service.py:215`,
   `test_managed_world_knowledge_adopts_legacy_history_and_reopens_in_namespace`)
   **exercita o flag via `CoreService`**: pré-semeia um banco legado com
   mensagem, chama `experiments.create` e `experiments.resume` e afirma a
   adopção como comportamento desejado (executado na Fase B: 1 passed em
   1,40 s). A sonda da §5 demonstra o mesmo gesto, mas o gesto já estava
   coberto pela suíte — a lacuna real é a ausência de teste de
   `experiments.resume` **directo** sobre banco legado e de teste de
   contaminação. A auditoria de consolidação registava a ausência como
   lacuna; essa afirmação fica refutada pelo teste do 00-26.
2. **Não há teste de contaminação.** Ninguém prova que o histórico
   adotado alimenta (ou não) indivíduos do novo experimento — nem a
   leitura de célula/mensagem, nem a influência em decisão ou pontuação.
3. **`experiments.resume` directo com banco legado não é testado** — é o
   caminho de maior risco de regressão de compatibilidade se o flag for
   removido. (O teste do 00-26, item 1, cobre `resume` apenas **após** o
   `create` já ter adotado o banco; um `resume` sobre um banco legado que
   nunca foi adotado continua sem cobertura.)

Detalhe completo: `evidencia-testes-reproducao.md` (§1–§2, §5).

---

## 4. EVIDÊNCIAS DE COMPATIBILIDADE — o que quebra se o flag for desligado

### 4.1 Comportamento com o flag desligado (provado por execução)

- **Nível `WorldKnowledgeMemory` (sonda, §5, parte A1):** reabrir um
  banco legado com histórico e `experiment_id` novo é **recusado** com
  `ValueError: "Banco legado com histórico não pode receber
  experiment_id retroativamente; use um banco isolado."` — a regra
  existe e funciona quando o flag está desligado. É o comportamento que
  a remoção do flag do `CoreService` tornaria universal no fluxo
  gerenciado.
- **Nível `CoreService`:** **não é possível desligar o flag no fluxo
  gerenciado sem mudar código.** O valor é um literal `True` em
  `core_service.py:984`; não há parâmetro de API, configuração de
  projeto ou variável de ambiente que o controle.

### 4.2 O que muda se o flag for removido do `CoreService`

**Facto (derivado do código + sonda):** muda o comportamento observável
de **um único caminho**: a criação/retomada de um experimento cujo
`runs/<exp>/world-knowledge.sqlite3` já exista como banco legado com
histórico passaria de "adota silenciosamente" a `ValueError` na
criação. **Não são afetados:** experimentos novos (arquivo inexistente)
e bancos já carimbados com o mesmo experimento (o `INSERT ... ON
CONFLICT DO NOTHING` só dispara quando não há carimbo; o teste `:303`
cobre a reabertura do mesmo experimento).

**O que permanece compatível:**

- Bancos legados **sem histórico** continuam adotáveis sem flag (a
  guarda só dispara com `has_history == True`).
- Bancos já carimbados com o mesmo `experiment_id` reabrem normalmente.
- O fluxo direto não muda (já usa o padrão `False`).
- Os demais bancos (`CollectiveMemory`, `PopulationMemoryManager`,
  `CollectiveExperienceDeposit`, repositórios de checkpoint/episódio)
  não são tocados pela mudança — já não recebem o flag.

**O que quebra / risco:**

- **Retomada de runs legítimos (`experiments.resume`,
  `core_service.py:909`):** se existir um run persistido cujo
  `runs/<exp>/world-knowledge.sqlite3` seja um banco legado com
  histórico sem carimbo, a retomada passaria a falhar com `ValueError`.
  **Nenhum teste cobre este caminho hoje** — é o maior risco de
  regressão de compatibilidade do fecho e o ponto menos verificado
  deste dossiê. Não foi feito inventário de runs reais com essa
  característica (não há runs de produção conhecidos no repositório;
  os diretórios `runs/` são artefactos locais de execução).
- **Criação sobre diretório pré-existente:** qualquer fluxo que
  pré-semeie `runs/<exp>/world-knowledge.sqlite3` com histórico legado
  antes de `experiments.create` passaria a falhar. A sonda da §5, parte
  B, demonstra exatamente esse gesto — hoje ele sucede silenciosamente.

### 4.3 Caminho de migração (não destrutiva) se houver

**Não existe.** Ver §2.6: `lab/legacy_redaction.py` (módulo 38) cobre
ficheiros de episódio JSON, não bancos SQLite, não é invocada por nenhum
fluxo e não se relaciona com o flag. Não há ferramenta que (a) copie o
histórico legado para um banco isolado com proveniência, (b) re-carimbe
com registo de adoção, ou (c) quarentene o histórico adotado. Um fecho
que queira preservar dados legados sem os re-etiquetar precisaria criar
esse caminho — hoje a única alternativa à adoção é a recusa ("use um
banco isolado").

---

## 5. REPRODUÇÃO — a sonda da revalidação, executada de novo

**Script:** `/tmp/f317_repro.py` (fora do repo; nada criado dentro dele).
**Comando:**

```bash
cd ~/workspace/nlg-f3-17-worktree
~/workspace/nlg-musa-venv/bin/python /tmp/f317_repro.py
```

**Resultado: a reprodução CONFIRMA o relatado na Fase G, sem
divergências.** A sonda replica o gesto do teste PINNED (parte A) e
estende-o ao fluxo gerenciado real (parte B), que nenhum teste cobre.
Nada foi ajustado para "fazer passar".

### 5.1 Saída completa relevante

```text
TMP=/tmp/f317-repro-skv3lmcr
== A) WorldKnowledgeMemory direto (sonda da Fase G) ==
  legado semeado em world-knowledge-a.sqlite3: carimbo experiment_id = None
  mensagem legada id = 1
-- A1) flag DESLIGADO (False / padrão): reabrir com experiment_id --
  RESULTADO: ValueError recusado: Banco legado com histórico não pode receber experiment_id retroativamente; use um banco isolado.
-- A2) flag LIGADO (True): reabrir com experiment_id --
  carimbo após adoção: exp-novo
  célula (3,4) legível como exp-novo: attributes={'color': {'observation_group_id': 'mapa-1:default:3:4:agente-antigo:ep-antigo:10:1796852804.331198692', 'value': 'green', 'individual_id': 'agente-antigo', 'generation': 0, 'episode_id': 'ep-antigo', 'tick': 10, 'confidence': 1.0, 'experience_delta': None, 'entry_direction': None, 'experience_note': None, 'observed_at': 1796852804.3311987}}
  mensagens legíveis como exp-novo: [(1, {'finding': 'kept'})]
-- A3) limite: banco JÁ carimbado, mesmo COM o flag --
  RESULTADO: ValueError recusado: Banco de conhecimento já pertence a outro experimento; não é permitido reutilizá-lo sem o namespace correto.

== B) Fluxo gerenciado via CoreService (experiments.create) ==
  legado semeado em world-knowledge.sqlite3: carimbo experiment_id = None
  mensagem legada id = 1
  fase salva: reference-simple-route; banco legado pré-semeado em runs/exp-novo/world-knowledge.sqlite3
  experiments.create ok = True
  carimbo do banco após create: exp-novo
  célula legada legível VIA SESSÃO GERENCIADA: attributes={'color': {'observation_group_id': 'mapa-1:default:3:4:agente-antigo:ep-antigo:10:1796852804.341189384', 'value': 'green', 'individual_id': 'agente-antigo', 'generation': 0, 'episode_id': 'ep-antigo', 'tick': 10, 'confidence': 1.0, 'experience_delta': None, 'entry_direction': None, 'experience_note': None, 'observed_at': 1796852804.3411894}}
  mensagens legadas legíveis VIA SESSÃO GERENCIADA: [(1, {'finding': 'kept'})]

== C) Flag DESLIGADO no fluxo gerenciado? ==
  O flag é literal hardcoded em core_service.py:984 (allow_legacy_namespace_adoption=True); não há parâmetro de API, configuração ou variável de ambiente para desligá-lo no fluxo gerenciado — só uma mudança de código o desliga.

CONCLUSÃO DA SONDA: reprodução CONFIRMA o relatado na Fase G — banco legado sem carimbo é re-carimbado com o flag e o histórico antigo fica legível como do novo experimento, inclusive pelo fluxo gerenciado (experiments.create). Com o flag desligado, a reabertura é recusada com ValueError.
```

### 5.2 Leitura dos resultados

| Passo | Observado |
|---|---|
| (a) Re-carimbo | Banco legado (`experiment_id = None` antes) fica com carimbo `exp-novo` em `world_knowledge_metadata` após a abertura com o flag — tanto direto (A2) como via `CoreService` (B). |
| (b) Histórico legível como do novo experimento | A observação de célula `(3,4)` (`color=green`, `agente-antigo`/`ep-antigo`) e a mensagem de chat (`finding=kept`, id 1) são lidas pela sessão `exp-novo` sem qualquer distinção de origem — a proveniência antiga é preservada nos campos, mas nada a marca como "adotada/legada". |
| (c) Extensão além da Fase G | A parte B prova o que o teste PINNED não prova: o bypass acontece **no fluxo gerenciado real** (`experiments.create` → `_new_session` → flag `True`). Basta um arquivo `runs/<exp>/world-knowledge.sqlite3` legado pré-existente para a adoção acontecer silenciosamente na criação do experimento. |
| (d) Divergências | **Nenhuma.** Todos os passos reproduziram exatamente o relatado na Fase G (`docs/forense-12x12/fase-G-validacao-integrada.md:189-198`). |

Detalhe completo: `evidencia-testes-reproducao.md` (§3).

---

## 6. RECOMENDAÇÃO TÉCNICA — o que seria necessário para fechar com segurança

*Esta secção separa facto de opinião. Os factos estão nas §1–§5; o que
segue é juízo técnico, não decisão. **O encerramento é decisão do
usuário.***

### 6.1 Factos que sustentam a recomendação

- **F1.** A regra existe, é aplicada sem exceção em todos os bancos
  excepto no `WorldKnowledgeMemory` via `CoreService` (§1, §2).
- **F2.** O bypass é real, executado e silencioso: sem log, sem marca
  de origem, sem verificação de proveniência; a adoção é irreversível
  no ficheiro (§2.5, §5).
- **F3.** **[Corrigido na Fase B — ver §9.]** O bypass dispara em qualquer
  abertura gerenciada de um banco pré-existente sem carimbo e com
  histórico — `experiments.create` (banco pré-semeado) e
  `experiments.resume`; em execuções novas com diretório novo é inerte
  (§2.5, §4.2, §5).
- **F4.** Não existe teste de contaminação: está provada a legibilidade
  do histórico adotado, não o seu uso efetivo por indivíduos do novo
  experimento (§3.3).
- **F5.** Não existe migração não destrutiva para este caso (§2.6,
  §4.3).
- **F6.** A retomada (`experiments.resume`) com banco legado não é
  testada — é o caminho de maior risco do fecho (§3.3, §4.2).

### 6.2 O que seria necessário para fechar a F3.17 com segurança

**Mudança de código (mínima, na linha da recomendação P0 da auditoria
comparativa):**

1. Remover `allow_legacy_namespace_adoption=True` de
   `CoreService._new_session` (`core_service.py:984`), deixando o
   padrão `False` valer no fluxo gerenciado — ou, em alternativa
   documentada, convertê-lo numa migração explícita de operador (fora
   do caminho gerenciado, com registo de adoção e teste de
   contaminação), conforme
   `RELATORIO-FINAL-AUDITORIA-COMPARATIVA.md:218`.
2. Decidir o destino do parâmetro em `WorldKnowledgeMemory`
   (`world_knowledge.py:130`): mantê-lo como válvula de operador/teste
   com uso explícito, ou removê-lo. Opinião técnica: se o fecho é
   "a regra vale sem exceção", a válvula sem nenhum chamador legítimo
   é superfície de contorno latente; se o fecho é "migração explícita",
   a válvula deve ganhar registo (log + marca de adoção em metadata)
   e um chamador explícito, nunca o caminho gerenciado silencioso.
3. Registar a regra em `REGRAS_DO_PROJETO.md` — hoje ela não está lá
   (§1.6). Um fecho que não a escreve no documento de regras deixa a
   próxima regressão sem âncora documental.

**Testes (para que o fecho seja verificável, não declarado):**

4. Inverter o teste PINNED
   (`tests/test_fase_g_validacao_integrada.py:1062`): com o flag
   removido do `CoreService`, a adoção via fluxo gerenciado deve passar
   a ser recusada; as asserções "COM FLAG" deixam de descrever o
   comportamento do serviço.
5. **[Corrigido na Fase B — ver §9.]** Inverter o teste do módulo 00-26
   (`tests/test_core_service.py:215`): `experiments.create` com banco
   legado pré-semeado (o gesto da sonda da §5, parte B) passa a ser
   recusado — o teste já existe e afirma a adopção; a Fase C inverte as
   suas asserções em vez de criar um teste novo do zero.
6. Acrescentar um teste de `experiments.resume` com banco legado — o
   caminho de maior risco de regressão de compatibilidade.
7. Acrescentar um teste de contaminação (ou delimitar explicitamente
   que a contaminação não foi demonstrada): um indivíduo do novo
   experimento recebe ou não o conhecimento adotado na sua decisão /
   pontuação. Sem ele, o fecho prova "a porta fechou", não "nada passou
   por ela antes".
8. Rodar a suíte completa após a mudança (2.962 testes na Fase G) —
   não rodada nesta investigação.

**Compatibilidade / migração:**

9. Antes de remover, verificar se existe algum run persistido ou fluxo
   que dependa da adoção silenciosa (criação/retomada sobre
   `runs/<exp>/world-knowledge.sqlite3` legado com histórico). Se
   existir, o fecho precisa de um caminho de migração explícito (copiar
   o histórico para banco isolado com proveniência, ou re-carimbar com
   registo de adoção) — hoje esse caminho não existe (§4.3).
10. Se a decisão for manter a adoção como migração explícita, ela deve
    deixar rasto: log, marca de adoção em `world_knowledge_metadata` e
    distinção entre linhas legadas e novas nas leituras — nada disso
    existe hoje.

### 6.3 O que ficaria pendente mesmo após o fecho

- **Contaminação histórica:** o fecho impede adoções futuras; não
  desfaz adoções já ocorridas nem prova que nenhuma ocorreu em runs
  anteriores (não há log do caminho, §2.5).
- **Segredo semântico cooperativo contra codificador adaptativo:**
  continua não provado (limite herdado das missões anteriores, fora do
  âmbito da F3.17).
- **"Invariante 3" sem definição localizada** (§1.6) e **F2-13
  (isolamento entre experimentos) ainda PARCIAL** — o fecho da F3.17
  não fecha o item F2-13 por si só.
- **Decisão D-1** (prioridade da F3.17 no plano) e **divergência D5**
  (MASTER-PLAN omite a regressão) continuam pendentes de registo no
  plano, se o usuário quiser alinhá-lo.

### 6.4 Alternativas ao fecho por remoção (para a revisão do usuário)

- **A — Remover o flag do `CoreService`** (recomendação P0 da
  auditoria): a regra passa a valer sem exceção no fluxo gerenciado.
  Custo: o único caminho afetado é criação/retomada sobre banco legado
  com histórico (§4.2); requer os testes de §6.2.
- **B — Documentar como migração explícita:** manter a adoção, mas
  fora do caminho gerenciado silencioso — chamador explícito de
  operador, com log, marca de adoção e teste de contaminação. Custo:
  desenhar e implementar o caminho de migração, que hoje não existe.
- **C — Manter como está, com o risco delimitado:** registar
  explicitamente que o bypass existe **[corrigido na Fase B — ver §9:
  dispara em qualquer abertura gerenciada de banco pré-existente sem
  carimbo com histórico, create e resume]**, não tem teste de
  contaminação e não tem log. Custo: a regra continua
  com uma exceção silenciosa no caminho principal; o item F2-13
  continua PARCIAL.

*Opinião técnica (não decisão): a alternativa A é a única que fecha a
regressão como definida pela auditoria comparativa; a B é legítima se o
usuário quiser preservar a compatibilidade com bancos gerenciados
anteriores, mas exige trabalho que hoje não existe; a C não fecha a
F3.17 — apenas a documenta. A escolha entre A, B e C é do usuário.*

---

## 7. Verificação de integridade desta investigação

- Worktree de leitura: `~/workspace/nlg-f3-17-worktree`, HEAD
  `9b8b96d7ce4b4705b860fdf2b87812d4e9cc023d` (branch
  `fix/forense-12x12-implementacao-2026-12-09`, base main `04fd932d`).
- `git status` limpo ao fim de cada frente e ao fim da síntese: nenhum
  arquivo do repositório foi alterado; nenhuma branch/commit/push/merge.
- Sondas executadas a partir de `/tmp` (`/tmp/f317_repro.py`); nada
  criado dentro do repositório.
- Linhas-chave re-verificadas na síntese: `core_service.py:984`
  (`allow_legacy_namespace_adoption=True`),
  `world_knowledge.py:130,134,222`, teste PINNED em
  `tests/test_fase_g_validacao_integrada.py:1062`, 0 ocorrências de
  `namespace` em `REGRAS_DO_PROJETO.md`.
- Suíte completa **não** rodada nesta investigação (§3.2); os resultados
  citados da suíte completa (2.962 passed) são os do relatório da
  Fase G, não uma re-execução.

---

## 8. Índice de fontes principais

| Fonte | Papel |
|---|---|
| `src/neural_link_game/service/core_service.py:984` | Único `=True` — ponto da violação |
| `src/neural_link_game/memory/world_knowledge.py:130,222-231` | Definição do flag; guarda desligada; INSERT do carimbo |
| `src/neural_link_game/memory/experiment_namespace.py:25-64` | Regra canónica em código, sem exceção |
| `src/neural_link_game/memory/population_memory.py:710-724` | Regra sem válvula (outro banco) |
| `src/neural_link_game/memory/collective_memory.py:776` | Regra via helper, sem válvula |
| `tests/test_fase_g_validacao_integrada.py:1062` | Teste PINNED (documentação da Fase G) |
| `tests/test_world_knowledge_round.py:303,313,346` | Testes da regra e do flag |
| `audit-notes/module-00-05-memory-experiment-isolation.md:7` | Primeira formulação documental da regra |
| `audit-notes/module-00-06-memory-access-namespace.md:13` | Extensão ao `WorldKnowledgeMemory` |
| `audit-notes/module-00-26-managed-world-knowledge-experiment-namespace.md:17` | Justificação da exceção (versão concorrente) |
| `audit-notes/MASTER-PLAN-consolidated-architecture-audit-2026-12-07.md:568` | Versão concorrente no plano (D5) |
| `audit-notes/consolidation-2026-12-08/RELATORIO-FINAL-AUDITORIA-COMPARATIVA.md:169,218` | Definição da F3.17; recomendação P0 |
| `audit-notes/consolidation-2026-12-08/03-autonomia-planejamento-generalizacao.md:270-284` | Análise detalhada; "invariante 3" sem definição |
| `docs/forense-12x12/fase-G-validacao-integrada.md:189-206` | Revalidação Fase G |
| `REGRAS_DO_PROJETO.md` | Ausência: 0 ocorrências de `namespace` |

Índice completo de 22 fontes: `evidencia-contrato.md` (§10).

---

## 9. Correção da premissa — Fase B (2026-12-09)

**Âmbito desta secção:** correcção documental feita na Fase B da missão de
correcção definitiva da F3.17
(`docs/forense-12x12/f3-17-correcao/fase-B-investigacao.md`). Nenhum código
de produção foi alterado; as afirmações corrigidas abaixo são substituídas
*in loco* nas secções indicadas e registadas aqui com antes/depois explícito.
Base de verificação da Fase B: branch
`fix/forense-12x12-implementacao-2026-12-09`, HEAD `f7201aa1`.

### 9.1 O bypass NÃO é exclusivo de retomada

| | Antes | Depois |
|---|---|---|
| Condição de disparo | "O bypass só dispara em reuso/retomada (banco pré-existente sem carimbo e com histórico); em execuções novas é inerte." (§6.1 F3; §6.4 C: "só dispara em reuso/retomada"; §9 de `evidencia-contrato.md`: "ativo apenas em reuso/retomada") | **O bypass dispara em qualquer abertura gerenciada de um banco pré-existente sem carimbo e com histórico — `experiments.create` (banco pré-semeado em `runs/<exp-novo>/world-knowledge.sqlite3`) e `experiments.resume`.** A condição é o estado do arquivo no momento da abertura, não o verbo da API. |
| Prova | A sonda B (§5) já demonstrava o create, mas as secções de síntese mantinham a formulação restritiva, contradizendo a própria evidência do dossiê. | Código: `_experiments_create` (`core_service.py:586-618`) e `_experiments_resume` (`:851-914`) chamam o mesmo `_new_session` (`:974`), que constrói o `WorldKnowledgeMemory` sempre com `allow_legacy_namespace_adoption=True` (`:984`). Sonda B (§5): create sobre banco pré-semeado devolve `ok=True` e grava o carimbo `exp-novo`. Teste do módulo 00-26 (`tests/test_core_service.py:215`): o mesmo gesto, na suíte. |
| O que se mantém | "Em execuções novas com diretório novo, o flag é inerte" — correcto, sem alteração. | — |

**Porque a formulação antiga era enganadora:** "reuso/retomada" foi lido
como "só quando se retoma", mas `experiments.create` sobre um diretório
pré-semeado é também reuso do arquivo — e é o gesto mais fácil de executar
por acidente (basta um arquivo copiado para `runs/<exp>/` antes do create).
A citação da consolidação-04 em §1.3 ("alcance do bypass restrito a
reuso/retomada") e em `evidencia-contrato.md` §4.3 mantém-se como citação,
com anotação de imprecisão.

### 9.2 HÁ um teste commitado que exercita o flag via `CoreService`

| | Antes | Depois |
|---|---|---|
| Afirmação | "Nenhum teste commitado exercita o flag via `CoreService`" (§3.3.1; `evidencia-testes-reproducao.md` §5.1) / "Não existe teste que exercite `allow_legacy_namespace_adoption=True` no caminho do `CoreService` com banco legado contaminado" (citação da comparativa, `evidencia-contrato.md` §4.2). | **Existe:** `tests/test_core_service.py:215`, `test_managed_world_knowledge_adopts_legacy_history_and_reopens_in_namespace` (regressão do módulo 00-26). Pré-semeia um banco legado com mensagem, chama `experiments.create` e `experiments.resume` via `CoreService.handle` e afirma a adopção como comportamento desejado. Executado na Fase B: 1 passed em 1,40 s. |
| Inventário | 4 testes tocavam a F3.17 (§3.1). | **5 testes.** A tabela §3.1 foi corrigida com a linha 5. |
| Lacuna real | "Falta um teste de create com banco legado pré-semeado." | O gesto já existe na suíte — a Fase C **inverte** o teste do 00-26 em vez de criar um novo. As lacunas reais passam a ser: (a) `experiments.resume` **directo** sobre banco legado (sem create prévio que adote); (b) teste de contaminação a jusante. |

### 9.3 O que NÃO muda

A regra violada, o ponto da violação (`core_service.py:984`), o mecanismo
(único `INSERT`, §2.5), os limites do bypass (banco já carimbado recusado
mesmo com o flag) e a ausência de teste de contaminação mantêm-se
exactamente como documentados. As correcções apertam o âmbito (create
incluído) e o inventário de testes (5.º teste encontrado); não alteram
nenhuma outra conclusão deste dossiê.

## 10. Estado pós-correção — Fases C–G (2026-12-09)

**Âmbito desta secção:** estado do dossiê após a correcção definitiva da
F3.17, registado na Fase G
(`docs/forense-12x12/f3-17-correcao/fase-G-regressao.md`). As secções §1–§9
descrevem o estado **anterior** à correcção (o bypass aberto, a premissa
corrigida na Fase B) e são preservadas como registo histórico; esta secção
é o estado actual. Base de verificação da Fase G: branch
`fix/forense-12x12-implementacao-2026-12-09`, HEAD `bd987208`.

### 10.1 Correcção aplicada

| Fase | Commit | Conteúdo |
|---|---|---|
| C | `3e32b162` | Remoção do bypass: parâmetro `allow_legacy_namespace_adoption` removido do `WorldKnowledgeMemory` por completo (assinatura, validações, guarda de arquivo único, atributo, condição de decisão — a rejeição passou a ser incondicional, `if has_history: raise ValueError(...)`); `CoreService._new_session` deixou de passar o flag. Regra oficial registada em `REGRAS_DO_PROJETO.md` §7. Mensagem de erro com prefixo estável + remediação (mover o banco para fora de `runs/<id>/` ou apagá-lo para começar limpo). |
| D | `3658c07a` | Inversão de T1 (PINNED → `test_f317_legacy_namespace_adoption_is_rejected`), T2 e T3 (reescrito: `TypeError` para o kwarg removido + rejeição incondicional); 7 testes novos do grupo A (matriz de namespace). |
| E | `af78feca` | Inversão de T4 (regressão do módulo 00-26 → `test_managed_world_knowledge_refuses_legacy_history_and_does_not_adopt_it`); 8 testes novos do grupo B (B.8–B.15: create/resume via `CoreService`, incluindo B.12 resume directo sobre legado e B.15 ausência de opção de adoção no fluxo gerenciado). |
| F | `bd987208` | 3 testes do grupo C (forma negativa: nenhum mecanismo de migração/adoção existe; a cópia não lava a proveniência) e 4 testes do grupo D (contaminação: isolamento de leitura, de disponibilidade e comportamental observável); D-5 pulado por definição (ver §10.3). |

**Provas de ausência de bypass (Fase G, re-executadas):**
`grep -rn "allow_legacy_namespace_adoption" src/` → **0 ocorrências**;
`grep -rn "WorldKnowledgeMemory(" src/` → exactamente **3 construções**
(`service/core_service.py:981`, `examples/run_a_to_b_population.py:589`,
`lab/storage_benchmark.py:52`), nenhuma com opção de adoção; único ponto
de escrita de `experiment_id` em `world_knowledge_metadata` continua a ser
o `INSERT` canónico (`world_knowledge.py:218`), que só executa sem
histórico. Nenhum outro banco de memória ganhou excepção equivalente
(ver §10.2). Nenhuma assinatura pública oferece opção oculta de reactivação
(B.15; ver §10.2).

### 10.2 O que a Fase G re-verificou (regressão, itens 23–28)

- **23 — PINNED invertido:** `test_f317_legacy_namespace_adoption_is_rejected`
  (`tests/test_fase_g_validacao_integrada.py:1062`) substitui o PINNED; a
  única menção restante a `PINNED` é a sua docstring, como registo
  histórico. Executado: **1 passed**.
- **24 — caminho `experiments.create`:** T4 invertido + B.8, B.9, B.10
  (create: banco novo, legado com histórico, outro experimento).
  Executados: **9 passed** (`-k "f317 or managed_world_knowledge"`,
  T4 + B.8–B.15).
- **25 — caminho `experiments.resume`:** B.11, B.12, B.13 (retomada
  legítima sem perda de dados; resume directo sobre legado; resume sobre
  banco alheio). Executados no mesmo conjunto: **9 passed**.
- **26 — outros bancos sem excepção equivalente:** inspeccionados todos os
  ficheiros de `src/neural_link_game/memory/` — `CollectiveMemory` usa o
  helper partilhado sem válvula (`ensure_experiment_namespace`, `:776`); o
  seu `allow_unscoped` só permite abrir **sem** `experiment_id`, nunca
  carimbar um banco legado com histórico; `PopulationMemoryManager`
  rejeita incondicionalmente com histórico (`population_memory.py:710-724`);
  `CollectiveExperienceDeposit` usa o helper partilhado (`:71`);
  `WorldKnowledgeMemory` fechado na Fase C; `learning_memory`,
  `semantic_memory`, `semantic_knowledge`, `integrity`, `decision` e
  `access_policy` não tratam `experiment_id` — não há onde esconder uma
  excepção. Testes de isolamento desses bancos rodados no conjunto dos
  módulos afectados (ver §10.4).
- **27 — chamadores de `WorldKnowledgeMemory`:** grep exaustivo confirma
  as mesmas 3 construções de produção da Fase B, nenhuma com opção de
  adoção; nenhum novo chamador de produção surgiu. As construções em
  `tests/` são todas sobre `tmp_path`, sem o kwarg removido (as únicas
  ocorrências do nome em testes são docstrings, o teste de `TypeError` do
  T3 e asserções de ausência do B.15/C-neg-1).
- **28 — sem opção oculta de reactivação:** assinaturas públicas
  inspeccionadas — `CoreService.handle`/`handle_json`,
  `_experiments_create`, `_experiments_resume`, `_new_session` e
  `WorldKnowledgeMemory.__init__` não têm parâmetro de adoção, nem
  `**kwargs` em `service/` ou `memory/`, nem leitura de variável de
  ambiente (`getenv`/`environ` ausentes nos dois módulos). O `handle` não
  rejeita parâmetros desconhecidos de nível superior: uma opção
  `"allow_legacy_namespace_adoption": True` passada ao create é
  silenciosamente **ignorada** (B.15) — ineficaz sobre banco legado
  (recusa mantida) e inócua sobre banco novo. B.15 executado: **passed**.

### 10.3 O que foi delimitado (não provado)

- **D-5 não testável:** não existe migração explícita implementada
  (decisão D-B3); não há ferramenta, função ou comando cuja conservação da
  origem se possa testar. O teste fica como `unittest.skip` em
  `tests/test_f317_migration_contamination.py` para que a lacuna apareça em
  cada execução da suíte. O contrato da migração futura (§6 da Fase F)
  continua a ser especificação não implementada.
- **Contaminação comportamental delimitada:** o D-4 compara 1 geração
  curta (`max_steps_per_episode=10`, população 2, semente fixa) num só mapa
  e num só regime (execução rápida, sem decisão por chat coletivo).
  Gerações longas, outros mapas/fases, populações maiores, execuções ao
  vivo (`experiments.live_*`) e o caminho de decisão por chat não foram
  comparados contra controle. A igualdade observada é forte para o regime
  testado, não é prova de ausência de influência em regimes não testados.
- **Contaminação histórica (antes do fecho):** o fecho impede adoções
  futuras; não desfaz adoções já ocorridas nem prova que nenhuma ocorreu em
  runs anteriores — não há log do caminho.
- **Outros bancos:** a Fase F cobre o `WorldKnowledgeMemory`; os
  bancos-irmãos já falhavam fechado antes do fecho e não foram re-testados
  para contaminação.
- **Leitura sem identidade:** a recusa não impede a leitura directa do
  banco legado sem `experiment_id` (política aditiva do módulo 00-05):
  um operador com acesso ao arquivo pode sempre lê-lo por SQLite. Provado
  é que nenhum experimento novo o recebe como seu — não que o arquivo seja
  ilegível.
- **F2-13 continua PARCIAL** e **"Invariante 3" continua sem definição
  localizada** — o fecho da F3.17 não fecha esses itens por si só.
- **Divergência D5 / decisão D-1: resolvidas pelo fecho** — módulo 00-26 e
  MASTER-PLAN §568 anotados com adendo datado na Fase G (o texto original
  é preservado; a correcção é o adendo). Os relatórios de consolidação de
  2026-12-08 permanecem como registos históricos do estado pré-correcção;
  não foram reescritos.

### 10.4 Testes dos módulos afectados (Fase G)

Ambiente: `~/workspace/nlg-musa-venv/bin/pytest` (pytest 9.2.0, Python
3.12.3), `PYTHONPATH=src`. 23 ficheiros (namespace, world_knowledge,
core_service, collective memory, cross-experiment memory, fase G,
migração/contaminação, population memory, experience deposit, evolução de
persistência): **316 passed, 1 skipped (D-5, por definição), 0 failed,
em 18,25 s**. A suíte completa é a Fase H — não rodada aqui.

