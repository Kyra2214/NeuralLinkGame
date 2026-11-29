# ADR-012: Android como alvo, núcleo Python e interface Kotlin

**Status:** aceita em 2026-11-28 (direção; validação técnica pendente)

## Contexto
A rede neural e o laboratório devem funcionar no Android. O núcleo (domínio, motor, evolução, memória, persistência) é Python de biblioteca padrão e já está separado por interfaces (`WorldPort`, `BrainPort`, `Sensor`). A interface atual usa Tkinter, indisponível no Android. O GIL limita o paralelismo de populações em Python no celular.

## Decisão
1. Manter o núcleo em Python e executá-lo no Android (Chaquopy a avaliar, incluindo licença atual).
2. Construir a interface móvel em Kotlin/Jetpack Compose, falando com o núcleo por uma fachada de serviço estável com dados serializáveis.
3. Medir em dispositivos reais antes de portar qualquer trecho. Só os hotspots comprovados (propagação da MLP, raios, broad phase) serão reimplementados em Kotlin, de forma autoral, com paridade numérica contra a implementação Python de referência.
4. Tkinter permanece como interface de desktop; o núcleo não pode depender dele.

## Consequências
- Nova Fase 24 no roadmap.
- Medidores de memória reconhecem `sys.platform == "android"`.
- Execução longa exige serviço em primeiro plano e retomada por checkpoint.
- Duas implementações de um mesmo hotspot exigem testes de paridade e determinismo por seed.

## Alternativas descartadas
- Reescrita completa em Kotlin agora: custo alto, sem validação do núcleo atual.
- Somente Python/Kivy: interface limitada e sem solução para o GIL.
