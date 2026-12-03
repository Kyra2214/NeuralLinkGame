# Auditoria de regressão multi-geração

**Data:** 2026-12-03  
**Branch:** `main`  
**Escopo:** execução real do ciclo evolutivo entre gerações 0, 1 e 2.

## Estado de base

- CI #267 aprovou a suíte Python e compilou/publicou o APK debug.
- A correção Android desse CI removeu os ABI splits redundantes, preservando `ndk.abiFilters` exigido pelo Chaquopy.
- A aprovação do CI confirma compilação e testes existentes, mas não prova por si só que descendentes executem corretamente em ciclos sucessivos.

## Regressão adicionada

Arquivo: `tests/test_multi_generation_progression.py`

O teste usa o mapa de referência A→B, uma população pequena e política de vida curta para executar o ciclo completo:

1. Executa a geração 0 pelo `EvolutionCoordinator.run_generation`.
2. Confirma que a população descendente é geração 1, preserva o tamanho e registra ascendência.
3. Executa a geração 1 pelo mesmo caminho de produção.
4. Confirma que os indivíduos da geração 1 avançaram até o limite de vida configurado, que o lote terminou e que a população seguinte é geração 2.

O teste não injeta ações de movimento, não força direção e não prescreve estratégia aos cérebros. Ele verifica que o ciclo de execução, encerramento, avaliação, reprodução e nova execução continua funcional após a geração inicial.

## Resultado

- Commit do teste: `5a49bba8998eeb12e7b0cf06d2ca954e93678068`.
- **CI #268 aprovado:** 491 testes passaram, 2 foram ignorados, 1 aviso e 9 subtestes passaram; Gradle compilou o APK debug e o artefato foi publicado. [Execução #268](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47004877833).
- O teste foi fortalecido no commit `96d42ab5a95536f87e32a1ad62fe74063531a574`: além dos ticks, exige saída neural não nula e deslocamento físico não nulo em cada descendente da amostra determinística da geração 1. **CI #269 aprovado:** 491 testes passaram, 2 foram ignorados, 1 aviso e 9 subtestes passaram; APK debug compilado e publicado. [Execução #269](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47005123583).
- A terceira rodada ampliou a cobertura para executar também a geração 2 e exigir ação neural/deslocamento em todos os seus indivíduos, produzindo a geração 3. Commit `3433888aa971676ec4ae04b4bfe79d21a340edce`. **CI #270 aprovado:** 491 testes passaram, 2 foram ignorados, 1 aviso e 9 subtestes passaram; APK debug compilado e artefato publicado. [Execução #270](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47005266940).

## Limites desta auditoria

Este teste de integração verifica avanço do ciclo de vida e execução por ticks nas gerações descendentes. Não demonstra que a rede neural aprendeu a alcançar o objetivo A→B, que a pontuação melhorou, nem que a inteligência generaliza para jogos externos. Essas são métricas e experiências separadas.

Teste físico Android, observação visual prolongada e benchmark em aparelho continuam pendentes. Nenhuma release foi preparada ou publicada.
