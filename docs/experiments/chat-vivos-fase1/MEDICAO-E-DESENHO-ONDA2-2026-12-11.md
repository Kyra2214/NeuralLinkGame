# Onda 2 — Medição de desempenho e desenho sem-poll/sem-fila (C-B3/C-B4/C-B5)

**Branch:** `fix/chat-vivos-2026-12-10` · **Data:** 2026-12-11 · **Commits:** (ver §6)
**Escopo:** correção C-B3 + C-B5 + C-B4 (comunicação interação↔chat) + medição
de desempenho 2db+x. Sem push, sem merge, sem PR. O experimento parado e
`~/workspace/experimento-12x12-fase2-2026-12-10/` não foram tocados.

## 1. O que foi corrigido (e o que foi CONFIRMADO antes)

| Bug | Causa-raiz confirmada no código | Correção |
|---|---|---|
| C-B3 (grave) | `_ingest_collective_messages` anexava `interaction-result` (e `experience-note`, `object-property`, `npc-dialogue`) a `_collective_chat_knowledge` e parava — sem consumidor, sem aceite, sem interpretação, sem efeito. `accept_collective_semantic_message` não tinha chamador em produção; `_interpret_collective_semantic_message` retornava de imediato sem `semantic_knowledge_memory` (só ligada no exemplo, nunca em `evolution/` nem no runner). | Aceite genérico registrado (`message_id` → aceito/recusado + efeito) + interpretador único por família (`_apply_collective_interaction_effect`). Receber é aceitar COMO INFORMAÇÃO (nunca comando); o efeito alimenta o cérebro via `SemanticKnowledgeMemory` + `CollectiveSemanticSensor` quando ligados, e o banco individual quando ligado. O aceite NUNCA escreve no mapa (teste-guarda). A lista fixa de 3 nomes do publicador automático NÃO foi ampliada (decisão 5 pendente). |
| C-B5 (grave) | `EpisodeRunner.reset()` copiava `_collective_chat_knowledge`, `_collective_chat_message_ids`, `_collective_context_evidence`, etc. — mas NÃO `_collective_message_cursor` (inicializado em 0). `transition-evidence` não tinha dedup, então `reward_sum`/`count` dobravam a cada geração. | Cursor persistido no `reset()` + dedup de `transition-evidence` por `message_id` (`_collective_transition_evidence_message_ids`, mesmo padrão dos tipos de chat), também preservado no `reset()` e herdado pelo substituto (`breed_replacement`). A duplicação persistida em `local_evidence` (hash inclui o tick do receptor) some como consequência: sem re-ingestão, não há segundo `record_knowledge` para a mesma mensagem — verificado no teste (1 linha). Residual documentado: o hash de `record_knowledge` continua incluindo o tick do receptor; qualquer caminho futuro que re-grave a mesma mensagem voltaria a duplicar a linha — o guarda é o dedup na ingestão. |
| C-B4 (grave) | O overlay em `semantic_memory` só acontecia se `collective_receive_mode == "batch"` ou `collective_evidence_overlay`; em `continuous` (o do experimento) a evidência morria em `_collective_context_evidence`. `_compute_observation` não tem feature de evidência coletiva. Segundo defeito: o ramo `transition-evidence` NÃO excluía o próprio remetente — auto-eco. | Overlay aplicado em QUALQUER modo de recepção quando `semantic_memory` está ligada (o flag continua aceito por compatibilidade, mas não é mais necessário); remetente excluído antes da agregação. O cérebro recebe a evidência pelo `SemanticMemorySensor` já existente (3 features) — nenhuma mudança de tamanho de observação, nenhum cérebro a expandir. |

**Contradição com a auditoria? Não — uma precisão.** O comentário em
`episode.py` (init de `collective_evidence_overlay`) já dizia que a
evidência "vira sobreposição somente leitura, qualquer que seja o modo
de recebimento" — mas o código (o portão em `_ingest`) não fazia isso.
A correção alinha o código ao comentário. E a auditoria §5.1 diz que
`read_collective_messages` é "um SELECT no banco de chat a cada tick de
cada vivo": confirmado fora de rodada; DENTRO de rodada o cache
(`_read_messages_cached`, 1 SELECT por rodada servindo todos os
leitores) já existe — a medição abaixo foi feita fora de rodada, o pior
caso.

## 2. Medição antes/depois (critério de Alexandre, REGRAS §8.2)

Roteiro reproduzível: `scripts/bench_chat_ingest_2dbx.py`
(100–200 ticks × 5–10 vivos, 20 mensagens publicadas — metade
`interaction-result`, metade `transition-evidence` — modo `continuous`).
Cada chamada a `read_messages` fora de rodada = 1 SELECT no banco de
chat (verificado por inspeção de `world_knowledge.read_messages`).

### 2.1 Consultas ao banco geral por tick (fora de rodada)

| Cenário | Antes | Depois | Veredicto |
|---|---|---|---|
| 100 ticks × 5 vivos | 500 chamadas = **1,0 SELECT/tick/vivo** | 500 chamadas = **1,0 SELECT/tick/vivo** | idêntico |
| 200 ticks × 10 vivos (3 repetições) | 2000 chamadas = **1,0 SELECT/tick/vivo** | 2000 chamadas = **1,0 SELECT/tick/vivo** | idêntico |

A correção NÃO introduziu consulta nova por tick nem fila nova — o
conflito C-2DB-1 (ingestão por polling 1×/tick/vivo) CONTINUA EXISTINDO
e é o objeto do desenho do §3, não desta onda. Dentro de rodada o cache
já reduz para 1 SELECT por rodada (não medido aqui — fora do escopo da
correção; o experimento roda fora de rodada por indivíduo).

### 2.2 Tempo

| Cenário | Antes | Depois |
|---|---|---|
| 100 × 5 | 0,0112 s total; 0,0224 ms/tick/vivo | 0,0119 s total; 0,0237 ms/tick/vivo |
| 200 × 10 (3×) | 0,0326–0,0376 s; 0,0163–0,0188 ms/tick/vivo | 0,0330–0,0373 s; 0,0165–0,0186 ms/tick/vivo |

Diferença dentro do ruído entre repetições (±6%): **sem regressão de
desempenho**. O custo extra por ingestão é um lookup em `set`/`dict` em
memória.

### 2.3 O defeito C-B5, quantificado (reset + re-ingestão)

| Métrica | Antes | Depois |
|---|---|---|
| Cursor após `reset()` | **0** (perdido) | **20** (preservado = nº de mensagens) |
| `reward_sum` / `count` após reset + re-ingestão | **40,0 / 20** (dobrou de 20,0 / 10) | **20,0 / 10** (estável) |
| Leituras extras do chat após reset | 1 (releitura do histórico) | 1 (a mesma chamada, mas sem nada novo — o cursor impede a re-leitura) |
| `messages_received` novas no episódio pós-reset | +10 (re-contadas) | **0** |

Observação: `collective_communication_stats` é por episódio e recomeça
no `reset()` por desenho — o que prova a ausência de re-ingestão é que
nada novo é contado nem agregado no episódio novo.

## 3. Desenho sem-poll/sem-fila — PROPOSTA (não implementada nesta onda)

A troca de desenho fica para decisão posterior (ligada à decisão 5).
A correção desta onda não muda o desenho de entrega; o que segue é a
proposta concreta, a validar com medição antes de implementar:

1. **Entrega por notificação/assinatura, sem polling.** O banco de chat
   mantém um contador de sequência global (por mapa) em memória; o
   episódio compara o seu cursor com a sequência — checagem O(1) em
   memória, sem SELECT — e só lê do SQLite quando a sequência avançou.
   O mesmo para as ofertas validadas: o puxão só acontece quando o
   `knowledge_version` da memória coletiva muda.
2. **Leitura incremental por cursor.** Quando há novidade, ler só
   `message_id > cursor` (já é o que `read_collective_messages` faz) —
   a mudança é *quando* ler, não *como*.
3. **Escrita direta no DB individual.** O aceite e a ingestão gravam
   direto no `IndividualMemory` do indivíduo (SQLite próprio, sem passar
   pelo geral a cada tick). O banco geral só é tocado no nascimento
   (leitura 1×), na validação de descoberta (evento, não tick) e na
   morte (fusão).
4. **Fim da fila de publicação.** Substituir o dreno de 1/`decide()` da
   `_pending_collective_publications` (teto 32, descarte silencioso do
   mais antigo, expiração 256 ticks — C-B6) por publicação orientada a
   evento no fim do tick (ou entrega direta ao assinante), com
   contabilização de descarte por tipo. A fila de publicação voluntária
   NÃO foi tocada nesta onda: continua existindo (C-B6 segue aberto).
5. **Medição obrigatória.** Repetir o roteiro do §2 no mesmo cenário
   antes/depois da troca; o critério §8.2 só se declara atendido com
   SELECTs/tick/vivo → 0 quando não há novidade.

**Pré-requisito da troca (decisão 5):** o projetor genérico de
desfechos — substituir as três listas fixas paralelas
(`interaction-result` com 3 nomes, `transition-evidence` com 11,
`produced_information` com 3) por um projetor único derivado do
envelope do evento, com exclusão por regra (classe `MISSION_SECRET` e
bookkeeping ficam fora; todo o resto flui). O lado receptor desta onda
já é genérico por família (o efeito deriva dos campos do payload, não
de nomes); falta o lado publicador.

## 4. Conformidade 2db+x / REGRAS §8

- Chat (Banco de Chat) entrega aos vivos — inalterado; o aceite/efeito
  é registrado no DB individual quando ligado (`collective-interaction-acceptance:{message_id}`,
  `transition-evidence:{context_signature}`); na morte o conteúdo vai
  para o Banco de Herança pelo caminho existente (não redesenhado aqui);
  herança consultada 1× no nascimento — inalterado.
- Sem consulta nova por tick ao banco geral, sem fila nova (§2.1).
- B nunca vaza: o aceite semântico nunca escreve no mapa (teste-guarda:
  `len` do mapa e `origin_counts` idênticos antes/depois); eventos
  `MISSION_SECRET` continuam fora de todas as listas; o sanitizador
  continua removendo coordenadas.
- Tudo como informação, nunca comando; pontos só ao primeiro (não
  tocado); sem `goal_vector`; sem −1 por célula conhecida; sem −30
  automático; `route_planning` sempre ligado; seed 7 fixa.
- `REGRAS_DO_PROJETO.md` NÃO foi alterado: nenhuma decisão nova de
  Alexandre nesta onda (a decisão 5 continua pendente); as mudanças são
  de implementação, documentadas aqui e nos comentários do código.

## 5. Testes

Novo: `tests/test_chat_vivos_c_b3_c_b4_c_b5.py` — 20 testes, todos
escritos ANTES da correção (19 falhavam no HEAD; o guarda da decisão 5
passava por documentar o comportamento atual).

| Grupo | Testes |
|---|---|
| (a) interaction-result com efeito | aceite registrado + sensor coletivo muda; os 3 nomes; evento real → publicador automático → efeito; aceite nunca escreve no mapa |
| (b) falha/vitória como tal | `entity.died`/`objective.failed` contam como falha, `objective.completed`/`phase.won` como sucesso; guarda de que a publicação automática ainda aguarda a decisão 5 |
| (c) transition-evidence em continuous | overlay chega ao cérebro (`SemanticMemory.features`); teleporte/armadilha/destrancar; sem auto-eco do remetente |
| (d) reset sem duplicação | cursor preservado; `reward_sum`/`count` estáveis; 1 linha de evidência local; cursor para mensagens semânticas |
| (e) sem individual_memory | efeito no cérebro sem banco individual (interaction-result e evidence) |

Afetados (chat, episódio, memória, Fase 1/2) — `TMPDIR=~/tmp-nlg`,
`-p no:cacheprovider`:

- Novo arquivo: **20/20**.
- Lote de 17 arquivos (chat, coletivo, semântico, flags, Fase 1,
  overlay, memória de população, ciclo de mensagens, sanitização,
  canal temporal mediado, depósito de experiência): **173 passed, 19
  subtests passed, 4 failed** — as 4 são PRÉ-EXISTENTES, verificadas
  idênticas no HEAD base sem a correção (stash): 2 em
  `test_musa_cooperative_semantic_secrecy.py` e 2 em
  `test_musa_mediated_temporal_channel.py`, todas com `ValueError:
  Rede neural não foi configurada para input_size cooperativo`
  (interface de cérebro cooperativo, fora desta onda).
- `test_temporal_replacement_wiring.py` +
  `test_world_knowledge_memory.py` (diretamente afetados pela herança
  do cursor/dedup no substituto): **22 passed**.
- `test_example_run_a_to_b_make_life.py::test_small_inherited_brain_is_expanded_to_the_current_sizes`:
  continua falhando (`brain_upgrade.py:181`) — pré-existente, NÃO
  corrigida nesta onda, conforme a ordem.
- NÃO rodados (lentos demais nesta VM — 1,5 CPU — sem terminar em
  >6 min): o arquivo inteiro de `make_life`,
  `test_integration_consolidation.py`,
  `test_fase_d_memoria_coletiva_heranca.py`,
  `test_fase_g_validacao_integrada.py`. A suíte completa roda ao final
  do grupo maior, conforme a ordem.

## 6. Commits

1. `test(chat-vivos): caminho completo interação↔chat antes da correção (C-B3/C-B4/C-B5)` — 20 testes novos + roteiro de medição (o vermelho: 19 falham).
2. `fix(chat-vivos): aceite genérico, cursor no reset e evidência coletiva em continuous (C-B3/C-B5/C-B4)` — correção + ajuste de 1 asserção de teste (estatísticas por episódio).
3. `docs(chat-vivos): medição antes/depois e desenho sem-poll/sem-fila (Onda 2)` — este documento.

## 7. Pendente (e por quê)

- **Decisão 5 — projetor genérico de desfechos (C-B1/C-B2):** a
  publicação AUTOMÁTICA de teleporte/armadilha/destrancar como
  `interaction-result` e de falhas/vitória continua inexistente — a
  lista de 3 nomes não foi ampliada por ordem expressa. O lado receptor
  já aceita e interpreta esses desfechos quando chegam (teste (b)).
- **C-B6 (fila de publicação):** teto 32, dreno 1/`decide()`, descarte
  silencioso — não tocado; a troca é o item 4 do §3.
- **C-B7/C-B8 (moderados):** publicadores que furam o portão
  `collective_publish_enabled`; modo `batch` sem ingestão em vida;
  `inactivity-warning` descartado — fora desta onda.
- **Fiação do runner 12×12:** o efeito no cérebro desta onda depende
  de `semantic_memory` + `SemanticMemorySensor` (evidence) e de
  `semantic_knowledge_memory` + `CollectiveSemanticSensor`
  (interaction-result) ligados — como no exemplo
  `run_a_to_b_population.py`. O runner do experimento não liga nenhum
  dos dois; ligar muda a interface do cérebro (expansão) e é fiação do
  worktree de re-run, fora desta onda e do experimento parado.
- **C-B11 (semântica de recém-nascido):** cursor 0 vs
  `latest_message_id` — divergência segue aberta (decisão 8).
- **Suíte completa:** NÃO rodada nesta onda (roda ao final do grupo maior).
