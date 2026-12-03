# Auditoria: regressão de preservação genética e benchmark de aprendizagem

**Data:** 2026-12-03  
**Branch:** `main`  
**Benchmark analisado:** [Actions #2](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47012094119)  
**Commit de entrada do benchmark:** `13ec8d1ef93b6a65fbbe04b51d28ed7ffbed75b7`

## Escopo

Analisar o artefato JSON da segunda execução corrigida do benchmark multi-seed, rastrear a reprodução de indivíduos e identificar por que descendentes podem perder comportamentos úteis. A auditoria não altera o objetivo do motor nem injeta trajetórias ou ações.

## Evidências do experimento

Configuração: seeds 11, 23 e 37; seis gerações; oito indivíduos por população; 160 passos por episódio.

- Progresso espacial médio da geração inicial neural: 0,1886629 (18,87%).
- Progresso espacial médio do controle aleatório: 0,0172561 (1,73%).
- Taxa de sucesso/conclusão: 0% na população neural e 0% no controle.
- Vereditos descritivos: seed 11 `worsening`; seed 23 `inconclusive`; seed 37 `improving`.
- Score médio entre geração 0 e 5: seed 11, 57,5 → 8,0; seed 23, 13,0 → -34,5; seed 37, -2,25 → -34,0.
- Média de score diminui entre o início e o fim nas três seeds; progresso médio não melhora de forma consistente.
- Os campos `inherited_cells`, `actions_reused`, `chat_cells` e `messages_received` permanecem zerados nesta configuração. `knowledge_channels.active=false`.

O progresso inicial neural supera o controle aleatório neste mapa, mas isso só mede aproximação espacial máxima. Nenhum indivíduo conclui o objetivo e as tendências entre seeds são mistas. Portanto, não há evidência suficiente para declarar aprendizagem.

## Causa estrutural confirmada

A leitura de `SelectionPolicy`, `PopulationBreeder` e `PopulationEvaluator` identificou:

1. `SelectionPolicy.elite_count` tinha padrão zero.
2. `PopulationBreeder.breed` só copia o genoma intacto quando o índice do filho está dentro de `elite_count`.
3. Com o padrão anterior, todos os indivíduos da geração seguinte eram produzidos por mutação. Não havia cópia genética intacta do melhor indivíduo.
4. A seleção e o elitismo usam o ranking atual, cujo primeiro critério é score acumulado. Progresso espacial e conclusão não são o critério primário de ranking.

Isso explica por que uma mutação pode substituir todo o conjunto de genomas por variantes, mas não prova que a ausência de elitismo seja a única causa da regressão observada.

## Alteração aplicada

- Padrão de `SelectionPolicy.elite_count` alterado de 0 para 1.
- O melhor genoma rankeado é copiado sem mutação para a primeira posição da população seguinte.
- A linhagem continua registrada em `parent_ids` e no evento `born`, com `elite=true` e `mutated_parameters=0`.
- A política continua configurável, permitindo experimentos controlados com elitismo desativado ou com mais elites.
- Teste novo em `tests/test_multi_generation_progression.py` executa uma geração e exige que o filho elitista tenha os parâmetros exatamente iguais aos do melhor progenitor.

## Limitações que permanecem

- Elitismo preserva o genoma melhor rankeado por score, não necessariamente o melhor em progresso espacial ou conclusão do objetivo.
- O score da população neural inclui recompensas de descoberta coletiva que o controle aleatório não recebe. Não comparar score bruto entre os grupos como se a recompensa fosse idêntica.
- A configuração do benchmark não ativa os canais de memória coletiva/reutilização/comunicação; os zeros não significam, isoladamente, falha desses módulos.
- Uma cópia genética não garante desempenho idêntico se ambiente, seed, memória coletiva ou estado episódico mudarem.
- O benchmark usa um único mapa de referência; generalização, retenção e transferência ainda não foram demonstradas.

## Próximas validações

1. Aguardar CI da alteração de elitismo e do teste de regressão.
2. Executar novamente o benchmark com as mesmas seeds e parâmetros para isolar o efeito da mudança.
3. Comparar genoma elite preservado, score, progresso espacial, conclusão e diversidade por seed.
4. Auditar o alinhamento entre reward/score e o objetivo explícito, sem introduzir a métrica de progresso como critério de seleção sem experimento separado.
5. Só depois avançar para generalização em mapas não vistos e retenção após troca de tarefa.

## Veredito

**Causa estrutural identificada e correção preventiva aplicada; eficácia ainda não comprovada.** A próxima execução deve mostrar se a preservação de um genoma reduz a regressão. Aprendizagem consistente continua não demonstrada.
