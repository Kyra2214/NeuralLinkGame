# NeuralLinkGame: retomada de sessão

**Atualizado:** 2026-12-03  
**Branch autorizada:** `main`  
**Estado:** protótipo em desenvolvimento. Não há release publicada.

## Regra de trabalho atual

- O objetivo é desenvolver um motor/cérebro agnóstico de jogos. Recebe-se o objetivo; o agente deve descobrir como alcançá-lo. Não injetar trajetórias, direções ou estratégias prontas para fazê-lo passar.
- O protótipo 10×10/A→B é um laboratório de comportamento, não o produto final. Pokémon FireRed é um benchmark futuro desejado, não uma capacidade já implementada.
- Implementação diretamente no GitHub, sem depender de ZIP.
- **Testes durante o desenvolvimento são permitidos e desejados.** O GitHub Actions é o laboratório de regressão; adicionar cobertura comportamental quando houver uma lacuna real.
- Distinguir implementação, teste automatizado, build debug e validação física. Não declarar aprendizagem sem métricas de aprendizagem.
- Não preparar release, assinatura ou publicação como prioridade. APK debug é apenas artefato de desenvolvimento.
- Manter código e documentação separados conforme o verificador do projeto; configurações/relatos de experimentos pertencem à documentação, enquanto os testes automatizados do comportamento do produto permanecem em `tests/`.

## Estado atual confirmado

### CI e build

- **CI #279 aprovado**, commit `a1794c774acf3fb4f5ecac74b7a77f52aa87b7d2`: **495 testes Python aprovados, zero ignorados, zero warnings de pytest e 9 subtests aprovados**; APK debug compilado e publicado. [Execução #279](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47010056189).
- O warning ZIP foi capturado e validado explicitamente com `assertWarnsRegex`; os dois testes condicionados a Android foram convertidos em testes multiplataforma com API `resource` simulada. A simulação não substitui validação do kernel em aparelho.
- CI #278 registrou uma falha transitória no primeiro fixture dos testes de memória; a correção dos valores padrão foi validada pelo CI #279.
- CI #267 corrigiu a configuração ABI/Chaquopy e também compilou o APK debug. [Execução #267](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47002938176).
- CI #268 e #269 foram etapas intermediárias da regressão multi-geração. [#268](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47004877833) · [#269](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47005123583).
- O workflow executa `pytest -q -rs` e compila APK debug. Não executa JUnit/Kotlin, instrumentação Android, instalação em aparelho, benchmark físico ou release.
- Os commits documentais posteriores ao código testado não acionam CI porque o filtro do workflow não inclui mudanças somente em documentação. Não atribuir a eles uma nova execução.

### Regressão multi-geração

Arquivo: `tests/test_multi_generation_progression.py`.

- Executa a geração 0, depois os descendentes da geração 1 e depois os descendentes da geração 2.
- Verifica produção das gerações 1, 2 e 3, tamanho populacional, parentesco e encerramento dos ciclos.
- Exige saída neural não nula e deslocamento físico não nulo em todos os indivíduos amostrados das gerações 1 e 2.
- Não injeta ações nem estratégias.
- **Limite:** comprova execução e movimento na amostra determinística, não aprendizagem de A→B, melhora de score, taxa de sucesso ou generalização.

Auditoria: [AUDIT_MULTI_GENERATION_REGRESSION_2026-12-03.md](docs/audits/AUDIT_MULTI_GENERATION_REGRESSION_2026-12-03.md).

## Documentação de referência

- [Guia de testes automatizados](docs/AUTOMATED_TESTS.md): o que a suíte verifica, o que o CI executa e lacunas.
- [Auditoria dos skips e warning](docs/audits/AUDIT_TEST_SKIPS_WARNING_2026-12-03.md): causa, correção, evidência e limites.
- [Resultados de testes](docs/TEST_RESULTS.md): números e histórico de execuções.
- [Roadmap](docs/ROADMAP.md): planejamento e estado por checkpoint.
- [Auditoria de sincronização documental](docs/audits/AUDIT_DOCUMENTATION_SYNC_2026-12-03.md): divergências e correções desta rodada.
- [Visão do projeto](docs/PROJECT_VISION.md) e [arquitetura](docs/ARCHITECTURE.md).
- [Protocolo de benchmark Android](docs/ANDROID_BENCHMARK_PROTOCOL.md): protocolo pronto, medições físicas pendentes.

## Pendências técnicas prioritárias

1. Medir aprendizagem real: score, distância ao objetivo, taxa de sucesso e diversidade ao longo de gerações, com múltiplas seeds e horizonte adequado.
2. Criar baseline de controle sem ensinar estratégia e sem injetar trajetórias.
3. Corrigir a lógica real se a avaliação revelar falha de reward, seleção, herança, mutação, observação ou ação.
4. Validar em Android físico o editor, serviço foreground, recuperação, permissões, memória e estabilidade.
5. Executar testes JUnit/Kotlin e instrumentados; o workflow atual apenas compila o app.
6. Realizar benchmark em aparelhos reais antes de otimizar/portar hotspots.

## Estado Android

- CI #267–#279 compilou APK debug com sucesso nas execuções aprovadas; o CI #278 foi uma falha intermediária de teste, corrigida no #279.
- CP-074/075/076 têm integração implementada, mas o comportamento real de importação/exportação, execução em segundo plano, retomada, orçamento e adaptação térmica ainda precisa de validação física.
- CP-077 tem protocolo documental; não há medições reais.
- CP-078 trata de infraestrutura futura de release/SBOM. Não é prioridade e não existe release assinada/publicada.

## Histórico

Os detalhes históricos das fases e falhas anteriores foram preservados em:
- [AUDIT_CI_REPAIR_202_203_2026-12-02.md](docs/audits/AUDIT_CI_REPAIR_202_203_2026-12-02.md)
- [AUDIT_CP060_CP071_2026-12-02.md](docs/audits/AUDIT_CP060_CP071_2026-12-02.md)
- [AUDIT_CP075_ANDROID_FOREGROUND_RECOVERY_2026-12-02.md](docs/audits/AUDIT_CP075_ANDROID_FOREGROUND_RECOVERY_2026-12-02.md)
- [AUDIT_CP076_MOBILE_RESOURCE_PROFILES_2026-12-02.md](docs/audits/AUDIT_CP076_MOBILE_RESOURCE_PROFILES_2026-12-02.md)
- [AUDIT_CP077_ANDROID_BENCHMARK_PROTOCOL_2026-12-02.md](docs/audits/AUDIT_CP077_ANDROID_BENCHMARK_PROTOCOL_2026-12-02.md)
- [AUDIT_CP078_ANDROID_RELEASE_SBOM_2026-12-02.md](docs/audits/AUDIT_CP078_ANDROID_RELEASE_SBOM_2026-12-02.md)

> Notas antigas que diziam que os testes seriam adiados até o final do roadmap estão superadas. A regra vigente é testar durante o desenvolvimento, sem confundir testes automatizados com validação em aparelho.


## Atualização de trabalho: benchmark de aprendizagem

- Adicionado `src/neural_link_game/lab/evolution_benchmark.py`: harness multi-seed que executa o ciclo real de evolução e um controle aleatório reproduzível no mesmo mapa/horizonte.
- Adicionado `tests/test_evolution_benchmark.py`: cobre integração multi-seed, existência das métricas e rejeição de seeds duplicadas.
- Adicionado `docs/LEARNING_BENCHMARK.md`: comando de execução, desenho do controle, métricas e limites de interpretação.
- **Ainda não há resultado experimental completo.** A aprovação do teste smoke valida o harness, não demonstra aprendizagem. Próximo passo: confirmar CI, executar benchmark completo, comparar tendência entre seeds e investigar reward/seleção/herança caso não haja sinal consistente.


## Benchmark multi-seed: estado atual

- Harness: `src/neural_link_game/lab/evolution_benchmark.py`.
- Testes: `tests/test_evolution_benchmark.py`, aprovados no CI #273.
- Execução manual remota: workflow `.github/workflows/learning-benchmark.yml`, com artefato JSON.
- Guia: `docs/LEARNING_BENCHMARK.md`.
- **Pendente:** validar CI da alteração de elitismo padrão (`elite_count=1`) e executar novamente o benchmark de referência. A auditoria confirmou que o padrão anterior não preservava nenhum genoma intacto. O teste novo exige uma cópia exata do melhor progenitor, sem mutação. Ainda falta investigar alinhamento score/reward com objetivo e demonstrar conclusão consistente.
