# NeuralLinkGame: correções do chat e dos turnos

**Base:** CP-045 (turn-cost); M3 e M4 escritos no CP-046
**Origem:** leitura do código. Nada foi executado, medido ou validado. Tudo é hipótese até haver execução comprovada.

## Módulos

| Módulo | Itens | Estado (CP-045) |
|---|---|---|
| M1. Medição | baseline, comparação final, decisão sobre V5 | Pendente |
| M2. Custo por tick | V1, V2, V3, V4 | Escrito, testes escritos e NÃO executados |
| M3. Ciclo de vida da mensagem | C3, C1, C2 | Escrito (CP-046), testes escritos e NÃO executados |
| M4. Histórico do chat | C4 | Escrito (CP-046), testes escritos e NÃO executados |

## Ordem e dependências

1. **M1 (baseline)**: registrar tempo por rodada, leituras e escritas antes de qualquer outra mudança nova.
2. **M2**: já escrito. Falta apenas executar os testes na validação final.
3. **M3**: C3 primeiro (confirmar o caminho do serviço ao vivo), depois C1 e C2 juntos. Não apagar o chat no serviço antes de C3.
4. **M4**: independente, pode ser feito a qualquer momento depois de M1.
5. **M1 (comparação)** e decisão sobre V5.

Dependência técnica: C1 (TTL de 2 ticks) torna o modo `batch` inútil, por isso C2 (`continuous`) tem que entrar junto. M3 também se apoia em V3 (leitura única por rodada, M2) para distribuir mensagens em memória.

## Regra desejada para o chat (vale para todos os módulos)

1. Um indivíduo publica uma informação no chat.
2. No turno seguinte, ou no máximo 2 turnos depois, a mensagem é apagada.
3. Se os outros indivíduos não a pegaram, a culpa não é do chat.
4. Quando o DB geral for salvo, pelo menos 1 indivíduo (quem deu a informação) tem aquela informação.

## Cuidados com as regras do projeto (valem para todos os módulos)

- Não declarar nada como validado sem execução comprovada.
- Manter código e documentação separados: nenhum ID de experimento ou checkpoint entra em `src/`, `tests/`, `scripts/` ou `android/`. Rodar `scripts/check_code_docs_separation.py` antes do checkpoint.
- Mudanças em `episode.py` afetam checkpoints antigos: manter compatibilidade (como feito no CP-040) e não alterar o tamanho da entrada da rede.
- Registrar o resultado de cada módulo em roadmap, changelog e `RESUME_SESSION.md`.

---

## M1. Medição

**Estado:** pendente. Nenhuma medição foi feita.
**Objetivo:** ter números antes e depois, para saber se M2, M3 e M4 ajudaram, e decidir se V5 vale a pena.

### Baseline (antes de mexer em M3 e M4)

- Rodar `python -m neural_link_game.lab.storage_benchmark --directory <pasta>`.
- Ler o campo `storage` do quadro ao vivo numa execução real.
- Registrar: tempo por rodada, leituras e escritas.
- Observação: M2 (V1 a V4) já está escrito. Se possível, medir com e sem M2 para isolar o ganho dele.

### Comparação final

- Repetir as mesmas medições depois de M3 e M4.
- Comparar com o baseline. Sem execução comprovada, nada é declarado como ganho.

### V5. Modo cooperativo é sequencial

- `_step_cooperative` não usa `parallel`.
- Só mexer **depois de medir**. A ordem fixa existe para não depender de thread.
- Decisão: se a medição mostrar que o modo cooperativo domina o tempo da rodada, abrir um módulo próprio. Caso contrário, deixar como está.

### Testes

Nenhum teste novo neste módulo. É medição, não código.

---

## M2. Custo por tick (V1 a V4)

**Estado:** escrito no CP-044/CP-045. Testes escritos e NÃO executados: `tests/test_turn_cost.py`, `tests/test_chat_round_cache.py`.
**Objetivo:** reduzir trabalho repetido por tick sem mudar o comportamento.

### V1. `observe()` duplicado por tick

- O runner chama `episode.observe()` (`engine/population_runner.py`, `_step_member` e `_step_cooperative`) e depois `episode.step()`, que chama `self.observe()` de novo (`engine/episode.py:345`).
- Efeito: sensores calculados 2 vezes por tick.
- Correção: guardar a observação do tick (por exemplo `_last_observation` com o tick) e reaproveitar em `step()`.
- Atenção: em modo cooperativo, o `step` recebe a observação já capturada. Confirmar que reaproveitar não muda quem recebe o quê (ver `test_shared_objective_tick.py`).

### V2. Leitura do chat 3 vezes por tick

- Com `continuous`, `_ingest_collective_messages()` roda em `observe()` (linha ~231), em `decide()` (linha ~804) e de novo no segundo `observe()` do `step`.
- Correção: no máximo 1 leitura por indivíduo por tick.

### V3. Uma consulta ao DB por indivíduo por tick

- Cada indivíduo faz seu próprio `SELECT` no chat.
- Correção: ler 1 vez por rodada (dentro do `round()` do `WorldKnowledgeMemory`) e distribuir as mensagens aos indivíduos em memória, respeitando `recipient_id`.

### V4. `transition-evidence` com um INSERT por tick

- Publicada em todo tick com `reward != 0` (`engine/episode.py`, ~linha 642).
- Correção: acumular em buffer e gravar em lote no fim da rodada. O `round()` já agrupa numa transação; o ganho vem de menos operações.

### Testes

- `step()` reaproveita a observação e o resultado é igual ao de antes (mesma semente, mesmas ações).
- Uma única leitura de chat por indivíduo por tick.
- Conferir `test_shared_objective_tick.py` depois de V1.

### Pendente neste módulo

- Executar os testes na validação final.
- Confirmar que o buffer de V4 é descarregado no fim da rodada, inclusive em fim de vida antecipado, para não perder evidência (relevante para M3).

---

## M3. Ciclo de vida da mensagem (C3, C1, C2)

**Estado:** escrito no CP-046; testes em `tests/test_message_lifecycle.py`, NÃO executados. O TTL conta rodadas (não a coluna `tick`, que é por vida); ver o Changelog.
**Objetivo:** implementar a regra de 1 a 2 turnos: o remetente guarda a informação, os outros recebem a cada rodada, e a mensagem é apagada logo depois.
**Ordem interna:** C3, depois C1 e C2 juntos.

### Estado atual

| Caminho | Quando o chat é apagado | Quando os indivíduos leem |
|---|---|---|
| Modo 2+X (`examples/run_a_to_b_population.py`, ~linha 700) | A cada 100 rodadas (`population_steps % 100`): arquiva, vivos leem em lote, apaga | Só no fechamento do ciclo (`batch`) |
| Serviço ao vivo (`service/live_run.py`) | **Nunca** (`clear_messages` só é chamado no exemplo acima) | `continuous` se a decisão por chat estiver ligada; senão `off` |

- A regra de 1 a 2 turnos não está implementada em nenhum dos caminhos.
- No serviço ao vivo, `collective_messages` só cresce durante a geração.
- Apagar cedo é seguro para quem nasce depois: os IDs nunca reiniciam e cada indivíduo lê por cursor (`after_message_id`). O recém-nascido começa em `latest_message_id`.

### C3. Remetente grava localmente antes de publicar (fazer primeiro)

- Garantir que toda mensagem que vira informação do indivíduo seja registrada no DB dele antes de `publish_message`.
- No serviço ao vivo, definir de onde vem esse registro e fazer o mesmo.

Pontos a verificar:

- Em `engine/episode.py` (`report_discovery`, ~linha 1560), o remetente grava em `individual_memory.record_knowledge(...)` **antes** de publicar no chat. Isso atende o item 4 da regra.
- `individual_memory` só é atribuído em `examples/run_a_to_b_population.py` (linha ~219). No serviço ao vivo não encontrei nenhuma atribuição, então o bloco de gravação local é pulado.
- Ainda não confirmei por qual outro caminho o serviço ao vivo leva a descoberta ao DB geral (talvez `discovery_classifier`). **Verificar antes de apagar o chat no serviço.**
- Outras mensagens: `transition-evidence` já passa por `semantic_memory.record_outcome` (local). Falta conferir `interaction-result` e `repeated-cell-warning`.

### C1. Apagar por tick (TTL de 2 ticks)

- Em `memory/world_knowledge.py`, criar `clear_messages_older_than(map_id, tick)`:
  - SQL: `DELETE FROM collective_messages WHERE map_id=? AND tick < ?`
  - Usar o `tick` da mensagem (coluna já existe).
- Chamar no fim de cada rodada, dentro do `round()`, com `tick_atual - 2`.
- Antes de apagar, arquivar com `_archive_collective_chat`. Hoje ele só existe no exemplo; mover para um ponto comum.
- O TTL deve ser parâmetro (padrão 2), não constante solta.

### C2. Receber a cada rodada (2+X)

- Com TTL de 2, o modo `batch` nunca receberia nada. No 2+X, trocar `collective_receive_mode` para `continuous` (linha ~258 do exemplo).
- As mensagens `area-discovery` pendentes (`_pending_collective_map_messages`) já são copiadas para o indivíduo na leitura, então apagar a linha do chat depois não perde a pendência.

### Testes

- Mensagem publicada no tick *t* some no tick *t + TTL + 1*.
- Indivíduo que leu a mensagem antes de ser apagada mantém a informação.
- Remetente tem a informação no DB mesmo se ninguém leu.
- Recém-nascido não recebe mensagens antigas (cursor continua correto após apagar).

### Cuidados

- Mudanças em `episode.py` afetam checkpoints antigos: manter compatibilidade e não alterar o tamanho da entrada da rede.
- Não apagar o chat no serviço ao vivo antes de C3 estar resolvido.

---

## M4. Histórico do chat (C4)

**Estado:** escrito no CP-046 (`read_recent_messages`, opção A); testes em `tests/test_message_lifecycle.py`, NÃO executados.
**Objetivo:** `collective_chat_history` deve devolver as mensagens mais recentes, não as mais antigas.
**Dependência:** nenhuma. Fica ainda mais relevante depois de M3, porque com TTL a janela do chat é curta.

### C4. Corrigir `collective_chat_history`

- Hoje `read_collective_messages(after_message_id=0, limit=limit)` lê em ordem crescente e devolve as `limit` mensagens **mais antigas**.
- Opção A: `ORDER BY message_id DESC LIMIT ?`, depois reordenar em memória para ordem crescente.
- Opção B: ler a partir de `latest_message_id - limit`.
- Manter o formato de retorno atual (ordem crescente) para não quebrar quem consome.

### Testes

- `collective_chat_history` devolve as mensagens mais recentes.
- Com menos mensagens que o `limit`, devolve todas, em ordem crescente.

### Cuidados

- Registrar em roadmap, changelog e `RESUME_SESSION.md`.


## Adendo de validação — 2026-12-03

As notas que marcavam os testes Python como não executados são históricas. Os testes do repositório foram executados pela suíte completa no CI #270: 491 aprovados, 2 ignorados, 1 aviso e 9 subtests aprovados ([execução](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47005266940)). O CI não mede latência em aparelho nem comprova que decisões por chat melhorem o desempenho dos agentes; essas conclusões exigem experimentos próprios.
