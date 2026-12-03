# Arquitetura de memória populacional 2+X

## Estado da implementação

A arquitetura 2+X está conectada ao executor A/B como modo opt-in; o modo legado continua padrão.

A regra é:
- um banco compartilhado de herança: `heritage.sqlite3`;
- um banco compartilhado de chat: `chat.sqlite3`;
- um banco SQLite por slot individual: `individuals/individual-NNNN.sqlite3`.

Com cinco indivíduos ativos, a execução cria sete arquivos SQLite. A quantidade de slots individuais acompanha o pico de população simultânea e os slots limpos são reutilizados. O modo legado continua sendo o padrão para não alterar a execução EXP-002 nem seus caminhos de artefatos.

## Bancos compartilhados

### `heritage.sqlite3`

Contém a memória canônica de herança, a classificação global de descobertas e o conhecimento espacial persistente:
- `knowledge_records`: identidade canônica e payload consolidado;
- `knowledge_evidence`: evidências append-only com origem, geração, episódio, tick, resultado e detalhes;
- `individual_knowledge_refs`: referências dos indivíduos para registros canônicos;
- `consolidation_batches`: protocolo idempotente de consolidação e recuperação;
- tabelas da `CollectiveMemory`: classificação global de descobertas e evidências;
- tabelas de observação espacial do `WorldKnowledgeMemory`.

A classificação global de descoberta continua sendo uma operação do ambiente para atribuir corretamente os +2 da primeira descoberta. Isso não fornece ao cérebro coordenadas, direção ou distância até B.

### `chat.sqlite3`

Contém o canal temporário de mensagens coletivas do `WorldKnowledgeMemory`. Mensagens factuais tipadas `world-fact` e `green-discovery` podem transportar coordenadas e relações do mundo; comandos, vetores de ação, movimentos e rotas continuam proibidos. Uma mensagem com localização pode virar uma oferta espacial pendente para avaliação do cérebro, sem obrigar o indivíduo a segui-la.

O TTL padrão é de duas rodadas globais da população. As mensagens são lidas com cursor crescente e arquivadas antes da exclusão. Mensagens endereçadas a outro indivíduo não são entregues. A limpeza do chat não apaga o catálogo geral de fatos.

### Catálogo geral em `world-knowledge.sqlite3`

A tabela append-only `world_facts` armazena fatos estruturados por mapa/revisão, com categoria, chave, payload, autor, geração, episódio, tick, confiança e estado. O catálogo pode representar mapa, missões, NPCs, inimigos, itens, habilidades, obstáculos e relações. `EpisodeRunner.report_world_fact()` grava o fato e o publica no chat; os resultados estruturados enviados pelo chat também são consolidados no catálogo.

No nascimento, o indivíduo lê um snapshot do catálogo e o materializa em sua memória semântica individual. Durante a vida, esse snapshot não é atualizado por consultas ao SQL geral: novas descobertas chegam pelo chat temporário. Assim, vivos e recém-nascidos têm caminhos de informação diferentes, como definido pela regra 2+X.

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
3. **Ciclo de comunicação:** cada indivíduo ativo ingere mensagens novas durante a vida; o TTL padrão mantém o chat por duas rodadas globais e arquiva as mensagens antes da limpeza.
4. **Morte:** o executor consolida as tabelas genéricas, contextuais, de habilidades e semânticas na herança, preservando evidências e procedência.
5. **Limpeza:** após o commit da herança, as tabelas de dados do banco individual são limpas e o slot pode ser reutilizado.
6. **Vitória:** a memória do vencedor também é consolidada. Vidas ainda ativas no encerramento por limite de rodadas ou interrupção mantêm seus bancos individuais intactos.

## Segurança e recuperação

- `knowledge_key` identifica o fato; `evidence_hash` identifica cada evidência.
- Evidências independentes são preservadas mesmo quando compartilham a mesma identidade de conhecimento.
- `consolidation_id` é determinístico por indivíduo e episódio.
- Se o processo cair depois do commit central e antes da limpeza individual, o próximo `PopulationMemoryManager` executa `recover_committed_consolidations()`.
- Slots sem consolidação confirmada não são reutilizados automaticamente. Eles ficam identificados em `orphaned_slots`.
- A limpeza usa `DELETE` nas tabelas de dados e preserva o schema. Não executa `VACUUM` a cada morte.
- Mensagens de chat não recebidas são descartadas no limite do ciclo, sem reentrega posterior.

## Como iniciar o modo 2+X

O modo legado continua padrão. Para iniciar uma execução nova e separada:

```bash
PYTHONPATH=src python -u -m neural_link_game.examples.run_a_to_b_population --memory-architecture 2+x
```

Os caminhos padrão desse modo são:
- resultado: `artifacts/a-to-b-2plusx/result.json`;
- memória: `artifacts/a-to-b-2plusx/memory/`.

O tamanho da população pode ser definido com `--population-size X`. A execução continua usando vidas de 400 passos, limite de pontuação -30 e até 5.000 rodadas globais por padrão. O destino continua oculto dos sensores e das decisões.

## Validação pendente

A integração foi conectada no código, mas ainda precisa passar pela validação automatizada e por uma execução experimental isolada. Não iniciar sobre diretórios de artefatos existentes. A primeira validação deve usar um diretório de artefatos vazio e conferir:
1. criação de exatamente dois bancos compartilhados e X bancos individuais;
2. leitura de herança no nascimento e ausência de leituras do banco de herança pelos sensores durante a vida;
3. persistência local de descobertas, resultados, habilidades e mensagens interpretadas;
4. limpeza do chat a cada 100 rodadas, sem mensagens antigas para recém-nascidos;
5. consolidação idempotente e reutilização segura dos bancos individuais;
6. preservação dos bancos das vidas ainda ativas se a execução for interrompida.
