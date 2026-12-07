# Auditoria da Fase 13: população

**Data:** 2026-12-06  
**Branch:** `audit/phase-13-population-validation-2026-12-06`  
**Base:** branch da Fase 12, commit `474a954206a553064a0870dc51e02d526b0b68f5`

## Escopo auditado

Foram inspecionados `evolution/population.py`, `engine/population_runner.py`, fábricas, reprodução/integração de gerações, execução lockstep e cooperativa, isolamento de cérebros e memórias, checkpoints, recuperação e limites de execução.

## Evidência executada

Os seguintes comandos foram executados localmente com `PYTHONPATH=src python3 -m pytest -q`:

- Fábrica, runner, cooperação, população, memória populacional e progressão: **109 passed** em 3,84 s.
- Checkpoints, recuperação, coordenação, execução ao vivo e orçamento: **58 passed, 4 subtests passed** em 3,90 s.
- Isolamento de memórias, cooperação, papéis e topologias heterogêneas: **70 passed** em 0,80 s.
- Avaliação/seleção estável, progressão multi-geração e criação de vidas sem B: **48 passed** em 1,81 s.

Total desta fase: **285 testes aprovados e 4 subtests aprovados**, em execução local. O teste repetido em mais de um comando foi contado apenas uma vez neste total lógico quando aplicável; os resultados brutos acima preservam cada comando executado. Esses números não são resultados de CI.

## Constatações

- **Implementado e testado:** população com tamanho configurável, IDs de membros e cérebros distintos, seeds determinísticas, geração, parentesco e validação de dimensões/interfaces.
- **Implementado e testado:** cada membro possui episódio, mundo, cérebro, histórico e estado de encerramento próprios; duplicidade de IDs é rejeitada.
- **Implementado e testado:** `PopulationRunner` avança somente membros ativos, mantém ordem estável no caminho serial, oferece lote opcional e executa a fase de captura/publicação antes do passo no caminho cooperativo.
- **Implementado e testado:** reprodução e progressão entre gerações nos cenários cobertos, preservação de interfaces e herança das referências de memória.
- **Implementado e testado:** checkpoints, retomada, configuração de execução, limites de passos/tempo/memória e falhas de recuperação nos caminhos exercitados.
- **Validado parcialmente:** threads opcionais e lockstep possuem contratos e testes, mas não há benchmark comparável de desempenho ou vantagem de paralelismo.
- **Validado parcialmente:** a proteção do executor padrão contra pistas de B foi exercitada; a limitação de configuração arbitrária de `GoalVectorSensor` permanece registrada na auditoria da Fase 11.

## Separação entre funcionamento e aprendizagem

A população funciona, reproduz e atravessa gerações nos cenários testados. Isso não prova que a população aprendeu, que melhorou globalmente, que reteve conhecimento útil ou que transferiu competência para mapas inéditos. Não foi executado nesta fase um protocolo controlado multi-seed com grupo de controle, horizonte suficiente, métricas previamente definidas e análise de retenção/transferência.

A seleção estável não usa distância até B nos testes correspondentes; ainda assim, resultados de seleção e progressão não devem ser tratados como evidência de aprendizagem sem experimento controlado.

## Pendências

- Android, JUnit/Kotlin, instalação e aparelho físico não foram validados.
- Não foi medido throughput, uso de memória ou ganho de execução paralela em dispositivo.
- Não foi comprovada melhoria sustentada entre gerações, aprendizagem coletiva, retenção ou transferência.
- A visualização simultânea da população continua fora desta fase, conforme a documentação histórica da Fase 24.

## Conclusão da fase

A Fase 13 está **validada tecnicamente nos caminhos Python exercitados**, com limitações de benchmark e de evidência comportamental. A população, a reprodução e a retomada funcionam nos cenários cobertos; não há base para declarar aprendizagem ou melhoria global. Não houve alteração de código de produção ou testes, nem CI ou merge.
