# Arquitetura de memória populacional 2+X

## Estado da implementação

A infraestrutura inicial está no módulo `neural_link_game.memory.population_memory`. Ela foi adicionada como camada nova e isolada. O executor A/B existente ainda não foi migrado para ela; por isso, os experimentos atuais continuam usando seus bancos e classes anteriores até a integração ser concluída.

A regra arquitetural é **2 + X**:
- um banco compartilhado de herança;
- um banco compartilhado de chat;
- um banco individual por indivíduo ativo.

Com cinco indivíduos ativos, são sete bancos SQLite. Com vinte, são vinte e dois. Os arquivos individuais são slots reutilizáveis: um slot só volta à população depois da consolidação confirmada e da limpeza de seus dados de vida.

## Bancos compartilhados

### `heritage.sqlite3`

Mantém:
- `knowledge_records`: identidade canônica e payload consolidado de cada conhecimento;
- `knowledge_evidence`: evidências append-only, com autor, geração, episódio, tick, resultado e detalhes;
- `individual_knowledge_refs`: referências dos indivíduos para registros canônicos, preservando a origem original;
- `consolidation_batches`: protocolo idempotente de consolidação e recuperação.

A identidade do conhecimento é definida por `knowledge_key`. Evidências têm hash próprio, então uma mesma descoberta pode ter uma identidade canônica sem apagar tentativas independentes, confirmações, fracassos ou contradições.

### `chat.sqlite3`

Mensagens são agrupadas por `cycle_id`. Cada indivíduo consulta as mensagens endereçadas a ele ou transmitidas à população. Ao encerrar o ciclo, `clear_cycle()` descarta todas as mensagens daquele ciclo, inclusive as que ninguém recebeu. Não existe fila de pendências nem entrega retroativa.

A limpeza do ciclo deve ocorrer somente depois que a população ativa tiver tido sua oportunidade de leitura. A coordenação dos ciclos de 100 rodadas será conectada ao executor na etapa de integração.

## Bancos individuais

Cada arquivo individual contém:
- `inherited_refs`: somente IDs dos conhecimentos herdados e sua origem;
- `local_knowledge`: fatos aprendidos durante a vida atual;
- `local_evidence`: evidências produzidas ou interpretadas pelo indivíduo;
- `individual_metadata`: versão do schema e identidade do slot.

O indivíduo não recebe uma cópia recursiva dos bancos ancestrais. No nascimento, `load_inheritance()` consulta as referências consolidadas do pai uma única vez, materializa o snapshot necessário em memória do processo e grava localmente apenas os IDs de referência. O snapshot retornado deve ser mantido pelo episódio como contexto herdado; a camada de decisão ainda será adaptada para consumi-lo. Depois do nascimento, esta API não exige novas consultas ao banco central para acessar o snapshot já carregado.

O conhecimento aprendido durante a vida é gravado no banco individual. A API `record_knowledge()` registra a identidade do fato separadamente de cada evidência.

## Ciclo de vida

1. **Nascimento:** `acquire(individual_id)` reserva um slot vazio. `load_inheritance(parent_id=...)` carrega uma única vez o conhecimento ancestral já consolidado.
2. **Vida:** o indivíduo trabalha em seu banco individual e consulta o chat do ciclo atual. A herança central não participa do caminho normal de decisão.
3. **Comunicação:** `ChatMemory.read_cycle()` entrega apenas mensagens disponíveis naquele ciclo. Mensagens não recebidas não ficam pendentes.
4. **Morte:** `consolidate_and_release()` grava fatos e evidências na herança em uma transação, cria o lote de consolidação e confirma o commit.
5. **Limpeza:** somente depois do commit central o banco individual é limpo e o slot liberado.
6. **Novo nascimento:** o slot limpo pode ser reutilizado sem criar outro arquivo.

## Segurança e recuperação

- `knowledge_key` identifica o fato; `evidence_hash` identifica a evidência individual.
- Inserções de evidência são idempotentes.
- `consolidation_id` é determinístico por indivíduo e episódio.
- Se o processo cair depois do commit central e antes da limpeza individual, o próximo `PopulationMemoryManager` chama `recover_committed_consolidations()`, limpa o slot e marca o lote como concluído.
- Slots encontrados sem consolidação confirmada não são reutilizados automaticamente. Eles aparecem em `orphaned_slots`, evitando que um reinício sobrescreva dados de uma vida interrompida antes do commit.
- A limpeza usa `DELETE` nas tabelas de dados e preserva o schema. Não executa `VACUUM` a cada morte.
- O banco de herança mantém evidências originais. Deduplicação não significa apagar proveniência.

## API inicial

```python
from neural_link_game.memory.population_memory import PopulationMemoryManager

memory = PopulationMemoryManager("artifacts/experiment/memory")

individual = memory.acquire("agent-0001")
inherited = memory.load_inheritance(
    parent_id=None,
    child_id="agent-0001",
    child_memory=individual,
)

# Durante a vida:
individual.record_knowledge(
    knowledge_key="area:84:classification",
    kind="area-discovery",
    payload={"area": 84, "classification": "green"},
    individual_id="agent-0001",
    generation=0,
    episode_id="episode-0001",
    tick=12,
    outcome="success",
    evidence={"observation": "entered-unknown-area"},
)

# No encerramento da vida:
memory.consolidate_and_release(
    individual_id="agent-0001",
    generation=0,
    episode_id="episode-0001",
)
memory.close()
```

## Etapas de integração ainda necessárias

Esta primeira entrega fornece o armazenamento e o protocolo de ciclo de vida, mas não declara a migração completa do executor. Próximas etapas:
1. conectar o gerenciador à criação e ao encerramento de cada episódio;
2. mover memória semântica, habilidades aprendidas e interpretação do chat para o arquivo individual, evitando colisões de nomes de tabelas;
3. fazer os sensores e o cérebro consumirem o snapshot herdado carregado no nascimento;
4. separar o produtor de mensagens do chat e consolidar as mensagens efetivamente interpretadas no banco individual;
5. executar a limpeza do chat no limite de cada ciclo de 100 rodadas, depois da oportunidade de leitura dos indivíduos ativos;
6. consolidar todos os tipos de aprendizado relevantes na morte, com testes de queda e repetição;
7. validar o novo executor em diretório de experimento separado, sem reaproveitar ou alterar os artefatos EXP-002 existentes.

A infraestrutura nova não deve ser conectada ao experimento em andamento. A migração ocorrerá em um executor/experimento separado, preservando os bancos atuais para comparação.
