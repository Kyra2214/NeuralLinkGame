# F1.A.4 — Elitismo alinhado ao ranking

**Estado:** concluído e integrado na `main`; regressão focada e suíte completa do commit de referência aprovadas.
**Escopo:** garantir que a cópia elitista preserve o melhor indivíduo segundo o modo de ranking ativo.

## Contrato

`PopulationEvaluator` produz o ranking da geração conforme `ranking_mode`. `SelectionOperator` seleciona sobreviventes a partir dessa lista ordenada. `PopulationBreeder` considera as elites na mesma ordem, clona seus cérebros e não aplica mutação às cópias elitistas.

No modo `ranking_mode="stable"`, portanto, a elite é determinada pela `fitness_key` reavaliável, não pelo score bruto. O score bruto continua disponível para auditoria e relatório. No modo histórico `ranking_mode="score"`, o critério existente permanece inalterado.

## Cobertura

O teste `test_stable_mode_elitism_preserves_best_reevaluable_genome_without_mutation` cria um caso em que um indivíduo tem score bruto maior por uma descoberta global, enquanto outro tem melhor ranking reavaliável. A regressão verifica que:

- o segundo indivíduo é o melhor no modo estável, apesar do score bruto menor;
- seu identificador é o progenitor da primeira cópia elitista;
- a cópia está marcada como elite e não sofre mutação;
- os parâmetros do genoma são preservados exatamente.

## Evidência de execução

Em 2026-12-05, a bateria focada foi executada na `main`:

```text
PYTHONPATH=src python -m pytest -q \
  tests/test_stable_ranking.py \
  tests/test_evaluation_ranking.py \
  tests/test_multi_generation_progression.py
13 passed
```

O teste confirma o comportamento já implementado pelo fluxo de avaliação, seleção e reprodução; F1.A.4 não exigiu mudança de lógica de produção. A bateria focada foi executada localmente. Depois, o commit `ad11534` passou no CI 47541420431, com 662 testes Python e 14 subtests aprovados; o workflow também compilou e publicou o APK debug. O CI não executa testes JUnit/Kotlin nem validação em aparelho.

## Limites

Este submódulo não altera `elite_count`, recompensas, penalidades, política de seleção ou o padrão histórico `ranking_mode="score"`. Também não executa benchmark multi-seed.
