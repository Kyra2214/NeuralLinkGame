# Auditoria independente — Módulo 11: validação de `max-steps` nos CLIs

**Status:** conforme nos cenários auditados, sem achado novo
**Repositório:** `Kyra2214/NeuralLinkGame`
**Branch:** `audit/second-independent-2026-12-06`
**SHA de entrada:** `16b1ab86562843e34341710d251e7eb370a4c07b`
**Escopo:** `src/neural_link_game/examples/run_reference.py` e `src/neural_link_game/examples/run_single_goal.py`, especificamente o argumento `--max-steps`, sua validação no `argparse`, códigos de saída, stderr, ausência de traceback e criação de artefatos.

## Conclusão executiva

Os dois entry points usam o mesmo contrato efetivo: `--max-steps` é convertido por `_positive_max_steps`, deve ser um inteiro estritamente positivo e é rejeitado pelo próprio `argparse` quando inválido. A rejeição resulta em `SystemExit(2)`, mensagem amigável em stderr, nenhum stdout, sem traceback e sem criação de arquivo ou diretório de saída.

Não foi reproduzido defeito no estado atual. O histórico mostra que a mudança foi introduzida especificamente pelo commit `a0e788f` (`fix(cli): reject non-positive max steps`), substituindo `type=int` pela validação dedicada e atualizando as regressões dos dois CLIs.

Nenhum código de produção, teste oficial, regra ou configuração foi alterado durante esta auditoria.

## Estado e método

A entrada foi confirmada com:

```text
git status --short --branch
git rev-parse HEAD
git rev-parse '@{upstream}'
git ls-remote origin refs/heads/audit/second-independent-2026-12-06
```

Os quatro valores apontavam para `16b1ab86562843e34341710d251e7eb370a4c07b`, com árvore limpa.

Foram inspecionados os caminhos reais de `main()` e os testes dos dois módulos. O `CHANGELOG.md` foi usado para localizar o escopo histórico, mas as conclusões foram baseadas no código atual, nos testes reexecutados e em sondas independentes.

## Bateria executada

```text
PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -p no:cacheprovider \
  tests/test_example_run_reference_main.py \
  tests/test_example_run_single_goal_main.py \
  tests/test_cli_expected_errors.py
```

**Resultado: 89 passed em 13,03 s.**

Também foi executado:

```text
PYTHONDONTWRITEBYTECODE=1 python3 -m compileall -q \
  src/neural_link_game/examples/run_reference.py \
  src/neural_link_game/examples/run_single_goal.py
```

**Resultado:** compilação aprovada.

## Caminhos reais e contrato

Ambos os módulos definem `_positive_max_steps(value: str) -> int`. A função tenta `int(value)`, transforma `ValueError` em `argparse.ArgumentTypeError` com a mensagem `--max-steps deve ser um inteiro positivo.` e rejeita valores menores que 1 com a mesma mensagem. O argumento é registrado no parser com `type=_positive_max_steps` e default `10_000`.

Como a conversão acontece durante o parsing, a falha ocorre antes da criação da fase, da configuração de simulação, da execução do episódio e, no caso de `run_single_goal`, antes da criação do arquivo padrão ou do arquivo especificado por `--output`.

Os valores válidos chegam a `SimulationConfig.max_steps_per_episode`; a validação downstream também exige inteiro positivo. A CLI, portanto, impede que entradas textuais inválidas alcancem a configuração ou o executor.

## Sondas independentes

Foi usado um script efêmero em subprocessos, sem arquivo no repositório. Para cada CLI foram testados seis valores inválidos: `0`, `-1`, `1.5`, `abc`, `nan` e string vazia. Cada caso exigiu simultaneamente:

- código de saída 2;
- stdout vazio;
- mensagem contendo `--max-steps deve ser um inteiro positivo.` em stderr;
- ausência de `Traceback`;
- ausência do arquivo de saída e de seu diretório pai.

Resultado:

```text
reference: invalid=6 clean, valid=3 accepted
single_goal: invalid=6 clean, valid=3 accepted
```

Como controle positivo, `1`, `+1` e ` 1 ` foram aceitos nos dois CLIs e produziram o arquivo solicitado. Isso confirma que a validação não bloqueia inteiros positivos representados de forma usual pelo parser.

Também foram exercitados os caminhos de sucesso existentes: limite efetivo de passos, relatório, metadados, reprodutibilidade, saída padrão e execução como módulo, dentro dos 89 testes aprovados.

## Reavaliação histórica

O commit `a0e788f2c62f3e6c4a5207dbe1ba55c19525a5e8` altera exatamente os dois entry points e suas regressões. Antes dele, `type=int` permitia que `0` alcançasse `SimulationConfig` e produzia `ValueError` no caminho de execução. Depois dele, o parser rejeita entradas não inteiras ou não positivas com código 2 e mensagem clara.

O changelog registra o mesmo contrato e a atualização das regressões. A reexecução atual confirma a correção nos caminhos unitários e em subprocessos reais. Não foi criado novo identificador de achado; o comportamento anterior é histórico e já está corrigido no checkout auditado.

## Limitações

1. A bateria focalizada não substitui a suíte completa do projeto.
2. As sondas cobriram valores textuais representativos e subprocessos reais, mas não todas as combinações de opções dos CLIs.
3. A auditoria confirma validação de entrada, saída e artefatos; não constitui prova de aprendizagem, qualidade da trajetória ou conclusão da missão.
4. Não foram alterados nem revalidados módulos fora do escopo de `run_reference` e `run_single_goal`.

## Conclusão objetiva

O Módulo 11 está **conforme nos cenários auditados**. `run_reference` e `run_single_goal` rejeitam `--max-steps` não inteiro ou menor que 1 no próprio `argparse`, com código 2, stderr claro, sem traceback e sem artefatos. Entradas positivas são aceitas e encaminhadas ao limite do episódio. Nenhum achado novo foi registrado e nenhuma correção foi aplicada durante esta auditoria.

**Módulo 11 concluído documentalmente. Nenhum módulo posterior foi iniciado.**
