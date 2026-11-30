# Plano: consolidação da arquitetura antes do EXP-005

**Status:** somente plano. Nenhuma linha de código foi alterada. O EXP-005 NÃO foi iniciado.
**Base analisada:** conteúdo do zip `NeuralLinkGame-main (1).zip`.

## 0. Limites da auditoria (o que não pude verificar)

- O zip não tem `.git`: não foi possível atualizar referências remotas, confirmar o commit `b3832925...` nem detectar alterações posteriores. O `RESUME_SESSION.md` cita outro commit (`10ff74aa...`). **Antes de implementar, é preciso rodar `git fetch` e comparar com a `main` real.**
- Sem rede e sem `pytest` no ambiente. Para a linha de base usei um executor próprio compatível com a suíte: **264 testes passam, 0 falham** (não é o pytest real; reexecutar no Termux com `PYTHONPATH=src pytest`).
- Não há testes do runner `run_a_to_b_population.py`; a integração real hoje não é coberta por nenhum teste.

## 1. Achados da auditoria (código atual)

### 1.1 Memória coletiva 2+X
1. `run_a_to_b_population.py`: no modo 2+X, `collective_communication_enabled = (population_memory is None)` fica **False**. Em `episode.py` (`step`), a publicação de `transition-evidence` e `interaction-result` depende dessa flag, então **no 2+X elas nunca são publicadas**. Só saem `area-discovery`, `repeated-cell-warning` e `inactivity-warning`.
2. A mesma flag liga publicação e recebimento. Falta separar os dois.
3. A cada 100 rodadas o runner lê o chat dos vivos e chama `clear_messages`: tudo é **apagado**, inclusive o que ninguém leu e o que vem de mortos. Não existe depósito durável de experiências coletivas.
4. Recém-nascido: `_collective_message_cursor = latest_message_id(...)` pula todo o histórico. `load_inheritance` só liga o filho aos registros do **pai**; indivíduo sem pai não recebe nada. Logo, não há acesso a experiências coletivas anteriores ao nascimento.
5. `transition-evidence` recebida vai para `_collective_context_evidence`, mas **nenhum sensor lê isso**: o cérebro não usa essa evidência. `SemanticMemory` só considera os próprios resultados e `semantic-context` herdado.
6. Duplicação: cada receptor grava a mesma mensagem na própria memória (hash de evidência inclui o receptor) e depois consolida; N receptores = N contagens do mesmo fato.
7. Publicação quase indiscriminada: `discovery.known` (recompensa 0) conta como consequência e gera mensagem em praticamente toda entrada em célula nova.
8. Mensagens espaciais pendentes vivem só no dict do episódio e não são consolidadas (correto: não são herdadas). Mensagem aceita vira `spatial-cell` na memória individual e é herdada (correto).

### 1.2 Mapa espacial e cérebro
1. O mapa individual existe (`spatial_map_knowledge`: herança + próprio + chat aceito), mas é recalculado por consulta SQL e **não vira entrada neural**. Não há sensor equivalente.
2. A única entrada espacial é de chat: 3 valores da 1ª mensagem pendente (presença, dx, dy) + 1 saída de aceitar/ignorar. Faltam informações para decidir (já conheço a célula? distância? idade? quantas pendentes?).
3. Herança espacial: o filho recebe os registros da linhagem consolidados; confirmar com teste que a cadeia completa de ancestrais chega.
4. O mapa global (`WorldKnowledgeMemory`) já é isolado dos cérebros (`query_world_cell_knowledge` usa só o mapa individual). Preservar.

### 1.3 Planejamento contextual
- `evolution/planning.py` + `docs/CONTEXTUAL_PLANNING.md` + testes próprios existem, mas **nada em `src/` importa `ContextualPlanning`** (só o próprio módulo). Está isolado.
- Em `ContextualPlanning.assess`, ação neutra (sem prova de repetição) **não zera** a sequência: a regra "10 ações consecutivas comprovadamente repetitivas" exige decisão sobre isso.

### 1.4 Penalidades antigas (em `episode.py`)
- Terceira entrada na mesma célula: **-30** + alerta coletivo.
- Inatividade (10 passos parado e sem comando): **-50** + alerta.
- `ExplorationPressureTracker`: **-10** por intervalo sem descoberta global (pressão por verde global).
- Com piso de eliminação em -30, a regra de repetição de célula sozinha elimina o indivíduo: incompatível com o EXP-005.

### 1.5 Identificação do experimento
- `run_a_to_b_population.py` fixa `"EXP-003-a-to-b-2plusx"` em metadados do episódio, no resumo e nos diretórios padrão (`artifacts/exp-003-...`); mensagens impressas citam regras antigas. Não há configuração/documentação do EXP-005 (só menção em `SPATIAL_MAP_OBSERVATORY.md`).

### 1.6 B oculto
- O runner remove `GoalVectorSensor`, ignora `goal` no `RaySensor` e no `ProximitySensor`. `GOAL` é usado só no relatório. `progress_feedback_target` fica `None`. Falta **teste de invariância** provando que mudar B não altera nenhuma entrada neural.

## 2. Decisões de projeto propostas

| # | Decisão | Motivo |
|---|---|---|
| D1 | Separar flags: publicação (`collective_publish_enabled`) e recebimento (`collective_receive_mode`: off / continuous / batch). A propriedade antiga `collective_communication_enabled` continua como atalho (testes atuais intactos). | Item 3 do pedido. |
| D2 | Novo **depósito durável de experiências** no banco de herança, alimentado a partir do chat **antes** de qualquer `clear_messages`, de forma idempotente (cursor persistido). Guarda agregados por contexto (não cada movimento) e eventos discretos (interações, propriedades, diálogos). Exclui ofertas espaciais e avisos de penalidade. | Sobrevivência de experiências de mortos; sem armazenar cada passo. |
| D3 | Ordem do ciclo de 100 rodadas: **arquivar → vivos processam em lote → apagar chat**. Nascimento: arquivar (flush) → carregar linha de base do depósito → cursor do chat no fim. | Sem perda, sem sobreposição. |
| D4 | Experiência recebida **não** é gravada na memória individual no 2+X; vira overlay somente-leitura (SemanticMemory / SemanticKnowledge). Remetentes da própria linhagem são excluídos do overlay. | Evitar contagem duplicada com a herança. |
| D5 | Filtro de publicação: só recompensa ≠ 0 ou consequências relevantes (colisão, item, porta, ativação); `discovery.known` e consequências de penalidades antigas deixam de gerar mensagem. | Evidência relevante, não movimento. |
| D6 | **Sensor de mapa individual** (20 entradas, derivado só do mapa individual): posição própria, extensão conhecida em 8 direções, densidade em 8 setores, visitas à célula atual, tamanho do mapa. Cache incremental, sem SQL por passo. | O cérebro passa a usar o próprio mapa. |
| D7 | Decisão sobre ofertas espaciais ganha entradas: presença, dx, dy, distância, "já conheço esta célula", fração de vizinhos desconhecidos, idade da oferta, nº de pendentes. A decisão é sobre a oferta que estava em vista (id guardado). Nenhum dado do mapa global. | Item 4. |
| D8 | **Planejamento integrado por intenção declarada pelo cérebro:** 1 saída neural `plan_mode` (explorar / seguir caminho conhecido-verificar / livre) + rumo da ação definem alvo e conhecimento do alvo **segundo o mapa individual**. Janela de 10 passos, replanejamento livre a qualquer momento. Avaliação por passo só com conhecimento do momento. | Item 5; não vira lista de tarefas. |
| D9 | Repetição improdutiva = ação sem célula inédita **para o indivíduo**, sem nova informação, sem coerência com plano de destino conhecido, e (a) parado sem comando ou (b) reentrada em célula visitada nos últimos 10 passos. Exploração de alvo desconhecido só vale se não for laço. Ação neutra/obstruída **zera** a sequência (exige 10 consecutivas comprovadas). Penalidade **-1**. | Item 6. |
| D10 | `penalty_regime`: `legacy` (padrão, preserva EXP-002/003/004 e testes) e `contextual` (EXP-005: sem -30 de repetição, sem -50, sem pressão de exploração, sem avisos coletivos correspondentes). +2 só na primeira descoberta global permanece. | Reprodutibilidade histórica + requisito. |
| D11 | **Descartada por decisão do usuário (2026-11-29):** EXP-003, EXP-004 e EXP-005 são apenas documentais e não existem no código. O executor não tem perfil de experimento; o usuário inicia o novo experimento por conta própria. Mantido apenas `main(argv)` e `--experiment-id` genérico (sem "EXP-003" fixo). | Item 7. |

## 3. Pacotes de trabalho (ordem de execução, um commit cada)

0. **Sincronizar:** `git fetch`, confirmar `main`, listar commits após `b3832925`, reexecutar auditoria dos arquivos listados acima; criar branch `feature/consolidacao-pre-exp005`.
1. **Identidade do experimento (reduzido):** runner com `main(argv)` e `--experiment-id`, sem referências a EXP-003/004/005 no código. Perfil EXP-005 descartado (D11).
2. **Penalidades contextuais** (`penalty_regime`, desligar regras antigas no regime contextual, ajuste da sequência neutra em `planning.py`).
3. **[CONCLUÍDO, CP-021] Mapa individual + sensor** (`engine/individual_map.py`, entradas no `observe`, tamanho de entrada/saída parametrizado, runner, `reset()`).
4. **[CONCLUÍDO, CP-022] Chat espacial enriquecido** (D7).
5. **[CONCLUÍDO em código, CP-023 a CP-025] Memória coletiva 2+X** (D1–D5: flags, depósito durável, ciclo arquivar→processar→limpar, linha de base no nascimento, overlays, hash estável).
6. **[CONCLUÍDO, CP-028] Planejamento contextual integrado** (D8–D9, resumo de planejamento no log de fim de vida).
7. **[CONCLUÍDO, CP-029] Observabilidade:** confirmar que o mapa global continua intacto; adicionar só diagnóstico individual complementar (células conhecidas por origem, penalidades contextuais) sem alterar a visualização da população.
8. **[CONCLUÍDO em código, CP-030 e CP-031] Testes de integração** (seção 4): todos os itens e o smoke escritos; execução real reservada à validação final.
9. **[CONCLUÍDO, CP-032] Documentação:** `docs/CONSOLIDACAO-PRE-EXP005.md` escrito; auditoria final com execução real segue para a validação final. Escopo original: `docs/CONSOLIDACAO-PRE-EXP005.md`, CHANGELOG, README, RESUME_SESSION, ROADMAP; relatório final com as 8 seções pedidas.

## 4. Matriz de testes de integração (usando `_make_life` e funções reais do runner)

| # | Verifica | Como |
|---|---|---|
| 1 | Publicação no 2+X | vida real em 2+X publica `transition-evidence`/`interaction-result` com recebimento em lote ativo |
| 2 | Antigas para recém-nascidos | morto publica → ciclo fecha (chat apagado) → recém-nascido sem pai vê a experiência |
| 3 | Coletivo × ofertas pendentes | oferta espacial não entra no depósito; pendente não é herdada nem consolidada |
| 4 | Herança espacial completa | avô → pai → filho: filho conhece células de toda a linhagem |
| 5 | Aceitar/ignorar | aceita: entra no mapa e é herdada; ignora: mapa intacto |
| 6 | Cérebro usa o mapa | entradas mudam com o mapa individual; saída muda; mapa global não é consultado |
| 7 | Planejamento na execução | vida real declara planos a cada 10 passos e avalia; replanejar é livre |
| 8 | Penalidade contextual | -1 só após 10 repetitivas; não pune revisita para verificar, retorno, região nova só para o indivíduo, troca de plano |
| 9 | B oculto | mudar B não altera nenhuma entrada neural; nenhum sensor de B |
| 10 | +2 só na 1ª descoberta global | dois indivíduos, mesma célula: +2 e depois 0 |
| + | Smoke do runner | 3 indivíduos, ≥100 rodadas, ID de teste (nunca o perfil EXP-005) |

Meta: os 264 testes atuais continuam passando; novos testes executados e registrados com o resultado real.

## 5. Riscos e pontos em aberto

- Contagem coletiva só de eventos relevantes não é igual à estimativa de `semantic-context` (que conta todos os passos): documentar o viés.
- Mudar o número de entradas/saídas da rede altera a compatibilidade com cérebros de experimentos anteriores (aceitável: EXP-005 começa do zero).
- Heurística de "repetição comprovada" (D9): aprovada pelo usuário em 2026-11-29 e implementada como módulo puro (`evolution/repetition.py`, CP-015). Falta ligá-la ao `EpisodeRunner` (pacote 6) e ao `penalty_regime` (D10).
- Custo por passo do sensor de mapa e do depósito: medir com um smoke curto (sem executar o EXP-005).
- Não há PR possível sem acesso ao GitHub: a entrega será branch + commits + patch/zip.

## 6. Critério de conclusão

Os 11 critérios do pedido original, mais: testes novos executados com resultado real, `git fetch` feito e comparado, e auditoria final sem pendências. O EXP-005 só será liberado por você.
