# Atualização da auditoria: herança semântica e acesso neural
Data: 2026-12-07
Branch: `fix/key-door-chat-stall-audit-2026-12-07`

## Escopo

Inspeção estática do carregamento de herança, memória semântica, sensores e dimensões neurais no executor A→B, além dos testes de integração. Nenhum código de produção ou teste foi alterado. Nenhum teste foi executado nesta etapa. Nenhum CI, PR ou merge foi iniciado.

## 1. Herança de conhecimento semântico está ligada ao nascimento

O executor A→B chama `PopulationMemoryManager.load_inheritance()` ao criar uma vida. A memória individual recebe referências para conhecimento consolidado e snapshots de fatos ainda não consolidados do pai vivo.

A fábrica da vida passa `inherited_knowledge` para:
- `SemanticMemory`;
- `LearningMemoryRepository`;
- `SemanticKnowledgeMemory`.

A consolidação preserva evidências canônicas, referências de origem e agregados por tipo. A consulta detalhada de evidência canônica é paginada e lazy, evitando copiar o histórico bruto inteiro para cada descendente.

Isso confirma que a herança não é apenas genética: há transferência de conhecimento e evidências, com proveniência.

## 2. Lacuna confirmada: relações herdadas não entram na consulta detalhada

`SemanticKnowledgeMemory.__init__()` extrai registros herdados do tipo `semantic-relation` e os guarda em `_inherited_relations`.

O método `features()` soma os agregados herdados aos agregados locais e retorna quatro valores:
1. presença/volume de evidência;
2. proporção de sucessos;
3. proporção de falhas;
4. confiança média agregada.

Porém, `query_relation()` consulta somente a tabela SQLite local. Não combina os registros em `_inherited_relations`, nem consulta a evidência canônica lazy do repositório de herança.

Consequência: o descendente pode apresentar ao cérebro sinais agregados de conhecimento sem que a API de consulta semântica consiga devolver a relação herdada específica e sua proveniência. O conteúdo existe no objeto de herança, mas não está integrado à consulta semântica usada para raciocínio.

Os testes de integração atuais cobrem herança de `semantic-context` e `learned-skill`, além dos quatro sinais semânticos coletivos. Os testes de relação semântica verificam consulta local e aceitação de mensagem, mas não comprovam que uma relação consolidada do ancestral possa ser consultada pelo descendente por `query_relation()`.

## 3. O cérebro recebe resumo, não conteúdo semântico específico

`CollectiveSemanticSensor` fornece quatro entradas agregadas via `SemanticKnowledgeMemory.features()`. Não fornece a relação, os objetos envolvidos, a consequência, a origem nem a evidência individual.

O executor A→B conecta esse sensor ao conjunto sensorial do indivíduo, portanto é correto dizer que o cérebro recebe sinais semânticos. Mas não é correto concluir que o cérebro consegue examinar o conteúdo de cada descoberta.

A distinção necessária:
- sensor agregado: informa que existe conhecimento e resume resultados;
- memória consultável: permite recuperar uma relação específica e seu escopo;
- decisão neural: permite escolher se examina, aceita, ignora, testa ou utiliza uma hipótese.

Hoje há o primeiro. A consulta local existe como API, mas a consulta herdada está incompleta e não foi encontrada uma ligação neural direta para consulta por relação específica.

## 4. Receber e aceitar ainda não são decisões neurais completas

`accept_collective_semantic_message(message_id)` é uma API explícita e idempotente. Ela impede que a simples chegada de uma mensagem a transforme automaticamente em evidência semântica local.

Porém:
- a API exige um ID escolhido externamente;
- o cérebro não recebe uma entrada individual por mensagem pendente;
- não foi encontrado output neural para aceitar ou ignorar uma mensagem semântica específica;
- a decisão neural espacial existente trata ofertas espaciais e não substitui a decisão semântica;
- a observação recebe sinais agregados de conhecimento já interpretado, não uma fila de hipóteses examináveis.

O contrato desejado exige oportunidade real de decisão individual. A aceitação não deve ser simulada por chamada automática, nem por seleção externa que o cérebro não controla.

## 5. Atenção à mistura de confiança e agregados herdados

A consolidação de `semantic-relation` guarda contagens de sucesso, falha, parcial e soma de confiança. A memória semântica herda esses agregados e os usa em `features()`.

Isso preserva volume e tendências, mas não basta para avaliar independência de evidências, remetentes, episódios, contradições ou escopo. A consulta detalhada deve combinar evidência local e herdada, sem duplicar registros, preservando proveniência e distinguindo relatos da mesma origem de confirmações independentes.

A correção não deve simplesmente somar os mesmos dados novamente. A evidência canônica deve ter identidade estável e a consulta deve deduplicar por hash/ID.

## 6. Matriz adicional de regressão

- Ancestral registra uma relação semântica com evidência e proveniência.
- A relação é consolidada e herdada pelo descendente.
- Descendente consulta a mesma relação por `query_relation()` e recupera evidências, origem, episódios e resultados.
- Consulta local + herdada não duplica evidência.
- Snapshot do pai vivo é consultável antes da consolidação, sem publicar prematuramente dados na herança global.
- Evidência consolidada depois do nascimento é reconciliada sem perda nem duplicação.
- Contradição local posterior aparece junto da evidência herdada e altera a hipótese, sem apagar a origem.
- Sensor agregado continua com dimensão estável e não substitui consulta de conteúdo.
- O cérebro pode examinar mensagens individuais pendentes e decidir aceitar/ignorar, sem ação automática.
- Mensagem ignorada não entra na memória semântica aceita.
- Uma mensagem aceita permanece hipótese com proveniência, não verdade automaticamente validada.
- A decisão de usar uma relação herdada não impõe rota, ação ou objetivo ao indivíduo.
- Nenhum conteúdo de B ou dado espacial privado entra na consulta herdada ou na observação neural.

## 7. Contrato neural necessário

A arquitetura deve separar quatro capacidades:

1. **Perceber disponibilidade:** saber que existem experiências/mensagens pendentes ou hipóteses relevantes.
2. **Examinar conteúdo:** consultar uma unidade específica, com contexto e proveniência, sem receber rota nem coordenadas privilegiadas.
3. **Decidir:** aceitar, ignorar, adiar, testar ou rejeitar uma hipótese por ação do próprio indivíduo.
4. **Usar:** recuperar conhecimento aceito no momento em que uma situação relevante aparece, podendo ainda testar se ele se aplica.

Essas capacidades não devem ser codificadas como uma lista de tipos de eventos. O conteúdo deve seguir um contrato de experiência extensível, com classificadores e política de acesso.

## 8. Conclusão

A linhagem transfere conhecimento e o cérebro recebe sinais agregados de memória semântica. Entretanto, o caminho ainda não fecha o ciclo entre relação herdada, consulta detalhada, decisão neural e uso contextual. A lacuna mais objetiva é `query_relation()` ignorar `_inherited_relations`, apesar de `features()` já contabilizá-las.

Próximo passo da auditoria: conferir o ciclo de vida da memória herdada em descendentes múltiplos e a reconciliação entre snapshot vivo, consolidação tardia e consulta, além de mapear a expansão/compatibilidade dos cérebros quando as entradas de consulta e interação forem introduzidas.

**Status:** auditoria estática concluída nesta etapa; sem alterações no motor/testes e sem execução de testes.
