# Auditoria: aprendizagem contínua, retenção e revisão de memória

**Data:** 2026-12-07  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Escopo:** inspeção estática dos módulos de memória, validação de habilidades, evidência semântica, persistência individual e herança.  
**Limite:** nenhum teste foi executado nesta etapa. Os achados descrevem o código lido, não resultados de experimento comportamental.

## 1. Resumo executivo

O projeto já possui mecanismos parciais de atualização do conhecimento:

- `LearningMemoryRepository` acumula resultados positivos e negativos para padrões contexto-ação.
- Uma habilidade pode passar a `validated` após três sucessos e mais sucessos que falhas.
- Uma habilidade pode passar a `refuted` após três falhas e quando falhas igualam ou superam sucessos.
- `SemanticKnowledgeMemory` mantém evidências semânticas append-only com remetente, geração, episódio, tick, contexto e consequências.
- A memória individual mantém evidências locais append-only, enquanto o payload agregado associado à chave de conhecimento pode ser atualizado.
- A herança transporta agregados e referências às evidências canônicas.

Isso ainda não constitui uma política geral de aprendizagem contínua. Não foi encontrado um ciclo transversal que detecte mudança ambiental, identifique conhecimento obsoleto, reavalie hipóteses, preserve a história e atualize o estado de validade usado pelo cérebro.

## 2. Habilidades aprendidas: validação e refutação

Arquivo: `src/neural_link_game/memory/learning_memory.py`.

### Comportamentos confirmados

- A assinatura de contexto é SHA-256 de observações arredondadas para uma casa decimal.
- A chave da habilidade combina o hash do contexto com a ação arredondada para duas casas decimais.
- Movimento sem recompensa nem consequência relevante não é registrado como aprendizagem.
- Falha isolada não cria habilidade permanente; ela só atualiza uma chave que já existe.
- Três sucessos e sucessos maiores que falhas validam a habilidade.
- Três falhas, quando iguais ou superiores aos sucessos, refutam o padrão.
- A consulta local retorna apenas registros com status `validated`.
- Registros refutados permanecem no SQLite, mas deixam de aparecer na consulta normal de habilidades.

### Lacunas

1. **Sem envelhecimento:** existem `first_seen` e `last_seen`, mas não há política de expiração, decaimento, revisão por idade ou arquivamento de habilidades.
2. **Sem revalidação por mudança de contexto:** a consulta é por hash exato da observação. Uma observação diferente não recupera uma habilidade potencialmente relacionada nem declara a anterior obsoleta.
3. **Sem teste periódico de validade:** não há mecanismo geral que solicite nova evidência para habilidades antigas antes de continuar expondo-as como validadas.
4. **Sem estado intermediário de revisão:** os estados observados são `candidate`, `validated` e `refuted`. Não há `stale`, `under_review`, `context_changed` ou equivalente.
5. **Confiança simples:** a confiança retornada é sucessos divididos pelo total de evidências. Não incorpora independência dos indivíduos, diversidade de episódios, idade, mudança de ambiente ou contradição contextual.
6. **Ordenação por contagem e recompensa:** a consulta ordena por sucessos e recompensa acumulada, sem considerar recência ou validade contextual.

A refutação atual é útil, mas não resolve a obsolescência. Uma estratégia pode ter funcionado muitas vezes no passado e deixar de funcionar após mudança de física, objeto, ferramenta, corpo ou regra.

## 3. Evidência semântica: história preservada, conclusão ainda pouco revisável

Arquivo: `src/neural_link_game/memory/semantic_knowledge.py`.

### Comportamentos confirmados

- Cada mensagem interpretada é persistida com proveniência.
- A tabela é append-only e deduplica por `message_id`.
- Reutilizar o mesmo ID com conteúdo/origem diferente gera erro.
- Consultas preservam evidências individuais e contam sucesso, falha e resultado parcial.
- Relações são consultadas com escopo exato de sujeito, relação e objeto.
- Evidências herdadas são agregadas em `features()`, enquanto a consulta `query_relation()` lê o SQLite local.

### Lacunas

1. **Sucesso único pode parecer certeza:** `hypothesize_tool_material()` considera a hipótese apoiada quando existe ao menos um sucesso. A confiança é sucessos/(sucessos + falhas + parciais). Um único sucesso isolado resulta em confiança 1.0.
2. **Evidência desconhecida fora do denominador:** resultados que não pertencem aos conjuntos reconhecidos de sucesso/falha/parcial não reduzem nem aumentam esse denominador.
3. **Sem estado explícito da hipótese:** evidência e hipótese retornada não têm ciclo de vida persistido para distinguir provisória, corroborada, contestada, refutada, obsoleta ou reaberta.
4. **Sem atualização por mudança ambiental:** não há revisão automática quando propriedades, ferramentas, corpo, regras ou condições mudam.
5. **Herança sem consulta relacional completa:** relações herdadas alimentam sinais agregados, mas `query_relation()` não consulta diretamente `_inherited_relations`. Isso limita a revisão específica de evidências herdadas.
6. **Sem teste de contradição longitudinal:** o modelo conserva registros, mas não foi identificado um mecanismo universal que detecte quando evidência nova contradiz uma hipótese antiga e atualize sua validade sem apagar a história.

A confiança deve representar qualidade e suporte da evidência, não apenas uma razão aritmética sobre os resultados reconhecidos.

## 4. Memória individual: payload mutável e evidência append-only

Arquivo: `src/neural_link_game/memory/population_memory.py`.

O repositório individual mantém `local_knowledge` e `local_evidence` separadamente. Ao registrar conhecimento com uma chave já existente, o payload agregado é atualizado por `ON CONFLICT ... DO UPDATE`, enquanto a nova evidência é inserida de forma append-only e deduplicada por hash.

Essa separação é útil: o resumo pode mudar sem apagar a trilha histórica. Porém, a arquitetura precisa garantir que:

- cada versão do payload tenha ligação clara com as evidências que a sustentam;
- atualização de conclusão não reescreva a interpretação histórica da evidência;
- consultas não confundam payload atual com payload válido em um momento passado;
- revisões e refutações sejam registradas como novos eventos de conhecimento, com proveniência.

A inspeção também mostra referências herdadas e snapshots privados, mas não um mecanismo geral de política de retenção semântica por indivíduo.

## 5. Retenção, esquecimento e capacidade

Nos caminhos inspecionados:

- não foi encontrada política geral de esquecimento por baixa utilidade;
- não foi encontrada política geral de decaimento temporal para habilidades;
- não foi encontrada política de revalidação antes de reutilizar conhecimento antigo;
- não foi encontrada política unificada de limite de capacidade que diferencie evidência histórica, resumo recuperável e conhecimento ativo;
- a memória semântica mantém evidências append-only, o que protege a história, mas exige que consultas e índices consigam lidar com acúmulo ao longo de muitas gerações.

Isso não prova que todo o repositório careça de qualquer limpeza operacional. O achado é mais restrito: nos módulos e caminhos analisados, não há contrato geral de retenção cognitiva que determine o que continua ativo, o que precisa ser revisto, o que pode ser arquivado e o que nunca deve ser apagado.

## 6. Distinções arquiteturais necessárias

A futura arquitetura deve separar explicitamente:

1. **Evidência histórica:** registro imutável de observação, tentativa, consequência, origem e contexto.
2. **Interpretação atual:** explicação que o indivíduo ou sistema atribui à evidência neste momento.
3. **Estado de validade:** provisória, corroborada, contestada, refutada, obsoleta ou em revisão.
4. **Disponibilidade para recuperação:** se o conteúdo está ativo, arquivado, compactado ou sob demanda.
5. **Uso comportamental:** se o indivíduo decidiu considerar a informação em uma decisão específica.
6. **Resultado do uso:** se a aplicação confirmou, enfraqueceu ou contradisse a interpretação.

Esquecer operacionalmente não deve apagar evidência histórica. Arquivar não deve significar refutar. Refutar uma hipótese não deve apagar tentativas que a sustentaram no passado.

## 7. Contrato de aprendizagem contínua proposto

Sem definir algoritmo ou limiar prematuramente, o sistema futuro deve permitir:

- detectar que o contexto mudou sem assumir que toda memória antiga ficou falsa;
- recuperar conhecimentos potencialmente relacionados, preservando o escopo original;
- marcar conhecimentos que precisam de revisão;
- formular uma previsão antes de reutilizar uma hipótese incerta;
- registrar a tentativa e sua consequência com vínculo causal;
- fortalecer, enfraquecer, dividir por contexto ou refutar a hipótese;
- preservar evidências contraditórias e sua proveniência;
- distinguir falha da estratégia, falha de execução e mudança das condições;
- arquivar conteúdo pouco usado sem removê-lo da história;
- recuperar habilidade arquivada quando contexto relevante reaparecer;
- evitar que uma habilidade antiga e validada seja tratada como ordem ou ação prescrita.

A revisão deve ser autônoma e contextual. Não deve virar um mecanismo de recompensa por perseguir B nem impor um currículo fixo de aprendizagem.

## 8. Testes de regressão necessários

1. Uma habilidade validada continua consultável enquanto o contexto e as condições relevantes permanecem compatíveis.
2. Mudança de ambiente marca conhecimento como necessitando revisão, sem apagar evidências anteriores.
3. Uma habilidade refutada não é oferecida como validada na consulta normal.
4. Nova evidência positiva pode reabrir uma hipótese refutada sem apagar as falhas antigas.
5. Uma hipótese sustentada por um único relato não é rotulada como corroborada ou certa.
6. Evidências de indivíduos, episódios e gerações independentes são distinguidas de repetições da mesma origem.
7. Resultados desconhecidos/parciais não desaparecem do cálculo de suporte.
8. Contradições preservam ambos os lados e atualizam o estado atual da hipótese.
9. Arquivamento reduz o conjunto ativo, mas o conteúdo continua recuperável.
10. Recuperação de memória arquivada não transforma automaticamente conteúdo antigo em verdade atual.
11. Descendente consegue consultar a proveniência específica de uma relação herdada.
12. A compactação de memória preserva os vínculos entre resumo, evidências e versões.
13. Uma habilidade antiga não domina uma nova apenas por ter maior contagem histórica quando o contexto mudou.
14. Uma estratégia obsoleta pode voltar a ser útil em contexto anterior sem ser generalizada para o novo.
15. A memória continua isolada por experimento e não importa evidências de outra execução.
16. O processo de revisão não recebe posição, distância, direção, rota ou qualquer pista privilegiada de B.

## 9. Conclusão

O projeto já possui peças importantes para aprendizagem cumulativa: evidência persistente, validação por repetição, refutação por falhas e herança. A lacuna não é ausência total de memória ou de revisão, mas ausência de um **ciclo universal de manutenção do conhecimento ao longo do tempo**.

A próxima etapa arquitetural deve conectar mudança de contexto, recuperação, previsão, teste, revisão de validade e retenção, sem sacrificar proveniência nem autonomia individual.

Nenhuma alteração de código de produção foi realizada. Nenhum teste foi executado nesta auditoria.
