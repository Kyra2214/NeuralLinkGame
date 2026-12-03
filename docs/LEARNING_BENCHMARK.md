# Benchmark de aprendizagem multi-seed

**Estado:** benchmark de referência executado duas vezes; a segunda execução corrigida terminou com sucesso em 2026-12-03 (Actions #2). Aprendizagem consistente ainda não demonstrada.  
**Código:** `src/neural_link_game/lab/evolution_benchmark.py`  
**Teste de integração:** `tests/test_evolution_benchmark.py`

## Objetivo

Avaliar a evolução no percurso de referência em execuções independentes e comparar a população neural com um controle aleatório reproduzível. O benchmark mede o que acontece; não injeta rotas, movimentos, pesos ou estratégias para forçar sucesso.

## Execução

Na raiz do repositório:

```bash
PYTHONPATH=src python -m neural_link_game.lab.evolution_benchmark \
  --seeds 11,23,37 \
  --generations 6 \
  --population-size 8 \
  --max-steps 160 \
  --output artifacts/learning-benchmark.json
```

Parâmetros:
- `--seeds`: seeds independentes e sem duplicatas.
- `--generations`: mínimo de 3 para permitir análise de tendência.
- `--population-size`: indivíduos por população.
- `--max-steps`: horizonte igual por episódio neural e aleatório.
- `--output`: caminho do relatório JSON.

## Execução pelo GitHub Actions

Também é possível executar sem terminal: abra a aba **Actions** do repositório, selecione **Benchmark de aprendizagem**, clique em **Run workflow**, ajuste os parâmetros e inicie. O workflow publica o JSON como artefato `NeuralLinkGame-learning-benchmark` por 30 dias. Ele é manual e separado do CI de regressão.

## Controle aleatório

O controle usa `RandomController`, que recebe a observação normal do episódio e produz duas ações aleatórias com seed fixa. Ele não recebe a posição do objetivo nem uma rota. Cada seed executa o mesmo número de episódios do tamanho da população, no mesmo mapa e com o mesmo limite de passos.

O controle é uma referência simples, não um modelo perfeito de ausência de inteligência. Ele não deve ser confundido com uma baseline estatística definitiva nem com um grupo neural sem seleção.

## Métricas registradas

- Por geração: score médio/máximo/mínimo, taxa de sucesso, progresso espacial médio/máximo, passos, exploração e taxa de repetição.
- Entre gerações: comparação de descendentes com seus pais e tendência descritiva das métricas.
- Diversidade genética: a avaliação do ciclo de evolução já registra diversidade por população; o relatório de aprendizagem também mantém os dados individuais e seus vínculos parentais.
- Controle aleatório: score médio, taxa de sucesso e progresso médio por seed.
- Diversidade genética média por geração, lida do histórico real do experimento e agregada no relatório.

## Interpretação e limites

- Uma execução isolada não prova aprendizagem.
- O veredito `improving` é uma tendência descritiva calculada pelo analisador existente, não uma prova causal.
- Não exigir melhora monotônica a cada geração.
- Comparar a tendência entre seeds, a população inicial e o controle aleatório.
- Progresso espacial mede a melhor aproximação ao alvo, não necessariamente uma rota válida ou conclusão.
- Este benchmark usa o percurso de referência atual. Generalização para mapas não vistos, retenção após troca de tarefa e transferência de habilidades continuam como experimentos separados.
- A implementação do benchmark e seu teste automatizado não significam que o experimento completo já foi executado ou que o cérebro já demonstrou aprendizagem.

## Critério para avançar

Antes de considerar a aprendizagem demonstrada, executar o benchmark completo com mais seeds e horizonte adequado, analisar os relatórios individuais e agregados, verificar a consistência dos resultados e investigar qualquer divergência entre score, progresso e taxa de sucesso. Se a população neural não superar o controle ou não apresentar tendência consistente, a próxima tarefa é auditar reward, seleção, mutação, herança, observação e ação, não ajustar o teste para passar.


## Correção metodológica: política de encerramento equivalente

O benchmark aplica explicitamente a mesma `IndividualLifePolicy` padrão (piso de pontuação -30 e limite de vida 1000 passos) aos episódios neurais e ao controle aleatório. O limite de passos da simulação continua sendo aplicado igualmente aos dois grupos. Isso evita comparar episódios neurais encerrados pelo piso com controles que continuam até o timeout.

A pontuação bruta ainda não deve ser comparada diretamente: a população neural recebe recompensas de descoberta coletiva, enquanto o controle aleatório não usa esse canal. Para a comparação principal, priorizar progresso espacial e taxa de sucesso, registrando essa diferença como limitação. O benchmark corrigido precisa ser executado novamente antes de qualquer conclusão científica.


## Resultado da execução de referência corrigida (2026-12-03)

Execução: [Actions #2](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47012094119), commit `13ec8d1`, 3 seeds (11, 23, 37), 6 gerações, 8 indivíduos e 160 passos por episódio. O artefato JSON foi publicado e analisado.

- Progresso espacial médio da geração inicial neural: 0,1887 (18,87%).
- Progresso espacial médio do controle aleatório: 0,0173 (1,73%).
- Taxa de conclusão do objetivo: 0% tanto na população neural quanto no controle.
- Vereditos descritivos por seed: `worsening`, `inconclusive`, `improving`.
- A média do score cai entre a primeira e a última geração nas três seeds; score e progresso espacial não caminham juntos.
- Os canais de herança de conhecimento, reutilização de ações e mensagens ficaram inativos nesta configuração (`active=false`, contadores zero). Isso é uma característica do experimento atual, não evidência isolada de defeito desses subsistemas.

O progresso médio inicial superior ao controle é apenas um sinal de aproximação espacial; não demonstra que a evolução aprendeu, pois nenhum indivíduo concluiu o objetivo e as tendências entre seeds não são consistentes. A pontuação bruta não deve ser comparada diretamente com o controle devido às recompensas de descoberta coletiva exclusivas da população neural.

## Correção evolutiva após auditoria

A auditoria de `SelectionPolicy` e `PopulationBreeder` confirmou que o padrão anterior era `elite_count=0`. Portanto, todos os indivíduos da nova geração eram recriados como descendentes mutados, sem cópia intacta do melhor genoma. O padrão foi alterado para `elite_count=1`; a cópia elitista é registrada como `elite=true`, sem mutação. O teste de regressão verifica que o genoma do filho elitista é idêntico ao do melhor progenitor.

Essa alteração protege o melhor genoma segundo o ranking atual, cujo critério primário continua sendo score. Ela não resolve o possível desalinhamento entre score de descoberta e progresso para o objetivo. A próxima execução precisa validar o efeito do elitismo e a auditoria seguinte deve avaliar o reward/fitness, sem substituir silenciosamente o critério científico por progresso espacial.
