# Retomada técnica — NeuralLinkGame

**Atualizado:** 2026-12-05  
**Base oficial:** `main`  
**Commit de referência:** [`ad11534`](https://github.com/Kyra2214/NeuralLinkGame/commit/ad11534d883245fc02cfbc304526091faccbb3a3)

## Estado confirmado

- A `main` está no commit `ad11534`.
- F1.A.1 (fitness estável), F1.A.3 (métrica reavaliável) e F1.A.4 (elitismo alinhado ao ranking) estão integrados.
- A suíte Python no CI do commit de referência passou: 662 testes e 14 subtests em 17,18 s.
- O workflow compilou `:app:assembleDebug` e publicou o APK debug.
- O workflow não executa JUnit/Kotlin, testes instrumentados, instalação em aparelho, benchmark físico ou release.
- Configuração Android: AGP 8.7.3, Kotlin 2.0.21, Chaquopy 17.2.0, Python 3.13, Gradle 8.14.8, Java 17 e SDK 35.
- A branch experimental `investigation/claude-cp-f4a1` foi apagada após integração seletiva.

## Ordem de leitura

1. [Estado real por fase](docs/STATUS.md): fonte canônica de implementação, cobertura e lacunas.
2. [Projeto e roadmap](docs/PROJECT.md).
3. [Motor e arquitetura](docs/ENGINE.md).
4. [Editor e fases](docs/EDITOR.md).
5. [Operações, testes e Android](docs/OPERATIONS.md).
6. [Decisões](docs/DECISIONS.md) e [auditorias](docs/AUDITS.md).

## Próxima etapa recomendada

F1.A.4 está encerrado. O próximo submódulo de F1 ainda não foi definido. Antes de iniciar F1.B/F1.C, escolher problema, contrato, critérios de aceite, testes específicos e limites de alteração.

Lacunas prioritárias:
- executar JUnit/Kotlin em CI;
- validar fluxos críticos do editor e do serviço em aparelho Android;
- executar benchmarks físicos com protocolo reproduzível;
- executar experimentos controlados para medir aprendizagem, retenção, generalização, transferência e cooperação;
- atualizar STATUS.md somente com novas evidências.

## Regras de trabalho

- Prioridade: instruções explícitas, contratos e decisões aprovadas, estado do código e, depois, roadmap histórico.
- Não alterar reward, fitness, penalidades, política de vida ou regras de aprendizagem sem escopo explícito.
- Não declarar aprendizagem a partir de testes unitários ou mera movimentação.
- Manter dados de experimentos fora do código de produção e preservar o isolamento entre experimentos.
- Preservar o histórico de CPs; atualizar o estado atual em STATUS.md.
- Toda integração deve ter testes específicos, regressão completa e evidência de CI compatível com o escopo.

## Evidências

- [CI 47541420431](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47541420431)
- [Commit ad11534](https://github.com/Kyra2214/NeuralLinkGame/commit/ad11534d883245fc02cfbc304526091faccbb3a3)
- [F1.A.1](docs/F1A1_STABLE_FITNESS.md) · [F1.A.3](docs/F1A3_REEVALUABLE_SELECTION.md) · [F1.A.4](docs/F1A4_STABLE_ELITISM.md)
