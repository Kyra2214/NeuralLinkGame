# Auditoria independente — Módulo 5: descoberta global, memória e conhecimento

**Repositório:** `Kyra2214/NeuralLinkGame`
**Branch de auditoria:** `audit/second-independent-2026-12-06`
**Código auditado:** `8b27be2dad716c8d9240c71eeb4e62854f3f193d`; a árvore de `src/` e `tests/` no checkout documental coincide com essa base.
**Checkout antes do Módulo 5:** `65d533e590234cda2cc7ef612eafd59ebde655c4`; `HEAD`, upstream e SHA de `origin/audit/second-independent-2026-12-06` coincidiam, árvore limpa.
**Escopo:** identidade e validação de descobertas globais; mapa individual e herança; mensagens coletivas; armazenamento/consulta de conhecimento semântico e espacial; persistência e round-trip dos dados de conhecimento. Checkpoints e recuperação global de execução permanecem no Módulo 8.
**Restrições:** nenhuma alteração de produção, testes, regras ou configuração. As sondas usaram diretórios temporários; não houve correção, merge ou alteração de commits prévios.

## Status e conclusão executiva

**Status: PARCIALMENTE CONFORME.** Os fluxos de descoberta espacial global, evidência independente, autoria/recompensa e herança espacial foram corroborados por inspeção, testes e sondas focadas. A memória espacial persiste com particionamento por mapa/camada e há exportação/importação portátil. Foram reproduzidos três riscos no uso de caminhos semânticos e de chat: agregação por assinatura arredondada sem escopo de fase/experimento; interpretação de mensagem recebida sem validação ou aceite do destinatário; e releitura de mensagens antigas por um leitor genérico que começa no cursor zero quando TTL não foi configurado.

Os três riscos são delimitados: o executor A→B exige diretório de memória vazio por experimento, usa armazenamento individual, posiciona o cursor do chat no nascimento e configura TTL. Portanto, não afirmo vazamento cross-experiment nem replay antigo na configuração A→B examinada. Ainda assim, o comportamento da API genérica é real e o caminho de interpretação semântica é alcançável no `EpisodeRunner`; o impacto em campanhas longas não foi medido. Nenhuma dessas ressalvas justifica declarar conformidade integral.

## Identidade do estado e comandos executados

Verificação de estado, com `git fetch origin` concluído antes da auditoria:

```text
git branch --show-current
# audit/second-independent-2026-12-06
git status --short --branch
# ## audit/second-independent-2026-12-06...origin/audit/second-independent-2026-12-06
git rev-parse HEAD
# 65d533e590234cda2cc7ef612eafd59ebde655c4
git rev-parse '@{upstream}'
# 65d533e590234cda2cc7ef612eafd59ebde655c4
git ls-remote origin refs/heads/audit/second-independent-2026-12-06
# 65d533e590234cda2cc7ef612eafd59ebde655c4
```

Comparação: `git diff --quiet 8b27be2dad716c8d9240c71eeb4e62854f3f193d HEAD -- src tests` — código/testes sem diferenças na revisão documental atual. `rg -n`/`nl -ba` foram usados para inspecionar rotas, chamadas, contratos e linhas citadas abaixo.

## Descoberta global e herança espacial

`CollectiveMemory._record_identity()` remove o contexto de decisão somente para `spatial-cell:*`, mantendo identidade canônica por `phase_id`, `phase_revision` e célula (`src/neural_link_game/memory/collective_memory.py:35-58`). A descoberta semântica não espacial continua contextualizada. A elegibilidade de evidência independente exige state/action/consequence preenchidos (`:65-87`, `:333-379`); a promoção compara `individual_id` distintos (`:456-495`) e protege a reivindicação ao primeiro autor elegível. Os testes de descoberta global, integração e feedback foram aprovados. Não foi reproduzido neste caminho o histórico MEM-01/MEM-02.

O mapa individual trata herança como conhecimento, não como visita; registrar uma visita própria incrementa a contagem sem apagar a origem inicial. A sonda e os testes confirmaram que uma célula herdada permanece conhecida, que chat só ingressa no mapa espacial quando aceito, que mapas de objetos/vidas diferentes são independentes e que a composição A→B seleciona a linhagem. Herança afeta a novidade individual, não força rota. O teste avô→pai→filho e os testes de mapa passaram. O isolamento foi examinado por IDs/diretórios e testes focados, não por uma campanha completa com dois experimentos concorrentes.

## Achados novos

### A18 — Agregado semântico por assinatura arredondada não codifica fase/revisão/experimento

**Severidade:** Baixa (condicional).
**Classificação:** Reproduzido como exposição da API; violação de isolamento entre experimentos não demonstrada no executor A→B.

`SemanticMemory.signature()` arredonda cada valor observado a uma casa decimal (`src/neural_link_game/memory/semantic_memory.py:87-93`). `record_outcome()` grava `context_hash`, indivíduo, geração, episódio, tick e reward, sem identificador de fase/revisão/experimento (`:188-222`). `query()` recupera o agregado apenas pelo hash e não aceita escopo adicional (`:112-146`). Uma sonda com diretório temporário registrou reward `+4` para `(0.11, 0.21, 0.31)`, reabriu o banco e consultou `(0.14, 0.24, 0.34)`; as assinaturas coincidiram após arredondamento e a consulta retornou `evidence_count=1`, `mean_reward=4.0`, `positive_rate=1.0`.

**Impacto condicional:** estados exatos diferentes que caiam no mesmo bucket compartilham o agregado. Se o mesmo banco for deliberadamente reutilizado entre fases/experimentos, a consulta não consegue separá-los. No A→B auditado, a memória é por indivíduo/linhagem e `main` recusa diretório de memória já contendo dados (`run_a_to_b_population.py:245-261, 491-500`); não foi comprovado cruzamento entre experimentos nesse caminho. Também não foi estabelecido que a distinção entre esses valores exatos represente necessariamente uma fronteira semântica que o projeto deva preservar.

**Sonda independente reproduzível:**

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from neural_link_game.memory.semantic_memory import SemanticMemory

with TemporaryDirectory() as td:
    path = Path(td) / "semantic.sqlite3"
    source = SemanticMemory(path)
    source.record_outcome(
        observation=(0.11, 0.21, 0.31), reward=4,
        individual_id="life-a", generation=0, episode_id="phase-a", tick=1,
    )
    reopened = SemanticMemory(path)
    print(SemanticMemory.signature((0.11, 0.21, 0.31)) ==
          SemanticMemory.signature((0.14, 0.24, 0.34)))
    print(reopened.query((0.14, 0.24, 0.34)))
# True
# {'evidence_count': 1, 'mean_reward': 4.0, 'positive_rate': 1.0, ...}
```

### A19 — Mensagem semântica recebida é interpretada sem validação/aceite do destinatário

**Severidade:** Média.
**Classificação:** Reproduzido no caminho de ingestão do `EpisodeRunner`; efeito em campanha longa não medido.

`EpisodeRunner._ingest_collective_messages()` lê mensagens posteriores ao cursor, inclui `interaction-result`, `object-property`, `npc-dialogue`, `experience-note` e `green-discovery`, e chama `semantic_knowledge_memory.interpret(message)` sem verificar validação coletiva nem decisão de aceite (`src/neural_link_game/engine/episode.py:1579-1619`). `SemanticKnowledgeMemory.interpret()` insere uma relação estruturada sem exigir revisor, confirmação independente ou status aprovado (`src/neural_link_game/memory/semantic_knowledge.py:86-114, 167-214`). A consulta `query_relation()` aplica subject/relation e, opcionalmente, object, mas não filtra fase, revisão, contexto ou status (`:216-245`); `features()` agrega as linhas da tabela (`:268-293`). Isso difere da `CollectiveMemory`, cuja consulta factual exige fase/revisão/contexto e estado validado.

Sonda adversarial temporária publicou `interaction-result` com remetente `untrusted-sender`, resultado `success` e alegação `axe/can_destroy/wood`. Um `EpisodeRunner` novo ingeriu a mensagem pelo método real `_ingest_collective_messages()` e produziu hipótese `supported=True`, confiança `1.0`, `evidence_count=1`. A proveniência do remetente foi guardada, mas não funcionou como filtro de elegibilidade. O A→B conecta a memória semântica a cada vida (`run_a_to_b_population.py:252-262, 359-361`), então há potencial de influência local; não foi medido o peso comportamental nem execução populacional longa.

**Impacto:** uma única alegação recebida pode ser promovida a evidência consultável/sensorial sem aprovação explícita e, se o banco for reutilizado em contexto diferente, pode ser consultada fora da origem. A mensagem é dado de chat, não comando; a sonda não provou que o indivíduo siga a hipótese nem que um experimento completo fique contaminado. O achado é a falta de gate de validação/aceite no caminho semântico, não uma afirmação de resultado evolutivo.

### A20 — Leitor genérico pode reapresentar chat antigo ao iniciar no cursor zero com TTL desligado

**Severidade:** Baixa (condicional).
**Classificação:** Reproduzido no caminho genérico; não reproduzido na configuração A→B examinada.

`WorldKnowledgeMemory` inicializa `_message_ttl_rounds=None` (`src/neural_link_game/memory/world_knowledge.py:137-143`), e `EpisodeRunner` inicia `_collective_message_cursor=0` (`src/neural_link_game/engine/episode.py:239-243`). Como `read_collective_messages()` lê o mesmo `map_id` após esse cursor (`:1881-1895`), um banco reutilizado e reaberto pode entregar mensagens antigas a um novo consumidor. Sonda temporária gravou mensagem, fechou/reabriu SQLite e chamou o método de ingestão; saída: `default_ttl=None`, `cursor_default=0`, `reopened_reader_received=1`. A mensagem de interação também foi interpretada, como descrito em A19.

A fábrica A→B evita a condição observada: define o cursor no maior `message_id` ao nascimento (`run_a_to_b_population.py:404`), liga TTL com arquivamento (`:516-522`) e exige diretório de memória vazio para a execução (`:491-500`). Não há evidência de replay em duas campanhas A→B nem de contaminação na configuração oficial testada. O risco permanece para consumidores genéricos que reutilizem banco e `map_id` sem configurar ciclo de vida ou cursor de nascimento.

## Persistência do conhecimento e reavaliação histórica

- `WorldKnowledgeMemory` persiste evidências SQLite, particionadas por `map_id/layer_id`; testes focados cobrem reabertura, histórico e migração de esquema v1→v2. A sonda de pacote portátil exportou/importou conhecimento em diretório temporário; repetir sem sobrescrita falhou com `FileExistsError`, conforme a política de não sobrescrever.
- O conjunto focado de persistência/portabilidade e o smoke populacional corrente passou. O banco de chat é separado do banco de herança/conhecimento no A→B, e a execução de três indivíduos/100 rodadas deixou de reproduzir o `database is locked` histórico.
- O relatório de correções registra que o defeito histórico era `WorldKnowledgeMemory` e `PopulationMemoryManager` compartilharem `heritage.sqlite3`, e que a divisão para `world-knowledge.sqlite3`, `heritage.sqlite3` e `chat.sqlite3` eliminou a contenção no smoke então usado (`CORRECOES_AUDITORIA_INDEPENDENTE_2026-12-06.md:151, 159-192`). A reexecução atual passou, sem afirmar ausência de qualquer corrida concorrente não coberta.

| Achado anterior pertinente | Reavaliação independente no Módulo 5 | Resultado |
|---|---|---|
| **MEM-01 — identidade espacial dependia do contexto** | Inspecionado `_record_identity`; a identidade de `spatial-cell:*` é canônica por fase/revisão/célula, enquanto descoberta semântica continua contextualizada. Testes de duas fontes, contextos distintos e integração passaram. | **Não reproduzido** no caminho atual examinado. |
| **MEM-02 — +2 podia ser concedido a evidência não elegível** | O registro/promoção exige evidência state/action/consequence independente e duas identidades individuais; testes focados cobrem fontes distintas, validação tardia, autoria inicial e não duplicação do bônus. | **Não reproduzido** no caminho atual examinado. |
| **A01–A13: achados de memória relacionados** | O esquema histórico disponível usa IDs por área `MEM-01/02`, não renomeados artificialmente como A01–A13; nenhum outro achado histórico de memória com dependência direta foi localizado nos relatórios consultados. | **Reavaliados os aplicáveis; demais não aplicáveis ao escopo específico do Módulo 5.** |

## Testes e sondas executados

Comandos de regressão focalizados, sem caches no repositório:

```text
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m pytest -q -p no:cacheprovider \
  tests/test_collective_discovery_two_source_validation.py \
  tests/test_integration_consolidation.py \
  tests/test_semantic_knowledge.py \
  tests/test_semantic_message_evidence_identity.py \
  tests/test_episode_memory_repository.py \
  tests/test_collective_memory_boundaries.py \
  tests/test_collective_memory_import_validation.py \
  tests/test_collective_memory_integrity.py \
  tests/test_world_knowledge_memory.py \
  tests/test_world_knowledge_round.py \
  tests/test_collective_chat.py \
  tests/test_chat_and_inherited_memory.py \
  tests/test_chat_round_cache.py \
  tests/test_collective_overlay.py \
  tests/test_portable_bundle.py \
  tests/test_individual_map.py \
  tests/test_example_run_a_to_b_make_life.py \
  tests/test_population_memory_2_plus_x.py \
  tests/test_population_memory.py \
  tests/test_memory_sensor_integration.py \
  tests/test_learning_memory.py
# 240 passed, 19 subtests passed in 9.12s
```

Reavaliação de contenção histórica e isolamento/linhagem:

```text
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m pytest -q -p no:cacheprovider \
  tests/test_integration_consolidation.py::test_runner_smoke_with_three_individuals_and_hundred_rounds \
  tests/test_example_run_a_to_b_main_setup.py \
  tests/test_population_memory_2_plus_x.py \
  tests/test_population_memory.py
# 31 passed in 4.59s
```

Também foram executados, em frentes independentes, conjuntos focados sobre descoberta coletiva/integração/feedback (**30 passed**), mapa/herança e A→B (**81 passed**), chat/overlay/população (**224 passed, 19 subtests**) e armazenamento semântico/identidade/episódios (**115 passed**). Esses resultados se sobrepõem e não devem ser somados à bateria final. Em tentativas preliminares houve erro de coleta por `PYTHONPATH` ausente ou nome de arquivo de teste inexistente; as invocações corrigidas passaram. A suíte completa não foi executada.

As sondas próprias foram: (1) colisão por arredondamento da assinatura e leitura após reabrir banco sem fase como argumento; (2) mensagem sem aprovação enviada por `untrusted-sender`, ingerida no `EpisodeRunner` e promovida a hipótese; (3) mensagem SQLite antiga, reabertura e leitura com TTL `None`/cursor zero. Todos os bancos foram criados em `TemporaryDirectory`; não houve escrita nos dados oficiais.

## Limitações

1. Não foi executada a suíte completa nem experimento evolutivo longo, com múltiplas fases e indivíduos, para medir o efeito das evidências semânticas sobre a política aprendida.
2. A sonda A18 reproduz a ausência de escopo da API com valores no mesmo bucket; não prova que a execução A→B reutilize um banco entre experimentos ou que cada fase represente contexto que deva ser separado.
3. A sonda A19 reproduz a ingestão e suporte de hipótese a partir de uma única mensagem, mas não mede a resposta comportamental do cérebro nem a política externa de autorização dos emissores.
4. A sonda A20 usa um leitor genérico; não simula duas execuções A→B compartilhando arquivos. A configuração A→B examinada aplica cursor no nascimento, TTL e diretório vazio.
5. Não foi feito teste de crash/power-loss nem stress concorrente prolongado. Não se presume garantia de recuperação a partir de testes de unidade.
6. Os erros iniciais de coleta por caminho/import foram corrigidos apenas na invocação de teste; nenhum teste foi alterado.
7. Uma frente paralela de persistência ultrapassou o limite do Módulo 5 e inspecionou checkpoints/snapshots/recovery, além de uma bateria preliminar ter incluído `test_project_restore_flow.py`, `test_generation_checkpoint_duration.py`, `test_checkpoint_execution_settings.py` e `test_run_recovery.py`. Isso foi um desvio de escopo metodológico; esses testes e conclusões foram excluídos da bateria final e das conclusões do Módulo 5. Nenhum relatório ou conclusão do Módulo 8 foi produzido; o Módulo 8 continua pendente para sua posição na sequência.

## Conclusão

Os componentes de descoberta global e mapa/herança espacial demonstraram as salvaguardas esperadas no escopo testado: identidade espacial canônica por fase/revisão/célula, confirmação por evidências independentes, reivindicação não duplicada e herança que informa conhecimento individual sem impor rota. A memória espacial persistente e o round-trip portátil foram exercitados; o smoke histórico de contenção não falhou na configuração atual focada.

O módulo **não está plenamente conforme**: a API de `SemanticMemory` agrega estados aproximados sem chave de fase/experimento (A18, baixo e condicional); a ingestão semântica interpreta mensagens recebidas sem validação/aceite contextual (A19, médio); e o consumidor genérico pode reler chat antigo quando banco/mapa são reutilizados sem TTL/cursor de nascimento (A20, baixo e condicional). A fábrica A→B mitiga A18/A20 por isolamento/cursor/TTL, mas não elimina a falta de gate de validação semântica demonstrada em A19. Nenhuma correção foi aplicada.

**Módulo 5 concluído para fins de auditoria focalizada; a publicação documental fica pendente até o commit específico e a confirmação do SHA remoto. O próximo módulo autorizado após essa confirmação é o Módulo 6 — pontuação, ranking e seleção.**
