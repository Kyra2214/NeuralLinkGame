# Auditoria independente — Módulo 10: ranking e seleção

**Status:** concluído e aguardando publicação documental  
**Repositório:** `Kyra2214/NeuralLinkGame`  
**Branch:** `audit/second-independent-2026-12-06`  
**SHA de entrada:** `86d6e490a28dc4d0e0c2021fca0a04e60323676c`  
**Escopo:** `PopulationEvaluator`, modos `score` e `stable`, chaves de fitness reavaliáveis, `SelectionPolicy`, `SelectionOperator`, integração com `EvolutionCoordinator`/breeding e ausência de distância a B no ranking.

## Conclusão executiva

**Status: parcialmente conforme.** O ranking atual tem dois modos explícitos e testados. O modo histórico `score` usa o score bruto como critério primário; `stable` é opt-in e usa conclusão, descobertas individuais, células distintas, sobrevivência, mortes, caminhos errados, passos e novidade genética. O modo estável não usa distância até B, e `individual_progress` é deliberadamente binário (`1.0` para missão concluída, `0.0` caso contrário), sem transformar aproximação em progresso.

A seleção valida população/geração, unicidade dos IDs, cobertura integral dos membros, ordenação do ranking e limites de sobreviventes/elite. A integração de gerações, elitismo e diversidade passou nos testes focalizados. Os achados históricos A24–A27 foram reexaminados e não foram duplicados: o score-first padrão é uma decisão histórica explícita; o modo stable permanece opt-in; empates completos preservam a ordem estável de entrada; e o executor A→B mantém seleção própria separada do evaluator genérico.

Foi reproduzido um achado novo:

- **A34 (baixo/médio):** `SelectionPolicy.validate()` não normaliza nem rejeita tipos não comparáveis de `survival_ratio` com erro de contrato estável; valores como string, lista ou objeto produzem `TypeError` incidental durante a comparação, enquanto outras entradas inválidas são rejeitadas com `ValueError` e mensagem própria.

Nenhum código de produção, teste oficial, regra ou configuração foi alterado.

## Estado e metodologia

Antes da análise, foram confirmados:

```text
git status --short --branch
git rev-parse HEAD
git rev-parse '@{upstream}'
git ls-remote origin refs/heads/audit/second-independent-2026-12-06
```

Os quatro valores apontaram para `86d6e490a28dc4d0e0c2021fca0a04e60323676c`, com árvore limpa. O `CHANGELOG.md` foi usado apenas para identificar o escopo histórico do Módulo 10; as conclusões abaixo foram reexecutadas sobre o checkout atual.

Bateria principal:

```text
PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -p no:cacheprovider \
  tests/test_evaluation_ranking.py \
  tests/test_stable_ranking.py \
  tests/test_generalization_evaluation.py \
  tests/test_multi_generation_progression.py \
  tests/test_coordinator_run_generations_and_failure.py
```

**Resultado: 46 passed em 0,68 s.**

Bateria de integração adicional:

```text
PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -p no:cacheprovider \
  tests/test_cooperative_population_factory_interface.py \
  tests/test_population_memory_2_plus_x.py \
  tests/test_domain_experience_scoring_movement.py \
  tests/test_stable_ranking.py
```

**Resultado: 77 passed em 0,67 s.** Os conjuntos têm sobreposição; os números não devem ser somados como testes distintos.

Também foi executada a inspeção adversarial em Python efêmero, sem arquivo no repositório, para tipos inválidos de `SelectionPolicy`, modos inválidos de ranking, população vazia, variação de recompensa global e trajetórias próximas/distantes de B.

## Implementação e caminhos reais

`PopulationEvaluator` aceita somente `ranking_mode="score"` ou `ranking_mode="stable"`. `evaluate()` rejeita população vazia e episódios ainda `running`; calcula score, conclusão, sobrevivência, mortes, caminhos errados, passos, células distintas, descobertas por identidade, novidade genética e as chaves de fitness.

No modo `score`, a chave tem a forma `(score, *tail)`, em que o score bruto precede conclusão, sobrevivência, mortes, caminhos errados, passos e novidade genética. No modo `stable`, a chave é `reevaluable_fitness_key`, que começa por conclusão e progresso binário e segue com descobertas individuais, células distintas, sobrevivência, mortes, caminhos errados, passos e novidade genética. `stable_score` registra a soma de eventos que não dependem da memória global, mas não é usado diretamente como primeiro critério do modo stable.

O ranking usa `sorted(..., reverse=True)` e não acrescenta um desempate por `member_id`. Assim, chaves completamente iguais preservam a ordem de entrada pelo comportamento estável do sort do Python. Isso é a continuação do comportamento já registrado como A25, não um achado novo deste módulo.

`SelectionOperator.select()` exige episódios encerrados, compatibilidade de `population_id` e geração, política válida, ranking contendo cada membro exatamente uma vez e ranking não crescente por `fitness_key`. A quantidade mantida é `max(minimum_survivors, ceil(population.size * survival_ratio))`, limitada ao tamanho da população. A lista de sobreviventes segue a ordem do ranking; os eliminados seguem a ordem original da população.

`EvolutionCoordinator.run_generation()` aplica recompensas pendentes antes da avaliação genérica, depois avalia, observa estagnação, seleciona, cria relatório e reproduz. A população registra `ranking_mode` em `evolution_settings` e o caminho de restauração reconstrói o evaluator a partir dessa configuração. O executor A→B não usa esse evaluator: a seleção própria do Alfa foi auditada e publicada no Módulo 9/A26.

## Testes e sondas independentes

### Modo score e modo stable

Os testes confirmaram que score maior vence mesmo quando outro indivíduo tem conclusão, sobrevivência e trajetória melhores no modo padrão. Quando os scores empatam, conclusão e sobrevivência desempatam. O modo stable escolhe o explorador com mais células distintas mesmo quando outro indivíduo tem score bruto maior devido a descoberta global.

A sonda com o mesmo genoma, fase, seed, trajetória e sinais locais, mas com eventos globais diferentes (`discovery.new` versus `exploration.pressure`), produziu a mesma chave stable, apesar de scores brutos distintos. Isso confirma a intenção de remover da chave reavaliável os efeitos que dependem do estado global entre gerações.

### Distância e posição de B

A sonda comparou trajetórias incompletas posicionadas perto e longe de B. `individual_progress` retornou `0.0` nos dois casos. A função elimina explicitamente `phase` e `trajectory` e usa somente `completed`; não há distância, coordenada ou aproximação na chave stable.

A posição de B continua podendo aparecer em diagnósticos ou relatórios de outros caminhos, mas não foi encontrada como componente da avaliação/ranking deste módulo. Isso não comprova aprendizagem, qualidade de trajetória nem conclusão da missão; comprova apenas que proximidade não é usada como fitness neste contrato.

### Seleção, elitismo e integração

Os testes de progressão multi-geração, população cooperativa e coordinator confirmaram seleção de sobreviventes, elitismo intacto, reprodução por pais ranqueados, preservação de interface cooperativa, avanço de geração, sementes incrementais, parada opcional por estagnação e registro de falhas no diário quando a geração não termina.

Também foram exercitados os invariantes de avaliação pertencente à mesma população/geração, ranking completo e sem IDs duplicados, rejeição de episódios em execução e limites de `survival_ratio`, `minimum_survivors` e `elite_count` para os tipos cobertos pelos testes.

### A34 — validação incidental de tipo em `survival_ratio`

**Classificação:** baixo/médio — validação de contrato de configuração.  
**Status:** reproduzido em sonda independente no caminho `SelectionOperator.select()`.

A implementação contém a verificação:

```python
if isinstance(self.survival_ratio, bool) or not 0 < self.survival_ratio <= 1:
    raise ValueError(...)
```

Para `float('nan')` e `float('inf')`, a condição termina em `ValueError` como esperado. Para booleanos, floats fora do intervalo, `minimum_survivors` não inteiro e `elite_count` inválido, também há rejeições explícitas com `ValueError`. Porém, para `survival_ratio="x"`, `[]` ou um objeto arbitrário, a comparação `0 < value` levanta `TypeError`:

```text
'x' TypeError '<' not supported between instances of 'int' and 'str'
[] TypeError '<' not supported between instances of 'int' and 'list'
<object ...> TypeError '<' not supported between instances of 'int' and 'object'
```

A mesma diferença aparece quando a política chega ao caminho real `SelectionOperator.select()`. O impacto é uma fronteira de contrato inconsistente: um valor de configuração malformado pode propagar um erro incidental de implementação em vez da rejeição declarada e uniforme da política. Isso é relevante para metadados/configuração externos ou checkpoints que reconstruam `SelectionPolicy`, mas não demonstra corrupção, seleção incorreta ou aceitação silenciosa do valor.

A sonda não encontrou aceitação de `NaN`, infinito, booleanos ou floats inválidos; o achado fica delimitado aos tipos não comparáveis de `survival_ratio`. Nenhuma correção foi aplicada.

## Reavaliação histórica

- **A24/SCO-03:** reproduzido que `PopulationEvaluator()` usa `ranking_mode="score"` por padrão e que `stable` é opt-in. Isso permanece risco/decisão de política documentada, não novo defeito de execução.
- **A25:** a ordenação com chaves completamente iguais depende da ordem de entrada; comportamento confirmado pelo contrato de sort estável, sem nova evidência que altere a classificação.
- **A26:** a seleção própria score-first do executor A→B não passa por `PopulationEvaluator`/`SelectionOperator`; pertence ao módulo anterior e foi apenas separado do caminho genérico neste módulo.
- **A27:** a recompensa tardia no coordinator genérico ocorre antes de `evaluate()`/`select()`, enquanto no A→B ocorre depois da escolha daquela rodada. Reconfirmado historicamente, sem novo identificador.
- **A14–A17:** não foram repetidos; o módulo atual apenas verificou que a distância a B não entra na chave stable e que eventos globais podem ser excluídos dessa chave por desenho.
- **A28–A34 anteriores:** A28–A32 não foram reexecutados. A34 é um achado novo, restrito à validação de tipo da política de seleção.

## Limitações

1. As baterias foram focalizadas e têm sobreposição; não representam a suíte completa.
2. A sonda de invariância usou populações sintéticas e eventos controlados, não uma campanha evolutiva estatística longa.
3. Não foi executado benchmark de aprendizagem, comparação multi-seed de desempenho ou prova causal de que o modo stable melhora exploração ou missão.
4. Não foram auditados novamente o executor A→B completo, persistência/checkpoints ou CLIs dos módulos posteriores.
5. A34 demonstra inconsistência de erro para tipos não comparáveis; não demonstra que a CLI atual aceite tais tipos, que um checkpoint real contenha o valor ou que a seleção continue com dados inválidos.
6. Nenhum código foi corrigido durante a auditoria.

## Conclusão objetiva

O ranking e a seleção atuais têm contratos explícitos e funcionais nos cenários cobertos. O modo stable elimina dependência de recompensas globais e não usa distância até B; o modo score preserva o comportamento histórico documentado. Seleção, elitismo, geração e validações principais passaram os testes focados.

O Módulo 10 permanece parcialmente conforme por **A34**, a rejeição não uniforme de tipos não comparáveis em `survival_ratio`, que produz `TypeError` incidental em vez de `ValueError` contratual. Nenhuma correção foi aplicada.

**Módulo 10 concluído documentalmente. O Módulo 11 permanece pendente e não foi iniciado.**
