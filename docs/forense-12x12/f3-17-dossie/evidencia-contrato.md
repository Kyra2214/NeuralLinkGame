# FRENTE 1 — Contrato: a regra de namespace/isolamento que a F3.17 viola

**Âmbito:** investigação somente leitura. Repositório: worktree `~/workspace/nlg-f3-17-worktree`, HEAD `9b8b96d7` (branch `fix/forense-12x12-implementacao-2026-12-09`, base main `04fd932d`). Nada foi alterado no worktree.
**Data da investigação:** 2026-12-09.
**Objeto:** regressão F3.17 — `allow_legacy_namespace_adoption=True` no `CoreService`, que dispensa, no fluxo gerenciado, a regra de namespace criada pela própria branch de correção.

---

## 1. A regra, na sua formulação canónica (código)

### 1.1. Guarda partilhada — `src/neural_link_game/memory/experiment_namespace.py:25-64`

A regra existe como código executável no helper partilhado `ensure_experiment_namespace()`. Docstring, linha 25:

> "Persiste o namespace e rejeita divergência ou marcação retroativa de histórico."

Regra 1 — banco já marcado por outro experimento é rejeitado (`experiment_namespace.py:38-45`):

> "Banco de memória já pertence a outro experimento; não é permitido reutilizá-lo sem o namespace correto."

Regra 2 — banco legado com histórico NÃO pode receber `experiment_id` retroativamente (`experiment_namespace.py:58-63`):

> "Banco legado com histórico não pode receber experiment_id retroativamente; use um banco isolado."

O que a guarda verifica como "histórico" (`experiment_namespace.py:6-17`): tabelas `discoveries`, `discovery_evidence`, `validation_history`, `discovery_reward_claims`, `archive_cursor`, `archive_operations`, `context_aggregates`, `context_aggregate_batches`, `discrete_events`. **Não há parâmetro de exceção nesta função** — a rejeição é incondicional quando há histórico sem marcador.

### 1.2. A mesma regra, replicada no `WorldKnowledgeMemory` — `src/neural_link_game/memory/world_knowledge.py:201-242`

Docstring de `_ensure_experiment_namespace()` (`world_knowledge.py:205`):

> "Impede abrir um acervo marcado por outro experimento ou sem identidade."

Regra 1 — outro experimento (`world_knowledge.py:207-210`):

> "Banco de conhecimento já pertence a outro experimento; não é permitido reutilizá-lo sem o namespace correto."

Regra 2 — adoção retroativa (`world_knowledge.py:222-226`), **esta é a guarda que a F3.17 desliga**:

```python
if has_history and not self.allow_legacy_namespace_adoption:
    raise ValueError(
        "Banco legado com histórico não pode receber experiment_id "
        "retroativamente; use um banco isolado."
    )
```

"Histórico" aqui (`world_knowledge.py:213-221`): linhas em `cell_observations`, `collective_messages` ou `world_knowledge_operations`. Com o flag ligado, em vez de rejeitar, o código carimba o banco (`world_knowledge.py:227-230`, `INSERT ... ON CONFLICT DO NOTHING`).

O flag é opt-in com default `False` (`world_knowledge.py:130`):

```python
allow_legacy_namespace_adoption: bool = False,
```

e tem duas pré-condições próprias (`world_knowledge.py:136-138` e `155-161`): exige `experiment_id` explícito e exige um único arquivo para conhecimento e chat (não permite banco de chat separado).

### 1.3. A mesma regra nos outros bancos — sem nenhuma válvula equivalente

- `PopulationMemoryManager` — `src/neural_link_game/memory/population_memory.py:710-724`: rejeita outro experimento ("Banco de memória já pertence a outro experimento; não é permitido reutilizá-lo sem o namespace correto.") e rejeita adoção retroativa com histórico em `knowledge_records`, `knowledge_evidence`, `consolidation_batches` ou arquivos `individual-*.sqlite3` ("Banco legado com histórico não pode receber experiment_id retroativamente; use um diretório isolado."). **Não existe parâmetro `allow_legacy_namespace_adoption` neste banco.**
- `CollectiveMemory` — `src/neural_link_game/memory/collective_memory.py:776`: chama o helper partilhado `ensure_experiment_namespace(connection, self.experiment_id)` (importado na linha 22). O seu próprio flag é outro (`allow_unscoped`, linhas 155/189-202: "ferramenta de operador / teste"), não uma adoção legada. **Grep por `allow_legacy` em `collective_memory.py`, `experience_deposit.py` e `experiment_artifacts.py` retorna vazio.**
- `CollectiveExperienceDeposit` — `src/neural_link_game/memory/experience_deposit.py:71`: também usa o helper partilhado, sem válvula de adoção.

**Conclusão parcial:** a regra é aplicada sem exceção em `CollectiveMemory`, `PopulationMemoryManager`, `CollectiveExperienceDeposit` e no helper partilhado. Só o `WorldKnowledgeMemory` tem a válvula — e só o `CoreService` a liga.

---

## 2. O ponto da violação — `src/neural_link_game/service/core_service.py:978-985` (HEAD atual)

Em `CoreService._new_session()`, construção do `WorldKnowledgeMemory` do fluxo gerenciado:

```python
world_knowledge = WorldKnowledgeMemory(
    run_root / "world-knowledge.sqlite3",
    experiment_id=experiment_id,
    allow_legacy_namespace_adoption=True,
)
```

É o **único** `allow_legacy_namespace_adoption=True` em `src/` (confirmado por grep; ver também `audit-notes/consolidation-2026-12-08/consolidacao-04-integracao-manus-musa.md:103`). Os demais bancos construídos no mesmo `_new_session()` recebem só `experiment_id` (`core_service.py:943-975`: `FileGenerationCheckpointRepository`, `EpisodeMemoryRepository`, `CollectiveMemory`, `CollectiveExperienceDeposit`).

**Nota de deriva de linhas:** as auditorias de 2026-12-08 citam `core_service.py:971` para este flag; no HEAD atual (`9b8b96d7`) ele está na linha **984**. O conteúdo é o mesmo; só a numeração mudou. A guarda em `world_knowledge.py:222-230` mantém a numeração citada nas auditorias.

---

## 3. Origem documental da regra (audit-notes, módulos 00-05 e 00-06)

### 3.1. Primeira formulação — `audit-notes/module-00-05-memory-experiment-isolation.md:7`

> "Memórias legadas sem namespace continuam suportadas para não alterar silenciosamente experimentos históricos. Porém, um banco já marcado com `experiment_id` exige a mesma identidade; abrir sem identidade ou com outro experimento falha. **Não é permitido anexar uma identidade retroativamente a um banco legado que já tenha histórico no heritage ou slots individuais.**"

O que a regra exige aqui: (a) quem deve ser isolado de quem — cada experimento do seu próprio acervo de memória (herança, chat, slots, registros); um chamador não pode apontar outro experimento para o mesmo acervo; (b) quando a adoção legada seria permitida — **nunca, se houver histórico**; bancos legados *sem* histórico continuam suportados (política aditiva: chamadas sem `experiment_id` continuam funcionando em diretórios legados sem marcador); (c) exceções documentadas — **nenhuma** neste documento. A limitação declarada (linhas finais) é que a proteção se aplica ao `PopulationMemoryManager`, não a construtores isolados.

### 3.2. Extensão ao `WorldKnowledgeMemory` — `audit-notes/module-00-06-memory-access-namespace.md:13`

> "- rejeita anexar identidade retroativamente a banco legado com histórico;"

Mesma regra, agora aplicada ao `WorldKnowledgeMemory` (que passa a aceitar `experiment_id` opcional e a gravar/validar o namespace). Nenhuma exceção documentada.

### 3.3. Reafirmação tardia (módulos 35–38) — `audit-notes/musa-comparative-findings-2026-12-08/module-36-cross-experiment-memory.md:76`

> "- histórico legado não ganha namespace retroativamente;"

Teste correspondente: `tests/test_musa_cross_experiment_memory.py` ("histórico legado não ganha namespace retroativamente", 6 testes). Esta é a formulação mais recente da regra encontrada no repo — e continua sem exceção.

---

## 4. A formulação da regra na auditoria comparativa (o registro da F3.17)

### 4.1. Definição da regressão — `audit-notes/consolidation-2026-12-08/RELATORIO-FINAL-AUDITORIA-COMPARATIVA.md:169` (§7)

> "**F3.17 — bypass de adoção retroativa de namespace no `CoreService`** (commit `c85e087d`, `allow_legacy_namespace_adoption=True`). A branch criou a regra "banco legado com histórico não pode receber `experiment_id` retroativamente" e, no mesmo movimento, abriu uma exceção explícita nela no fluxo gerenciado. Conhecimento de um experimento anterior pode ser re-etiquetado como pertencente ao experimento atual e passar a alimentar indivíduos dele — contaminação cruzada com carimbo de legitimidade. Escopo restrito (só `WorldKnowledgeMemory`, só via `CoreService`), sem teste de contaminação."

Recomendação P0 correspondente (`RELATORIO-FINAL-AUDITORIA-COMPARATIVA.md:218`):

> "3. **Fechar a regressão F3.17 (P0).** Remover `allow_legacy_namespace_adoption=True` do `CoreService` ou documentá-la como migração explícita com teste de contaminação — não como flag silenciosa no caminho gerenciado."

### 4.2. Análise detalhada — `audit-notes/consolidation-2026-12-08/03-autonomia-planejamento-generalizacao.md:270-278` (§8)

> "**Arquivo/função.** `memory/world_knowledge.py`, `_ensure_experiment_namespace()` (branch ~205–240), commit `c85e087d` ("Bind managed world knowledge to experiment namespace"); `service/core_service.py`, `_new_session()` — `WorldKnowledgeMemory(..., experiment_id=experiment_id, allow_legacy_namespace_adoption=True)`."
>
> "**Comportamento.** A regra geral da branch é: banco com histórico e sem marcação **não pode** receber `experiment_id` retroativamente ("use um banco isolado") — aplicada em `CollectiveMemory`, `PopulationMemoryManager` e `experiment_namespace.py`. Mas `WorldKnowledgeMemory` aceita a flag `allow_legacy_namespace_adoption`, e o `CoreService` — o fluxo gerenciado principal — a liga (`True`). Com ela, um banco legado com histórico é **carimbado retroativamente** com o `experiment_id` da sessão (`world_knowledge.py:224-240`: se `has_history and not allow_legacy...: raise`, caso contrário `INSERT ... ON CONFLICT DO NOTHING`)."
>
> "**Por que é regressão e não só lacuna.** Antes da branch, não havia namespace — portanto não havia regra a violar. A branch criou a regra e, no mesmo movimento, abriu uma exceção explícita nela no caminho gerenciado, sem que o módulo correspondente (00-26) ou o MASTER-PLAN justifiquem por que o `WorldKnowledgeMemory` do serviço merece a exceção que os outros bancos não têm. O efeito prático: conhecimento de um experimento anterior pode ser re-etiquetado como pertencente ao experimento atual e passar a alimentar indivíduos dele — contaminação cruzada com carimbo de legitimidade. Escopo restrito (só `WorldKnowledgeMemory`, só via `CoreService`), mas é uma regressão introduzida pela branch contra o invariante 3 que ela mesma se propôs a fechar."
>
> "**Teste.** Não existe teste que exercite `allow_legacy_namespace_adoption=True` no caminho do `CoreService` com banco legado contaminado — os testes de fronteira cobrem a rejeição, não a exceção."

**[Corrigido na Fase B — ver `F3-17-DOSSIE.md` §9.2:]** esta afirmação da
comparativa está refutada: o teste de regressão do módulo 00-26
(`tests/test_core_service.py:215`,
`test_managed_world_knowledge_adopts_legacy_history_and_reopens_in_namespace`)
exercita o flag via `CoreService` (`experiments.create` + `experiments.resume`
sobre banco legado pré-semeado) e afirma a adopção como comportamento
desejado. O que continua sem teste é o `resume` directo sobre legado e a
contaminação a jusante.

**Referência não resolvida:** o "invariante 3" invocado na última frase não foi localizado — grep por "invariante 3" em todo o repo (`.md` e código) não devolve nenhuma definição. O que existe é o item de auditoria **F2-13 — "Isolamento entre experimentos (lado memória)"** (`audit-notes/consolidation-2026-12-08/02-memoria-decisao-aprendizagem.md:50`, status **PARCIAL**: "Guardas de namespace em todos os bancos de memória; mas `experiment_id` é opcional e há válvulas `allow_legacy*`"). Não se pode afirmar que "invariante 3" = F2-13; regista-se apenas que a definição não foi encontrada nos documentos pesquisados.

### 4.3. Outras frentes de consolidação que confirmam a mesma leitura

- `audit-notes/consolidation-2026-12-08/01-vazamento-B-sensores-sanitizacao.md:166`: "4. **Escape hatch no namespace gerenciado.** `_new_session()` usa `allow_legacy_namespace_adoption=True` (`service/core_service.py:968-972`): um banco legado com histórico pode ser carimbado retroativamente com o `experiment_id` da sessão. O risco prático é baixo (o diretório é `runs/<experiment_id>/`), mas a garantia "banco de outro experimento é rejeitado" tem uma exceção explícita no caminho gerenciado."
- `audit-notes/consolidation-2026-12-08/02-memoria-decisao-aprendizagem.md:366`: "3. **Válvulas `allow_legacy*` como superfície de contorno do isolamento.** `allow_legacy=True` e `allow_legacy_namespace_adoption=True` são parâmetros legítimos de migração, mas transformam a guarda de namespace (F2-13) numa política opt-in por chamada. O `CoreService` já usa as duas válvulas no fluxo principal. Sem um teste ou uma métrica de "quantas aberturas usaram a válvula", o isolamento pode degradar silenciosamente para o estado da main." (Ver também `:230`, `:355`, `:392`, `:416` — mesma avaliação; e a distinção: `allow_legacy=True` é válvula **distinta**, de leitura de checkpoints/episódios legados, não de adoção de namespace.)
- `audit-notes/consolidation-2026-12-08/consolidacao-04-integracao-manus-musa.md:90-117` (§2, revalidação): veredicto "PRESENTE E ABERTA — revalidada com arquivo:linha"; "O flag é o **único** `allow_legacy_namespace_adoption=True` em `src/`; o default do parâmetro é `False` (`world_knowledge.py:130`). Nenhum módulo 01–20 o tocou."; "Alcance do bypass: o flag só é relevante no caso de reuso/retomada — quando `runs/<experiment_id>/world-knowledge.sqlite3` já existe com histórico e sem marcador [...]. Em execuções novas com diretório novo, o flag é inerte." **[Corrigido na Fase B — ver `F3-17-DOSSIE.md` §9.1: a formulação "só reuso/retomada" é imprecisa; o bypass também dispara em `experiments.create` com banco pré-semeado. A condição real é qualquer abertura gerenciada de banco pré-existente sem carimbo com histórico.]**; "O banco atingido é exatamente o banco coletivo: `WorldKnowledgeMemory` guarda `collective_messages` (chat coletivo) e `cell_observations` (observações espaciais)".
- `audit-notes/consolidation-2026-12-08/consolidacao-03-integracao.md:101` e `:155` (C-3): F3.17 registada como "CONTRADIÇÃO pré-existente", fora do escopo A–H, "nem corrigido nem agravado pela integração".
- `audit-notes/musa-comparative-findings-2026-12-08/module-20-data-boundary-audit.md:128` e `:255-256`: "Regressão F3.17 | `service/core_service.py:971`, `memory/world_knowledge.py:222–230` | **ABERTA, revalidada** — `allow_legacy_namespace_adoption=True` continua presente; fora do escopo A–H, precisa de decisão separada do usuário".

---

## 5. A versão concorrente: a justificação do módulo 00-26 e do MASTER-PLAN

### 5.1. O módulo que criou a exceção — `audit-notes/module-00-26-managed-world-knowledge-experiment-namespace.md:17`

> "A chamada gerenciada ativa `allow_legacy_namespace_adoption=True` apenas para o banco único em `runs/<experiment_id>/world-knowledge.sqlite3`. A identidade vem do contexto canônico do serviço, não do conteúdo arbitrário da memória."

E na secção "Auditoria" do mesmo ficheiro:

> "A aplicação simples do construtor vinculado não seria compatível com todos os dados gerenciados existentes: o verificador rejeita, corretamente, adicionar identidade retroativamente a um banco legado com histórico. Como versões anteriores do `CoreService` criavam esses bancos sem marcador, a correção precisou distinguir essa migração confiável e aditiva dos usos standalone ou externos que não têm o mesmo contexto canônico."

E na secção "Correção":

> "- A adoção acrescenta somente `experiment_id` em `world_knowledge_metadata`, sem reescrever, descartar ou misturar observações e mensagens."

O relatório do módulo 00-26 **não menciona contaminação entre experimentos** nem regista a exceção como risco; o seu teste de regressão ("cria uma sessão sobre um banco legado com mensagem, confirma a preservação da mensagem e a gravação do namespace") consagra a adoção como comportamento desejado. Testes focados: 39 passed; suíte: 2.312 passed.

### 5.2. MASTER-PLAN — `audit-notes/MASTER-PLAN-consolidated-architecture-audit-2026-12-07.md:568` (§10, módulo 0.26)

> "O módulo 0.26 conectou `CoreService._new_session()` à identidade canônica: `WorldKnowledgeMemory` recebe `experiment_id` na criação e na retomada. Para não bloquear bancos gerenciados anteriormente sem marcador nem descartar seus dados, o serviço usa um opt-in restrito de adoção do legado no arquivo único `runs/<experiment_id>/world-knowledge.sqlite3`. O opt-in exige identidade explícita, não permite banco de chat separado e apenas acrescenta o marcador; o modo padrão continua rejeitando associação retroativa de banco com histórico, e namespaces existentes incompatíveis continuam falhando. A gravação do marcador não substitui namespace concorrente."

O MASTER-PLAN **não regista a F3.17 como problema** — divergência D5 registada em `audit-notes/consolidation-2026-12-08/consolidacao-04-integracao-manus-musa.md:175` ("Omite a regressão. O mesmo opt-in é a regressão F3.17 (comparativa §7), revalidada aberta (§2). O plano não a registra como problema nem como risco.") e D-1 (`:223`: decisão pendente de maior prioridade).

---

## 6. Conflitos explícitos entre as versões da regra

### Conflito C1 — A regra proíbe sem exceção; o módulo 00-26 / MASTER-PLAN apresentam a exceção como decisão deliberada e restrita

- **Versão A (regra):** módulos 00-05 (`module-00-05-memory-experiment-isolation.md:7`) e 00-06 (`module-00-06-memory-access-namespace.md:13`), código (`experiment_namespace.py:58-63`, `world_knowledge.py:222-226`, `population_memory.py:720-724`) e reafirmação no módulo 36 (`module-36-cross-experiment-memory.md:76`): **banco legado com histórico não pode receber `experiment_id` retroativamente — sem exceção documentada**.
- **Versão B (exceção):** módulo 00-26 (`module-00-26-managed-world-knowledge-experiment-namespace.md:17`) e MASTER-PLAN (`MASTER-PLAN-...:568`): o opt-in é "restrito", "migração confiável e aditiva", justificado por "não bloquear bancos gerenciados anteriormente sem marcador nem descartar seus dados".
- **O que decide o conflito no código:** a Versão B vence na prática, mas só para o `WorldKnowledgeMemory` via `CoreService` — porque `core_service.py:984` liga o flag. A restrição alegada ("apenas para bancos gerenciados anteriormente") **não é verificada pelo código**: `_ensure_experiment_namespace()` (`world_knowledge.py:201-242`) não distingue um banco criado por uma versão anterior do `CoreService` de qualquer outro banco legado sem marcador colocado em `runs/<experiment_id>/world-knowledge.sqlite3`; a única barreira é o caminho do diretório. A alegação "apenas acrescenta o marcador, sem misturar observações e mensagens" é literalmente verdadeira sobre a escrita, mas omite o efeito de leitura: o histórico antigo passa a ser servido como conhecimento do novo experimento (provado pelo teste PINNED da Fase G, §7 abaixo). Nenhum dos dois documentos (00-26, MASTER-PLAN) justifica por que o `WorldKnowledgeMemory` merece a exceção que os outros bancos não têm — ponto registado pela comparativa (`03-autonomia-...:276`).

### Conflito C2 — "Legado sem namespace continua suportado" vs. "legado com histórico não pode ser adotado"

Não é uma contradição real, mas uma distinção que os documentos nem sempre explicitam: o módulo 00-05 permite **usar** bancos legados sem identidade (chamadas sem `experiment_id` continuam funcionando), mas proíbe **anexar-lhes uma identidade retroativamente** quando têm histórico. A F3.17 viola a segunda metade, não a primeira. A confusão entre as duas metades é o que torna a justificação do 00-26 ("não bloquear bancos gerenciados anteriormente") plausível à primeira leitura: o que a regra exige para esses bancos é usá-los sem identidade ou isolá-los — não re-etiquetá-los.

### Conflito C3 — Números de linha divergentes entre auditorias e HEAD atual

As auditorias de 2026-12-08 citam `service/core_service.py:971`; no HEAD `9b8b96d7` o flag está em `:984`. Conteúdo idêntico; deriva apenas de inserções posteriores no ficheiro. `world_knowledge.py:222-230` é estável entre as auditorias e o HEAD atual. (A consolidação-01 cita `:968-972`, a mesma região na numeração da época.)

---

## 7. Revalidação da F3.17 na missão forense 12×12 (Fase G)

`docs/forense-12x12/fase-G-validacao-integrada.md:189-206` (§5):

> "- **F3.17 — regressão aberta, revalidada presente nesta fase.** Sonda executada (ver `test_f317_legacy_namespace_adoption_bypass_still_open_PINNED`): um banco `WorldKnowledgeMemory` legado (com histórico, SEM carimbo de experimento) é recusado sem o flag ("não pode receber experiment_id retroativamente") e RE-CARIMBADO com o flag (`allow_legacy_namespace_adoption=True`, como faz `CoreService._new_session`, `core_service.py:984`) — o histórico antigo (agente `agente-antigo`, episódio `ep-antigo`) fica legível como conhecimento do novo experimento (`exp-novo`), com o carimbo substituído. Âmbito verificado: o bypass só vale para bancos SEM carimbo (um banco já carimbado com outro experimento é recusado mesmo COM o flag) e só para `WorldKnowledgeMemory` (a `CollectiveMemory` não tem o flag). O teste fixa o comportamento atual para que o fecho da regressão tenha de o inverter. Decisão de fecho continua pendente do usuário (remover o flag do `CoreService` ou documentá-lo como migração explícita com teste de contaminação), como registado nas auditorias de 2026-12-08."

Teste: `tests/test_fase_g_validacao_integrada.py:1062`, `test_f317_legacy_namespace_adoption_bypass_still_open_PINNED` — fixa o comportamento atual (rejeição sem flag; re-carimbagem e leitura do histórico antigo com flag) para que o fecho tenha de inverter as asserções. As fases A–F limitam-se a registar "F3.17 continua aberta (fora do escopo desta fase / pendência herdada)" (`fase-C:303`, `fase-D:322`, `fase-E:329`, `fase-F:344`).

---

## 8. O que NÃO foi encontrado

- **`REGRAS_DO_PROJETO.md` não contém a regra.** Grep por `namespace`, `experiment_id` e `isolamento` devolve **0 ocorrências** neste ficheiro. A regra de namespace por experimento vive apenas no código (`experiment_namespace.py`, `world_knowledge.py`, `population_memory.py`, `collective_memory.py`) e nas notas de auditoria — não no documento de regras do projeto. (A única ocorrência de "legado" em `REGRAS_DO_PROJETO.md` é sobre o modo `"radius"` do objetivo REACH, sem relação.)
- **Nenhum documento define quando a adoção legada seria permitida** para além da justificação do módulo 00-26 / MASTER-PLAN ("bancos gerenciados anteriormente sem marcador", "não descartar seus dados"). Não há critério de elegibilidade (ex.: prova de proveniência, janela temporal, migração explícita com registo) nem teste de contaminação em nenhum documento pesquisado.
- **"Invariante 3" sem definição localizada** (ver §4.2).
- `docs/DECISIONS.md` e `docs/ENGINE.md` não contêm formulação da regra de namespace (grep sem ocorrências relevantes; `docs/ENGINE.md` menciona `experiment_id` apenas em exemplos de uso e em regras não relacionadas).

---

## 9. Síntese — a regra violada, em uma frase, com fontes

**Regra:** um banco de memória com histórico e sem marcador de experimento **não pode receber `experiment_id` retroativamente**; deve-se usar um banco isolado — e um banco já marcado por outro experimento não pode ser reutilizado com outra identidade.

- Texto exato (código): "Banco legado com histórico não pode receber experiment_id retroativamente; use um banco isolado." — `src/neural_link_game/memory/experiment_namespace.py:61-62` (helper partilhado, sem exceção); `src/neural_link_game/memory/world_knowledge.py:224-225`; `src/neural_link_game/memory/population_memory.py:723-724` (variante: "use um diretório isolado").
- Texto exato (documento): "Não é permitido anexar uma identidade retroativamente a um banco legado que já tenha histórico no heritage ou slots individuais." — `audit-notes/module-00-05-memory-experiment-isolation.md:7`.
- **Quem deve ser isolado de quem:** cada experimento do seu próprio acervo (herança, chat coletivo, observações de células, slots individuais, registros); conhecimento de um experimento anterior não pode passar a alimentar indivíduos do experimento atual.
- **Quando a adoção legada seria permitida:** segundo a regra, **nunca com histórico**; bancos legados sem histórico podem continuar a ser usados sem identidade (política aditiva). A única "permissão" documentada é a exceção do módulo 00-26/MASTER-PLAN (§5), que o código aplica sem verificar proveniência.
- **Violação (F3.17):** `src/neural_link_game/service/core_service.py:984` liga `allow_legacy_namespace_adoption=True` na construção do `WorldKnowledgeMemory` do fluxo gerenciado, desligando a guarda de `world_knowledge.py:222-226` — o único bypass de isolamento sem teste de contaminação, específico do banco coletivo, ativo em qualquer abertura gerenciada de banco pré-existente sem carimbo com histórico (`experiments.create` com banco pré-semeado e `experiments.resume`) **[corrigido na Fase B — ver `F3-17-DOSSIE.md` §9.1; antes: "ativo apenas em reuso/retomada"]**.
- **Fecho proposto (não decidido):** remover o flag do `CoreService`, ou documentá-lo como migração explícita com teste de contaminação — `RELATORIO-FINAL-AUDITORIA-COMPARATIVA.md:218`; decisão pendente do usuário (D-1, `consolidacao-04-integracao-manus-musa.md:223`).

---

## 10. Índice de fontes (arquivo:linha)

| # | Fonte | Linhas | Papel |
|---|-------|--------|-------|
| 1 | `src/neural_link_game/memory/experiment_namespace.py` | 25, 38-45, 58-63 | Regra canónica em código (helper partilhado, sem exceção) |
| 2 | `src/neural_link_game/memory/world_knowledge.py` | 130, 136-138, 155-161, 205, 207-210, 222-230 | Guarda que a F3.17 desliga; default `False` do flag |
| 3 | `src/neural_link_game/memory/population_memory.py` | 710-724 | Regra no `PopulationMemoryManager`, sem válvula |
| 4 | `src/neural_link_game/memory/collective_memory.py` | 22, 155, 776 | Regra via helper partilhado; sem válvula de adoção |
| 5 | `src/neural_link_game/memory/experience_deposit.py` | 18, 71 | Regra via helper partilhado; sem válvula |
| 6 | `src/neural_link_game/service/core_service.py` | 978-985 (flag em :984) | Ponto da violação |
| 7 | `audit-notes/module-00-05-memory-experiment-isolation.md` | 7 | Primeira formulação documental da regra |
| 8 | `audit-notes/module-00-06-memory-access-namespace.md` | 13 | Extensão da regra ao `WorldKnowledgeMemory` |
| 9 | `audit-notes/module-00-26-managed-world-knowledge-experiment-namespace.md` | 17 | Justificação da exceção (versão concorrente) |
| 10 | `audit-notes/MASTER-PLAN-consolidated-architecture-audit-2026-12-07.md` | 568 | Versão concorrente no plano; omite F3.17 (D5) |
| 11 | `audit-notes/consolidation-2026-12-08/RELATORIO-FINAL-AUDITORIA-COMPARATIVA.md` | 169, 218 | Definição da F3.17; recomendação P0 de fecho |
| 12 | `audit-notes/consolidation-2026-12-08/03-autonomia-planejamento-generalizacao.md` | 42, 270-278, 303 | Análise detalhada; "invariante 3" sem definição localizada |
| 13 | `audit-notes/consolidation-2026-12-08/01-vazamento-B-sensores-sanitizacao.md` | 166, 217 | "Escape hatch no namespace gerenciado"; risco prático baixo |
| 14 | `audit-notes/consolidation-2026-12-08/02-memoria-decisao-aprendizagem.md` | 50, 230, 355, 366, 392, 416 | F2-13 PARCIAL; válvulas `allow_legacy*` como contorno |
| 15 | `audit-notes/consolidation-2026-12-08/consolidacao-04-integracao-manus-musa.md` | 90-117, 175, 223, 244-246 | Revalidação; D5; D-1 (decisão pendente) |
| 16 | `audit-notes/consolidation-2026-12-08/consolidacao-03-integracao.md` | 101, 155 | C-3: contradição pré-existente |
| 17 | `audit-notes/musa-comparative-findings-2026-12-08/module-20-data-boundary-audit.md` | 128, 255-256 | F3.17 aberta, revalidada |
| 18 | `audit-notes/musa-comparative-findings-2026-12-08/module-36-cross-experiment-memory.md` | 76 | Reafirmação mais recente da regra |
| 19 | `docs/forense-12x12/fase-G-validacao-integrada.md` | 189-206 | Revalidação Fase G; âmbito do bypass |
| 20 | `tests/test_fase_g_validacao_integrada.py` | 1062 | Teste PINNED que fixa o comportamento atual |
| 21 | `REGRAS_DO_PROJETO.md` | — (0 ocorrências) | **Ausência:** a regra não está no documento de regras |
| 22 | `audit-notes/consolidation-2026-12-08/consolidacao-04-adversarial-def.md` | 381 | F3.17 fora de escopo, não re-testada |
