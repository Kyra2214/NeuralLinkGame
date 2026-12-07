# Auditoria: validade experimental, métricas e evidência causal

**Data:** 2026-12-07  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Escopo:** avaliação populacional, relatórios de geração, persistência de experimentos, benchmark multi-seed e observabilidade.  
**Limite:** inspeção estática. Nenhum benchmark ou teste foi executado nesta etapa.

## 1. Resumo executivo

O projeto possui uma infraestrutura experimental considerável:

- avaliação individual e populacional;
- dois modos de ranking (`score` e `stable`);
- métricas de conclusão, sobrevivência, descobertas individuais, células visitadas, mortes, passos e novidade genética;
- relatórios e tendências por geração;
- agregação de generalização por fase e repetição;
- persistência de gerações, episódios, snapshots de cérebro, trajetórias, observações, traces, deltas de pesos e versões de conhecimento;
- benchmark multi-seed comparando evolução com controle aleatório reproduzível;
- ferramentas de observabilidade para examinar episódios e atividade neural.

A infraestrutura permite investigar muito mais do que o score final. Porém, métricas descritivas, persistência de rastros e comparação com baseline não equivalem automaticamente a evidência causal. Também existem lacunas de estatística entre seeds, identificação imutável da versão executada e separação entre desempenho, aprendizagem, transferência e contribuição de cada mecanismo.

## 2. Avaliação e ranking populacional

Arquivo: `src/neural_link_game/evolution/evaluation.py`.

### Comportamentos confirmados

- `ranking_mode="score"` usa score bruto como critério primário.
- `ranking_mode="stable"` usa chave reavaliável baseada em conclusão, progresso binário, descobertas individuais, células distintas, sobrevivência, mortes, caminhos errados, passos e novidade genética.
- `stable_score()` exclui `discovery.new` e `exploration.pressure`, pois dependem do estado global compartilhado.
- `individual_discovery_count()` usa identidade da descoberta e não recompensa global.
- `individual_progress()` é binário: missão concluída ou não. Não mede aproximação espacial a B.
- `evaluate_generalization()` agrega repetições por fase, preservando contagem de execuções e sucessos por fase.
- `measure_population_diversity()` mede diversidade genética por distância e genomas únicos.

### Limites

1. O modo padrão do avaliador é `score`; o modo `stable` precisa estar explicitamente configurado.
2. O ranking estável é uma ordem lexicográfica. Descobertas e células distintas têm prioridade antes de sobrevivência e custos, não um modelo estatístico de qualidade.
3. `progress` é binário, não mede competência parcial ou aprendizagem transferível.
4. Descobertas e células visitadas são indicadores de exploração, mas não demonstram compreensão, causalidade ou utilidade futura.
5. Novidade genética mede diferença de parâmetros/topologia, não novidade comportamental nem capacidade cognitiva.
6. A avaliação de generalização fornece taxas e médias por fase, mas não calcula incerteza estatística nem intervalos de confiança.

Essas métricas são úteis e devem continuar distintas. Não se deve condensar exploração, conclusão, aprendizagem, diversidade e sobrevivência em um único número sem explicitar o que ele significa.

## 3. Relatórios e tendências por geração

Arquivo: `src/neural_link_game/evolution/reporting.py`.

O relatório de geração registra tamanho da população, melhor/pior/média de score, taxa de conclusão, taxa de sobrevivência, diversidade, eliminados e IDs dos três primeiros.

As tendências calculam diferenças entre gerações consecutivas para melhor score, score médio e distância genética média.

Limites identificados:

- não há distribuição completa de cada métrica no relatório compacto;
- não há variância, desvio padrão ou intervalo de confiança por geração;
- diferenças consecutivas podem refletir mudança de seed, população, fase, regra ou estado global, se a comparação for feita entre experimentos incompatíveis;
- tendência positiva de score não identifica qual mecanismo causou a mudança;
- tendência de diversidade não mostra, por si só, diversidade de estratégias ou comportamento.

O relatório detalhado por indivíduo existe em outros artefatos, então a limitação é do resumo e da análise, não ausência total de dados brutos.

## 4. Persistência de experimentos e rastreabilidade

Arquivo: `src/neural_link_game/lab/repository.py`.

### Dados persistidos confirmados

Cada geração guarda:

- IDs da fase e revisão;
- seed da população;
- versão do código quando disponível nos metadados do episódio;
- versões de conhecimento;
- relatório, avaliação, seleção e diversidade;
- resultados individuais, métricas, status e razão de encerramento;
- contagem de ações, observações e traces;
- seed do episódio e seed do experimento quando disponíveis;
- trajetórias e eventos de descoberta;
- snapshot do cérebro, configuração de rede, quantidade de parâmetros e hash SHA-256 do genoma;
- diferenças de pesos entre pais e filhos;
- snapshot da memória coletiva, quando configurado.

A publicação de sidecars e registros de geração é imutável; repetição idêntica pode reparar o manifesto, enquanto conteúdo divergente é recusado. Há lock na atualização concorrente do manifesto.

### Lacunas de rastreabilidade

1. `ExperimentMetadataBuilder` define `code_version` como texto fixo `0.1.0`, não como SHA Git imutável. Isso não identifica exatamente o código-fonte executado.
2. O registro da geração coleta `code_version` dos metadados do episódio. Se esse valor estiver ausente, o campo fica nulo.
3. A geração registra uma seed populacional e também seeds de episódios, mas a auditoria de comparação precisa confirmar que todos os parâmetros aleatórios relevantes (mutação, seleção, sensores, ambiente, controle e execução paralela) podem ser reconstruídos.
4. O manifesto identifica a configuração inicial, mas alterações dinâmicas de parâmetros durante o experimento precisam ser registradas como eventos/versionamento próprios para reconstrução integral.
5. Snapshot de pesos e hash do genoma ajudam a identificar o cérebro, mas não substituem a identificação da versão do código, schemas sensoriais e políticas executadas.

Não foi demonstrado que os experimentos atuais sejam irrecuperáveis. O ponto é que a rastreabilidade deve identificar precisamente o código e todas as configurações efetivas, não apenas uma versão declarativa.

## 5. Benchmark multi-seed e controle aleatório

Arquivo: `src/neural_link_game/lab/evolution_benchmark.py`.

### Comportamentos confirmados

- O benchmark executa seeds independentes.
- Cada seed executa evolução por várias gerações.
- Há controle aleatório com população e limite de passos correspondentes.
- O controle recebe a mesma política de encerramento de vida.
- O relatório preserva resultados por seed, histórico de gerações e resultados individuais do controle.
- O benchmark registra médias agregadas, diversidade genética e vereditos por seed.
- A interpretação explícita afirma que resultados são descritivos e não provam causalidade ou generalização.

### Limites

1. Agregados principais usam médias simples entre seeds; não há desvio padrão, intervalo de confiança, bootstrap ou teste estatístico.
2. O relatório preserva valores por seed, o que permite análise posterior, mas não fornece sozinho estimativa de incerteza.
3. A comparação evolução versus controle aleatório é um baseline útil, mas não isola efeitos de herança, chat, memória semântica, curiosidade, topologia ou qualquer outro subsistema.
4. Comparar a média final com a primeira geração não é um desenho experimental de ablação nem prova que um componente causou a melhoria.
5. O benchmark usa uma fase de rota simples e uma configuração específica. Resultado nessa fase não prova generalização para objetos, ferramentas, portas, chefes, jogos ou tarefas com mecânicas diferentes.
6. O campo de progresso do benchmark usa distância ao objetivo para análise de pesquisa do controle e da evolução. Esse valor não deve ser confundido com entrada neural ou política permitida aos indivíduos. A separação entre métrica do pesquisador e observação do agente deve permanecer testada.
7. O controle aleatório usa seeds derivadas para indivíduos e controlador; a comparação deve registrar claramente a unidade experimental e não tratar cada indivíduo de uma mesma população como seed independente.

## 6. Observabilidade e diagnóstico

Arquivo: `src/neural_link_game/lab/observability.py`.

Há consultas somente leitura para:

- membros de uma geração;
- observações sensoriais por tick;
- trajetórias;
- atividade neural e traces;
- mudanças de pesos entre pais e filhos;
- diferenças de cérebro entre indivíduos.

Isso dá base para investigar indivíduos parados, saturação de saídas, variação de sensores e mudanças de parâmetros.

Limites:

- a presença de traces não prova que o sistema interpretou corretamente a atividade;
- uma mudança de peso não prova mudança funcional útil;
- observação e saída correlacionadas com sucesso não demonstram causalidade;
- não foi identificado um relatório padrão que correlacione, no mesmo registro, intervenção específica, hipótese anterior, previsão, ação escolhida, efeito observado e revisão posterior da hipótese;
- os limites de consulta/truncamento precisam ser preservados em qualquer análise para não interpretar amostras parciais como histórico completo.

## 7. Contrato de validade experimental proposto

Para que um resultado seja reproduzível e interpretável, cada execução deve permitir reconstruir:

1. commit exato do código e versão dos schemas;
2. hash da fase, revisão, configuração e propriedades do ambiente;
3. seed raiz e derivação de todos os fluxos aleatórios;
4. parâmetros efetivos de rede, sensores, ações, seleção, mutação, vida e memória;
5. configuração de execução paralela e orçamento;
6. versão e estado inicial das memórias do experimento;
7. resultados individuais completos e motivos de encerramento;
8. métricas separadas de conclusão, exploração, sobrevivência, aprendizagem, transferência e diversidade;
9. unidade experimental usada na análise (indivíduo, população, seed, fase ou execução);
10. resultados por seed, distribuição, incerteza e critérios de exclusão;
11. intervenções e ablações, quando a pergunta for causal;
12. distinção entre informação do observador e informação efetivamente disponibilizada ao cérebro.

Uma melhoria só deve ser atribuída a um mecanismo quando o desenho experimental permite isolar esse mecanismo, com controles equivalentes e repetições adequadas.

## 8. Testes de regressão e validação experimental necessários

1. Mesmo commit, configuração, fase e seed reproduzem os mesmos resultados quando a execução é determinística.
2. Toda execução registra o SHA Git real, sem depender de versão fixa declarativa.
3. Mudança de código, schema, fase ou parâmetro altera a identidade do experimento.
4. Todas as fontes aleatórias relevantes são derivadas e registradas.
5. Execução paralela e serial têm comportamento comparável ou registram explicitamente as diferenças esperadas.
6. O relatório por seed corresponde exatamente aos registros individuais que o compõem.
7. Estatísticas agregadas incluem dispersão e incerteza, sem tratar indivíduos correlacionados como seeds independentes.
8. Comparação com baseline usa a mesma fase, limite de passos, política de vida e unidade experimental.
9. Métricas de observador (incluindo distância a B) nunca entram nas observações, memória ou decisões do agente.
10. Alterar somente o mecanismo sob investigação é a única diferença entre variantes de ablação.
11. Remover um mecanismo não remove outras capacidades ou altera silenciosamente o restante da configuração.
12. Generalização é testada em fases/mecânicas não usadas para ajustar a estratégia.
13. Mudanças de pesos são ligadas a pais, configuração, seed e resultado comportamental do descendente.
14. Métricas de descoberta, exploração e conclusão não são apresentadas como sinônimos de aprendizagem.
15. Relatórios truncados ou amostrados informam claramente total disponível e total retornado.
16. Recuperação após interrupção preserva identidade e configuração da execução original.

## 9. Conclusão

O NeuralLinkGame já possui bons instrumentos para registrar e inspecionar experimentos, e o benchmark multi-seed explicita corretamente que seus resultados são descritivos. A principal lacuna é transformar esses dados em evidência reprodutível e causal com identificação exata do código, estatística de incerteza, unidade experimental bem definida e ablações que isolem mecanismos.

A existência de métricas, traces e snapshots permite investigar comportamento. Não autoriza, por si só, concluir que houve aprendizagem, compreensão, transferência ou que uma peça arquitetural causou melhoria.

Nenhuma alteração de código de produção foi realizada. Nenhum benchmark ou teste foi executado nesta auditoria.
