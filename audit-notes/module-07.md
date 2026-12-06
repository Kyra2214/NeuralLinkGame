# Auditoria independente — Módulo 7
## Evolução, reprodução e herança

**Data:** 2026-12-06  
**Repositório:** `Kyra2214/NeuralLinkGame`  
**Branch de auditoria:** `audit/second-independent-2026-12-06`  
**SHA de entrada verificado:** `3942437da6ac255a1c5aa6e03fec34cb0b47c113`  
**Status:** concluído e publicado documentalmente  
**Conclusão:** parcialmente conforme; a integração técnica da reprodução, mutação, genealogia e expansão de cérebros foi exercitada, mas foram reproduzidas falhas de validação de contrato e integridade na desserialização.

## 1. Escopo

Foram auditados exclusivamente os caminhos do Módulo 7: criação de população, seleção de progenitores, elitismo, reprodução, mutação paramétrica, mutação topológica, identidade de membros e cérebros, gerações, genealogia, clonagem, serialização e expansão compatível de cérebros herdados. Não foram auditados nem concluídos os Módulos 8–13.

A auditoria não alterou código de produção, testes oficiais, regras ou configurações. As sondas foram temporárias e permaneceram fora do repositório.

## 2. Arquivos e funções examinados

- `src/neural_link_game/evolution/population.py`: população, membros, gerações, IDs e criação inicial.
- `src/neural_link_game/evolution/breeding.py`: seleção de progenitores, elite, clonagem, mutações e eventos `born`.
- `src/neural_link_game/evolution/coordinator.py`: ciclo de gerações, avaliação, reprodução, genealogia e conexão dos cérebros.
- `src/neural_link_game/evolution/mutation.py`: configuração e mutação paramétrica determinística.
- `src/neural_link_game/evolution/topology.py`: adição/remoção de neurônios, conexões e preservação de caminhos alcançáveis.
- `src/neural_link_game/evolution/genealogy.py`: nós, ancestrais, validação e `from_dict()`.
- `src/neural_link_game/evolution/brain_upgrade.py`: expansão de entradas e saídas herdadas.
- `src/neural_link_game/domain/brain.py`: clonagem, mutação, serialização e validação da rede neural.

## 3. Comandos e evidências executadas

A bateria focalizada, executada sem modificar a árvore, foi:

```text
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m pytest -q -p no:cacheprovider \
  tests/test_multi_generation_progression.py \
  tests/test_coordinator_run_generations_and_failure.py \
  tests/test_evolvable_topology.py \
  tests/test_topology_mutation_edges.py \
  tests/test_heterogeneous_topologies.py \
  tests/test_evaluation_ranking.py \
  tests/test_stable_ranking.py \
  tests/test_population_memory_2_plus_x.py \
  tests/test_population_memory_orphans_and_merge.py \
  tests/test_example_run_a_to_b_make_life.py
```

Resultado: **146 passed em 3,04 s**.

Também foram executados testes adicionais estritamente relacionados a genealogia, mutação, população e interfaces de criação:

```text
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m pytest -q -p no:cacheprovider \
  tests/test_persistence_evolution_gaps.py -k 'ancestor or genealogy or brain_mutation or population_dead' \
  tests/test_chat_decision_compat.py \
  tests/test_cooperative_population_factory_interface.py
```

Resultado: **4 passed, 44 deselected em 0,54 s**. Os testes não selecionados da primeira lista não foram usados como evidência do Módulo 7.

A sonda independente `/tmp/module7_probes.py` foi executada e sua saída foi preservada em `/tmp/module7-probes.txt`. Ela confirmou: clone isolado; mutação paramétrica determinística por seed; progenitor inalterado; probabilidade zero sem alteração; expansão que preserva saídas antigas com pesos novos zero; mutação topológica determinística; namespaces distintos para IDs longos, limitados a 40 caracteres; cadeia genealógica transitiva válida.

## 4. Reprodução e herança: resultados aprovados

- A reprodução seleciona progenitores e cria clones, sem compartilhar o objeto neural mutável do progenitor.
- O padrão examinado preserva elite (`elite_count=1`), e o fluxo multi-geração cria descendentes conectados a novos runners.
- `parent_ids`, `generation` e eventos `born` foram observados no caminho real de reprodução.
- A mutação paramétrica é determinística quando recebe seed e não modifica o progenitor.
- Configuração com probabilidade de mutação zero deixou o genoma inalterado.
- A mutação topológica foi exercitada em cenários determinísticos, incluindo operações de adicionar/remover/podar/regenerar, mantendo caminhos alcançáveis para as saídas nos casos cobertos.
- Topologias heterogêneas e distância genética passaram nos testes focalizados.
- A expansão de entradas/saídas preservou as saídas antigas quando as novas entradas tinham pesos zero; o caminho antigo não recebeu rota obrigatória para um objetivo.
- A genealogia válida conservou a cadeia transitiva de ancestrais.
- IDs longos produziram namespaces distintos e respeitaram o limite observado de 40 caracteres.

Esses resultados comprovam integração técnica e determinismo em casos cobertos. Não comprovam que a herança melhora score, trajetória, exploração ou conclusão da missão; não foi realizado experimento quantitativo de aprendizagem.

## 5. Reavaliação de achados históricos relacionados

- O antigo risco de descendentes imóveis não foi reproduzido na regressão multi-geração focalizada: gerações 0→3, descendentes, movimento e elitismo passaram.
- O padrão anterior sem elitismo não foi observado no caminho auditado; o padrão atual examinado preserva uma elite.
- O risco histórico de clone/mutação alterar o progenitor não foi reproduzido; a sonda verificou isolamento e progenitor intacto.
- O risco histórico de topologia perder conectividade não foi reproduzido nos testes de borda executados.
- A documentação histórica continua correta ao não tratar a integração de herança como prova de aprendizagem útil ou influência comportamental causal.
- Não foram reexecutados Módulos 4–6 nem resultados de persistência/checkpoint do Módulo 8 foram usados como conclusão deste módulo.

Classificação geral da reavaliação: **não reproduzidos nos cenários cobertos**, sem declaração de correção universal ou de cobertura total.

## 6. Achados novos

### A28 — Expansão aceita dimensão inválida ou devolve erro de tipo incidental

**Classificação:** baixo/médio — validação de contrato da API.  
**Status:** reproduzido.

`expand_brain(..., target_output_size=0)` não rejeita a dimensão inválida: o valor zero é tratado silenciosamente como ausente, o tamanho de saída anterior é mantido e a função retorna uma rede com `output_size=2` no caso sondado. `target_input_size=3.5` não gera um erro de validação explícito; termina em `TypeError` incidental (`can't multiply sequence by non-int of type 'float'`).

A dimensão negativa foi rejeitada no caminho sondado. Portanto, o achado é delimitado a valores falsy inválidos e tipos não inteiros; não demonstra que toda dimensão inválida seja aceita.

**Impacto:** consumidores podem acreditar que solicitaram uma arquitetura diferente quando a solicitação foi ignorada, ou receber uma exceção de implementação em vez de um erro de contrato estável. Não foi observada corrupção do cérebro válido nem efeito em score.

### A29 — Desserialização de genealogia aceita identidades e relações duplicadas, além de geração negativa

**Classificação:** baixo/médio — integridade de dados persistidos, potencialmente médio se a genealogia vier de fonte não confiável.  
**Status:** reproduzido.

`GenealogyGraph.from_dict()` aceitou independentemente:

- nó com `generation=-1`;
- dois nós distintos com o mesmo `brain_id`;
- o mesmo progenitor repetido em `parent_ids` do descendente.

A mesma API rejeitou os casos adversariais em que o progenitor não existe e em que o progenitor está na mesma geração do descendente. Assim, há validação parcial de ordem/existência, mas não de todos os invariantes de identidade e cardinalidade.

**Impacto:** dados persistidos malformados podem representar uma genealogia ambígua, dificultar consultas de ancestralidade ou produzir identidade neural não única. Não foi demonstrado que o fluxo normal de reprodução gere esses documentos inválidos; o achado é da fronteira de desserialização.

## 7. Limitações

A bateria foi focalizada e não equivale à suíte completa. Não foram executados experimentos longos com muitas gerações, comparação estatística entre herança e população sem herança, campanha real no Android, benchmark de aprendizagem, teste de crash, checkpoint/recovery ou Módulo 8. Não foi medida causalidade entre genoma herdado e melhora comportamental.

A sonda verificou casos representativos de mutação topológica, mas não exaure todas as combinações de topologia, seeds, tamanhos e falhas de persistência. A classificação de A28 e A29 é de risco de contrato/integridade, não de exploração de segurança.

## 8. Conclusão objetiva

O Módulo 7 está **parcialmente conforme**. Reprodução, clonagem, mutação paramétrica/topológica, conexão dos descendentes, elitismo, expansão compatível e genealogia válida funcionaram nos caminhos e testes focalizados. Porém, A28 e A29 foram reproduzidos em fronteiras adversariais: a expansão não valida completamente dimensões/tipos e a desserialização genealógica aceita invariantes inválidos. Nenhuma correção foi aplicada nesta auditoria.

O módulo foi documentado e publicado. A auditoria deve parar aqui; o Módulo 8 permanece pendente e não deve ser iniciado nesta sessão.
