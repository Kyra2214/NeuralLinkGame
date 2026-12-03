# Auditoria de sincronização da documentação

**Data:** 2026-12-03  
**Branch:** `main`  
**Objetivo:** comparar as afirmações documentais com o código, os testes e as execuções CI disponíveis, corrigindo divergências sem apagar o histórico.

## 1. Evidência usada

- Inventário atual de `README.md`, `RESUME_SESSION.md`, `CHANGELOG.md`, `docs/**`, `tests/**` e `.github/workflows/android-apk.yml`.
- Workflow atual: suíte Python via pytest e compilação/publicação do APK debug.
- Execução de código mais recente: CI #271, commit `235456ba58757dcbb72c457060084d988ac23e90`, conclusão `success`. O commit alterou somente um comentário em `android/gradle.properties`; não mudou comportamento.
- Resultado do CI #271: 491 testes aprovados, 2 ignorados, 1 aviso, 9 subtests aprovados; Gradle concluiu o build debug e publicou o artefato. O CI #270 é a validação comportamental multi-geração mais recente.
- Commits posteriores de documentação não acionam o workflow, pois os filtros do workflow não incluem alterações somente em documentação.

## 2. Divergências encontradas

| Documento/área | Divergência | Tratamento nesta sincronização |
|---|---|---|
| `docs/TEST_RESULTS.md` | Último registro visível era 30/11, sem os CI #267 a #270 | Adicionado o estado atual e links para as execuções; histórico anterior preservado |
| `RESUME_SESSION.md` | Cabeçalho dizia que a regressão aguardava CI, embora #270 já estivesse aprovado; repetia estados antigos e pendências já superadas | Substituído por um snapshot atual conciso, com histórico apontado para auditorias |
| `README.md` | Link “Benchmark e robustez operacional” apontava para o documento de backup; apresentação não explicava com clareza o protótipo/motor | Corrigido o link e atualizado o resumo do estado atual |
| `docs/ROADMAP.md` | CP-060 a CP-078 continham frases “não executado/sem build” que eram verdadeiras na data da auditoria, mas ficaram desatualizadas após CI posteriores; alguns estados antigos ainda descreviam a regra revogada de adiar testes | Adicionado snapshot de evidência atual que prevalece sobre notas históricas; histórico não foi apagado |
| Auditorias CP-060–071, CP-075 e CP-076 | Declaravam que testes/build não haviam sido executados, sem registrar os CI posteriores | Adendos datados distinguem o estado original da validação posterior |
| `CHANGELOG.md` | Entradas históricas descreviam corretamente o estado na data, mas faltava o resultado posterior de correção Android e regressão multi-geração | Adicionada entrada Unreleased de validação e documentação |
| `docs/ANDROID.md` | Estado dizia que Gradle não havia compilado e mantinha números antigos; fluxo SAF e release não distinguiam build debug de validação | Atualizado para CI #271 e separados build debug, teste físico, SAF e SBOM |

## 3. Estado confirmado após sincronização

### Código e testes

- CI #267 corrigiu a configuração ABI/Chaquopy e compilou o APK debug.
- CI #268 executou a primeira regressão multi-geração.
- CI #269 fortaleceu a regressão para exigir ação neural e deslocamento nos descendentes da geração 1.
- CI #270 ampliou a execução à geração 2, exigindo ação e deslocamento e produzindo a geração 3.
- O último resultado confirmado é o #271. Nenhum teste foi executado apenas por atualizar documentos; #271 foi acionado pelo ajuste de comentário em `android/gradle.properties`.

### Limites de evidência

A regressão multi-geração comprova execução, ação neural não nula e deslocamento físico não nulo nas amostras verificadas. Não comprova que os agentes aprenderam a alcançar A→B, que a pontuação melhora ou que há generalização.

O workflow atual não executa JUnit, testes instrumentados, testes físicos, benchmark em dispositivo ou build de release. O APK produzido é debug e artefato temporário, não release.

## 4. Regras de interpretação documental

- Auditorias antigas preservam o que era conhecido e executado na data em que foram escritas.
- Adendos posteriores atualizam o estado sem reescrever o passado.
- O estado atual do roadmap e do documento de testes prevalece quando uma nota histórica ficou desatualizada.
- “Implementado”, “testado”, “aprovado no CI”, “compilado” e “validado em aparelho” são estados diferentes.
- Nenhuma documentação deve afirmar aprendizagem, desempenho ou generalização sem experimento que meça essas propriedades.
- A regra de adiar todos os testes até o fim do roadmap está revogada desde 2026-12-03; testes durante desenvolvimento são permitidos e desejados.
- O projeto permanece protótipo em desenvolvimento. Não há release publicada nem trabalho de release autorizado como prioridade.

## 5. Pendências documentais e técnicas

- Continuar sincronizando o roadmap por checkpoint, removendo apenas afirmações efetivamente superadas e preservando o histórico.
- Corrigir, em etapas futuras, docstrings de testes que ainda dizem “reservados para validação final”, pois os arquivos já são coletados pela suíte pytest atual.
- Implementar avaliação quantitativa de aprendizagem e baseline sem injetar estratégias.
- Adicionar execução JUnit/Kotlin e testes Android apropriados ao workflow quando houver ambiente e valor de cobertura.
- Fazer validação física separada quando houver aparelho disponível.

## 6. Arquivos sincronizados nesta auditoria

- `docs/AUTOMATED_TESTS.md` (novo)
- `docs/TEST_RESULTS.md`
- `docs/ROADMAP.md`
- `docs/ANDROID.md`
- `docs/ANDROID_RELEASE.md`, `docs/DEPENDENCIES.md` and `android/gradle.properties` (ABI packaging wording/comment and SBOM graph status corrected)
- `docs/audits/AUDIT_CP078_ANDROID_RELEASE_SBOM_2026-12-02.md` (adendo correcting removal of ABI splits)
- `docs/ARCHITECTURE.md`
- `docs/PROJECT_VISION.md`
- `docs/audits/AUDIT_CP060_CP071_2026-12-02.md` (adendo)
- `docs/audits/AUDIT_CP075_ANDROID_FOREGROUND_RECOVERY_2026-12-02.md` (adendo)
- `docs/audits/AUDIT_CP076_MOBILE_RESOURCE_PROFILES_2026-12-02.md` (adendo)
- `docs/BODY_PROFILES.md`, `docs/COOPERATION.md`, `docs/DATA_INTEGRITY_BACKUP.md`, `docs/INDIVIDUAL_MAP_SENSOR.md`, `docs/NEURAL_NETWORK.md`, `docs/OBSERVABILITY.md`, `docs/PHYSICS.md` e `docs/RESEARCH_PROTOCOLS.md` (adendos de validação)
- `docs/CONSOLIDACAO-PRE-EXP005.md`, `docs/CORRECOES_CHAT_E_TURNOS.md`, `docs/REFERENCE_ENVIRONMENT.md`, `docs/ADVANCED_CHALLENGES.md`, `docs/EXAMPLE_PHASES.md`, `docs/BRAND.md`, `docs/INDIVIDUAL_LEARNING.md` e `docs/POPULATION.md` (adendos de status)
- `README.md`
- `CHANGELOG.md`
- `RESUME_SESSION.md`

Também foi corrigida uma divergência de empacotamento Android: a documentação ainda afirmava que havia APK split por ABI, mas o bloco `splits.abi` foi removido para resolver o conflito com Chaquopy. A configuração atual seleciona ABIs por `ndk.abiFilters` e não produz APKs separados por ABI. Outra divergência corrigida: o build debug já resolveu o grafo Gradle, mas o gerador SBOM ainda não exporta as dependências transitivas/BOM-managed para o inventário.

A visão e a arquitetura também foram atualizadas para retirar afirmações de fundação que já não descreviam o código atual e alinhar a prioridade ao motor agnóstico de jogos.

Esta auditoria não afirma que cada uma das dezenas de páginas técnicas do repositório foi reescrita. Ela identifica o conjunto de documentos centrais com afirmações de estado que precisavam de sincronização e registra explicitamente o que permanece histórico ou pendente.
