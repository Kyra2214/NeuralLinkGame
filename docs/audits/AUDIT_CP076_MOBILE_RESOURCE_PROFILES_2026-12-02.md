# Auditoria CP-076: perfis adaptativos de recursos móveis

**Projeto:** NeuralLinkGame  
**Data:** 2026-12-02  
**Branch:** `main`  
**Escopo:** definir presets de execução Android e mapeá-los para o contrato existente `ExecutionBudget`.

## Presets

| Perfil | População máxima | Passos por geração | Tempo por geração |
|---|---:|---:|---:|
| Econômico | 8 | 50.000 | 600 s |
| Equilibrado | 16 | 100.000 | 1.200 s |
| Desempenho | 32 | 200.000 | 1.800 s |

Os valores são limites iniciais heurísticos, não recomendações calibradas por benchmark.

## Mapeamento para ExecutionBudget

- `max_workers=1` em todos os perfis: o caminho Android permanece serial até que benchmark e testes de paridade demonstrem vantagem e segurança térmica do paralelismo.
- `max_population_size`: teto por perfil, exibido e validado no diálogo de criação e validado novamente no repositório antes da chamada ao núcleo.
- `max_population_steps` e `max_wall_seconds`: limites por geração; exceder o orçamento impede avaliação/reprodução de uma geração parcial, conforme o contrato existente.
- `max_memory_bytes`: linha de base do PSS atual do processo mais uma folga proporcional à memória disponível, com piso desejado de 384 MiB, limitado a no máximo 35% da memória física (em aparelhos menores, o teto físico prevalece). Não é usado `hard_memory_limit_bytes`/RLIMIT_AS.
- Sem limite fixo `max_entities_per_world`: a complexidade das fases varia e um teto arbitrário poderia rejeitar fases válidas sem medição.

## Energia e temperatura

- Battery Saver ou temperatura moderada reduzem o perfil um nível (Desempenho → Equilibrado; Equilibrado → Econômico).
- Temperatura severa força Econômico.
- A UI mostra o perfil efetivo e aplica seu teto de população.
- O repositório recalcula o perfil imediatamente antes de criar o experimento e recusa a criação se a população exceder o novo teto, cobrindo mudanças de temperatura/energia entre a escolha e a confirmação.
- Os sinais usados são Battery Saver e estado térmico Android (API 29+). Não há monitoramento contínuo de bateria/temperatura durante uma geração; os limites de tempo/passos/memória funcionam como contenção por geração.

## Arquivos alterados

- `MobileResourceProfiles.kt`: presets, ajuste por energia/temperatura e conversão para JSON `ExecutionBudget`.
- `CoreBridge.kt`: acesso ao orçamento calculado com contexto Android.
- `NlgRepository.kt`: envio do orçamento e validação final do tamanho da população.
- `NlgViewModel.kt`: passagem do perfil escolhido.
- `ui/ExperimentsScreen.kt`: seletor de perfil, teto de população e aviso de perfil efetivo.
- Documentação: `docs/ROADMAP.md`, `docs/ANDROID.md`, `CHANGELOG.md`, `RESUME_SESSION.md`.

## Commits principais

- `d4c6f471` cria os perfis móveis.
- `7bf229d6` conecta a geração de orçamento à ponte Android.
- `226f1382` envia o orçamento na criação.
- `b917ce7a` propaga o perfil pelo ViewModel.
- `3ebeac69` adiciona o seletor e validação visual.
- `39e240a3` expõe o perfil efetivo após limites térmicos/energia.
- `df82da98` valida a população pelo perfil efetivo.
- `1603aa1b` mostra o perfil efetivamente aplicado.
- `26c22f57` usa PSS atual como base da estimativa de memória.
- `8ba4565a` valida a população no repositório.
- `abc7bd44` converte falha de validação em `Result.failure`.
- `93ca6bb5`, `74cb6d7b`, `db79d268`, `d1f15021` aplicam ExecutionBudget também à geração ao vivo.
- `1151d3b5`, `4cc22b00`, `8f373d0e` atualizam a documentação do estimador para refletir a base PSS atual.
- `d2fed89a` faz o teto de 35% da RAM física prevalecer sobre o piso desejado de 384 MiB em aparelhos de pouca memória.

## Limites e validação

- Nenhum build Gradle, teste automatizado, teste JUnit, benchmark ou teste em aparelho foi executado.
- PSS e RSS são métricas diferentes; a folga de 384 MiB é uma heurística conservadora, não uma garantia de limite exato de RSS.
- Battery Saver e estado térmico são amostrados no momento da criação. Não existe adaptação contínua dentro de uma geração.
- Os presets precisam ser calibrados em aparelhos reais de diferentes classes de RAM/CPU, e o comportamento de memória Android/Chaquopy precisa ser confirmado.
- O caminho serial é intencional. Não afirmar que os workers paralelos foram habilitados.

## Próximo passo

Continuar as medições de desempenho em dispositivos reais quando a implementação restante do roadmap estiver concluída. Identificar hotspots com dados antes de portar qualquer algoritmo para Kotlin. A validação geral continua reservada ao marco final.


## Adendo de validação posterior — 2026-12-03

A regra original de adiar testes até o final do roadmap foi revogada. Os CI #267–#270 compilaram o APK debug; o CI #270 aprovou a suíte Python (491 aprovados, 2 ignorados, 1 aviso e 9 subtests). As afirmações deste relatório de “sem build/testes” descrevem o estado em 2026-12-02 e foram superadas quanto à compilação geral e à suíte Python.

**Ainda não validado:** calibração dos perfis em aparelhos reais, PSS/RSS em condições reais, comportamento térmico/energia durante a geração, estabilidade e eficácia dos limites em fabricantes/versões Android diferentes. Os valores continuam heurísticos. CP-076 permanece parcialmente validada.
