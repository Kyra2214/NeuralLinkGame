# Desempenho e perfil de sensores

## Objetivo

Melhorar o custo por passo de simulação sem alterar a semântica da simulação. Otimizações não podem reduzir silenciosamente quantidade de raios, alcance, campo de visão, precisão geométrica, frequência de observação ou determinismo.

## Protocolo de benchmark no Termux

Após sincronizar a branch principal, executar os comandos da seção de validação abaixo. Os JSONs são artefatos locais de comparação e podem ser anexados ao relatório de teste.

## Critérios de aceitação

- Suíte completa sem regressões.
- Testes de sensores cobrindo círculos, zonas, retângulos, rotação/escala, origem dentro do colisor, empate e ausência de colisão.
- Saídas de leitura e rastreamento preservadas para cenários determinísticos equivalentes.
- Ganho medido em mais de uma fase, sem reduzir precisão ou carga de trabalho.
- Relatório registra ambiente, comandos, resultados e commit testado.

## Validação de referência

```bash
export PYTHONPATH=src
python -m pytest -q
python -m neural_link_game.lab.episode_benchmarks --phase simple --individuals 20 --steps 300 --output ~/bench_simple.json
python -m neural_link_game.lab.episode_benchmarks --phase alternative --individuals 20 --steps 300 --output ~/bench_alternative.json
python -m neural_link_game.lab.episode_benchmarks --phase exploration --individuals 20 --steps 300 --output ~/bench_exploration.json
python -m neural_link_game.lab.episode_benchmarks --phase compound --individuals 20 --steps 300 --output ~/bench_compound.json
```


## Prioridade atual

Após a repetição do benchmark `alternative` (1,403 ms/passo, mediana de três rodadas), a regressão medida anteriormente não foi reproduzida. A segunda otimização do RaySensor permanece mantida. **Novas micro-otimizações do RaySensor ficam pausadas temporariamente**: o desempenho atual é suficiente para avançar na arquitetura e não há gargalo comprovado que justifique sacrificar tempo de desenvolvimento funcional.

A prioridade passa a ser aumentar a quantidade de experiência executada por segundo de tempo real:

- controle explícito da velocidade de execução por quantidade de ticks lógicos;
- passo temporal fixo preservado, sem aumentar o delta para "acelerar";
- renderização desacoplada da frequência de simulação;
- execução headless sem inicializar UI ou recursos gráficos;
- medição de throughput, população simultânea, memória e impacto da renderização.

O relógio fixo, o runner, o headless e a separação de pacotes já aparecem na implementação/documentação; não serão considerados concluídos apenas por existirem. O próximo trabalho é auditar sua integração e validar os contratos. Otimizações de sensores, física ou rede serão retomadas quando benchmarks de carga completa apontarem um limite concreto. Decisão detalhada: [ADR-013](decisions/ADR-013-simulation-speed-and-headless-execution.md).

## Armazenamento (SQLite) por rodada

A memória coletiva mantém uma conexão persistente por arquivo, usa `synchronous=NORMAL` e agrupa as gravações de cada rodada numa transação (`WorldKnowledgeMemory.round()`). Contadores: `WorldKnowledgeMemory.stats()` e o campo `storage` do quadro ao vivo. Medição no aparelho, com carga sintética declarada:

```bash
export PYTHONPATH=src
python -m neural_link_game.lab.storage_benchmark --individuals 20 --rounds 300 --repeat 3 --directory <pasta do app> --output ~/bench_storage.json
```

Ressalva: com `synchronous=NORMAL` em WAL, um desligamento abrupto do aparelho pode perder as últimas transações confirmadas, sem corromper o banco.
