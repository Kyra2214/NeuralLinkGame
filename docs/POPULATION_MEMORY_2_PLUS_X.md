# Arquitetura de memória populacional 2+X

## Estado da implementação

A arquitetura 2+X é a arquitetura usada pelo executor A→B. O executor inicia com dez indivíduos ativos por padrão; o tamanho pode ser alterado explicitamente. O gerenciador mantém dois bancos centrais (herança e chat) mais X bancos individuais. O executor também mantém um banco auxiliar isolado por experimento, `collective.sqlite3`, para classificação de descobertas e depósito durável de mensagens; esse arquivo não é compartilhado entre experimentos nem contado por `PopulationMemoryManager.database_count`.

A regra é:
- um banco compartilhado de herança: `heritage.sqlite3`;
- um banco compartilhado de chat: `chat.sqlite3`;
- um banco SQLite por slot individual: `individuals/individual-NNNN.sqlite3`.

Com dez indivíduos ativos, o gerenciador cria doze arquivos SQLite: dois centrais e dez slots individuais. O executor A→B acrescenta um arquivo auxiliar do experimento (`collective.sqlite3`), totalizando treze arquivos SQLite nesse perfil. A quantidade de slots acompanha o pico de população simultânea e slots limpos são reutilizados.

## Bancos compartilhados

### `heritage.sqlite3`

Contém a memória canônica de herança, a classificação global de descobertas e o conhecimento espacial persistente:
- `knowledge_records`: identidade canônica e payload consolidado;
- `knowledge_evidence`: evidências append-only com origem, geração, episódio, tick, resultado e detalhes;
- `individual_knowledge_refs`: referências dos indivíduos para registros canônicos;
- `consolidation_batches`: protocolo idempotente de consolidação e recuperação;
- tabelas de observação espacial do `WorldKnowledgeMemory`.

A classificação global de descoberta continua sendo uma operação do ambiente para atribuir corretamente os +2 da primeira descoberta. Isso não fornece ao cérebro coordenadas, direção ou distância até B.

### `chat.sqlite3`

Contém as mensagens do `WorldKnowledgeMemory`. O canal transmite resultados e evidências estruturadas, sem vetores de ação, coordenadas, posições, direções ou rotas. Descobertas espaciais são publicadas como `experience-note` (resultado factual, sem localização); mensagens antigas do tipo `area-discovery` permanecem no banco para auditoria, mas não são ingeridas nem distribuídas aos cérebros. Os indivíduos leem continuamente com cursor crescente. O executor fecha uma rodada global depois de todos os passos e nascimentos; o TTL de duas rodadas envia mensagens expiradas ao depósito durável no banco auxiliar do experimento antes de apagá-las do chat.

Um recém-nascido começa no maior ID de mensagem existente no instante do nascimento. Portanto, não recebe retroativamente mensagens publicadas antes de existir. Mensagens endereçadas a outro indivíduo não são entregues. Não há fila de pendências.

### Banco auxiliar do experimento: `collective.sqlite3`

O executor A→B mantém neste arquivo as tabelas da `CollectiveMemory` (descobertas, evidências, histórico de validação e reivindicações de recompensa) e da `CollectiveExperienceDeposit` (`archive_cursor`, `context_aggregates` e `discrete_events`). A separação evita que as gravações concorrentes do classificador disputem a transação por rodada da memória de herança/chat. O arquivo é exclusivo do experimento; o depósito é idempotente por cursor e arquiva antes da expiração das mensagens.

## Bancos individuais

Cada arquivo individual reúne, no mesmo SQLite:
- `inherited_refs`: IDs dos conhecimentos herdados e sua origem;
- `local_knowledge` e `local_evidence`: aprendizados próprios e descobertas;
- `semantic_contexts` e `semantic_evidence`: resultados associados aos contextos sensoriais;
- `learned_skills`: habilidades contextuais;
- `interpreted_semantic_evidence`: interpretação de mensagens recebidas;
- `individual_metadata`: versão do schema e identidade do slot.

Os três módulos semânticos usam tabelas separadas no mesmo arquivo individual. Assim não são criados três bancos por indivíduo.

## Herança por referência

No nascimento, `load_inheritance()` consulta uma vez as referências consolidadas do pai, cria as referências do descendente e devolve um snapshot em memória do processo. Os payloads ancestrais não são copiados para o banco individual.

O snapshot é conectado a:
- `SemanticMemory`, para recuperar estatísticas de contextos sensoriais herdados;
- `LearningMemoryRepository`, para consultar habilidades herdadas;
- `SemanticKnowledgeMemory`, para fornecer relações interpretadas herdadas.

Descobertas e outras evidências genéricas também são preservadas nas referências e ficam disponíveis no snapshot do episódio. Ainda não existe um sensor neural específico para consultar cada tipo de descoberta genérica por contexto espacial.

Durante a vida, as consultas contextuais dos sensores usam os dados locais e o snapshot herdado em memória. O cérebro não consulta continuamente o banco central de herança.

## Ciclo de vida conectado

1. **Nascimento:** o executor reserva um slot individual, carrega uma vez as referências ancestrais e inicializa os módulos de memória no mesmo arquivo SQLite.
2. **Vida:** o indivíduo grava seus resultados, habilidades, descobertas e mensagens interpretadas no próprio banco. O chat é consultado para novos resultados e evidências. A aceitação de conhecimento espacial por coordenada foi descontinuada: cada cérebro decide com base em sua própria percepção e nos fatos recebidos, sem receber uma posição para seguir.
3. **Ciclo de comunicação:** todos os indivíduos ativos consultam continuamente o chat. Ao fim de cada rodada global, o TTL avança; mensagens ficam disponíveis durante a rodada de publicação e as duas rodadas seguintes. Antes da expiração, o depósito arquiva os resultados no banco auxiliar do experimento; o cursor idempotente permite repetir o arquivamento se a exclusão do chat falhar.
4. **Morte:** o executor consolida as tabelas genéricas, contextuais, de habilidades e semânticas na herança, preservando evidências e procedência.
5. **Limpeza:** após o commit da herança, as tabelas de dados do banco individual são limpas e o slot pode ser reutilizado.
6. **Vitória:** a memória do vencedor também é consolidada. Vidas ainda ativas no encerramento por limite de rodadas ou interrupção mantêm seus bancos individuais intactos.

## Identidade da evidência semântica recebida

Uma mensagem publicada possui uma única identidade de origem no banco de chat do experimento. Quando vários indivíduos a recebem e a interpretam, cada banco individual pode manter sua interpretação local, mas a consolidação deve preservar a identidade da mensagem original:

- a evidência canônica usa remetente, episódio de origem e `message_id`;
- o receptor não integra a identidade da evidência nem é contado como novo autor;
- a primeira consolidação registra a evidência; consolidações posteriores da mesma mensagem não aumentam contagens;
- mensagens diferentes do mesmo remetente continuam sendo evidências distintas.

Receber, retransmitir ou herdar uma mensagem não equivale a produzir uma observação independente. A identidade canônica não substitui os critérios futuros de validação por fontes independentes.

## Segurança e recuperação

- `knowledge_key` identifica o fato; `evidence_hash` identifica cada evidência.
- Evidências independentes são preservadas mesmo quando compartilham a mesma identidade de conhecimento.
- `consolidation_id` é determinístico por indivíduo e episódio.
- Se o processo cair depois do commit central e antes da limpeza individual, o próximo `PopulationMemoryManager` executa `recover_committed_consolidations()`.
- Slots sem consolidação confirmada não são reutilizados automaticamente. Eles ficam identificados em `orphaned_slots`.
- A limpeza usa `DELETE` nas tabelas de dados e preserva o schema. Não executa `VACUUM` a cada morte.
- Mensagens de chat não recebidas são descartadas no limite do ciclo, sem reentrega posterior.

## Como iniciar o modo 2+X

O executor A→B já usa 2+X por padrão. Para iniciar uma execução nova e separada:

```bash
PYTHONPATH=src python -u -m neural_link_game.examples.run_a_to_b_population
```

Os caminhos padrão desse modo são:
- resultado: `artifacts/a-to-b-2plusx/result.json`;
- memória: `artifacts/a-to-b-2plusx/memory/`.

O tamanho da população pode ser definido com `--population-size X`. A execução continua usando vidas de 400 passos, limite de pontuação -30 e até 5.000 rodadas globais por padrão. O destino continua oculto dos sensores e das decisões.

## Validação pendente

A integração foi conectada no código, mas ainda precisa passar pela validação automatizada e por uma execução experimental isolada. Não iniciar sobre diretórios de artefatos existentes. A primeira validação deve usar um diretório de artefatos vazio e conferir:
1. criação de exatamente dois bancos centrais (`heritage.sqlite3` e `chat.sqlite3`), X bancos individuais e um banco auxiliar do experimento (`collective.sqlite3`);
2. leitura de herança no nascimento e ausência de leituras do banco de herança pelos sensores durante a vida;
3. persistência local de descobertas, resultados, habilidades e mensagens interpretadas;
4. consulta contínua do chat, expiração TTL após duas rodadas e arquivamento transacional antes da limpeza;
5. consolidação idempotente e reutilização segura dos bancos individuais;
6. preservação dos bancos das vidas ainda ativas se a execução for interrompida.
