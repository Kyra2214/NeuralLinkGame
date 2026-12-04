# Auditoria de CI — correção de memória coletiva (2026-12-04)

## Objetivo

Deixar o workflow Android APK verde: suíte Python sem falhas, sem testes ignorados indevidos, sem warnings de pytest e sem alertas de depreciação das GitHub Actions.

## Branch e PR

- Branch de trabalho: `fix/ci-560-collective-memory`.
- PR de validação: [#15](https://github.com/Kyra2214/NeuralLinkGame/pull/15).
- Não integrar à `main` até todos os critérios de CI e revisão estarem aprovados.

## Evidência inicial

- CI #584, antes da sincronização da branch: 630 testes aprovados, 17 falhas e 14 subtests aprovados.
- CI do PR #15 no commit `78e70175bb2bbc229d48d811ff539f172face86d`: 633 testes aprovados, 14 falhas e 14 subtests aprovados.
- O job falhou na suíte Python; as etapas de build e publicação do APK foram corretamente ignoradas.
- Falhas observadas abrangem contratos antigos do editor, metadados de vida, validação de fase, integração/publicação de evidências coletivas e orientação de patrulha. Cada falha precisa ser classificada como defeito de produção ou expectativa desatualizada; não mascarar falhas apenas alterando asserts.
- O log também apontou depreciação do runtime Node.js 20 em `actions/checkout@v4` e `actions/setup-python@v5`.

## Alteração de infraestrutura

- Atualizado `actions/checkout@v4` para `actions/checkout@v7`.
- Atualizado `actions/setup-python@v5` para `actions/setup-python@v7`.
- Commit: `d844bfe11b6f8c4db4588a07b73b92636c973b62`.
- CI #591 foi iniciado no PR #15 para verificar a alteração. Resultado ainda pendente neste registro inicial.

## Critérios de encerramento

1. Suíte Python completa: zero falhas.
2. Testes ignorados: zero, exceto quando houver justificativa explícita e aprovada.
3. Warnings de pytest: zero.
4. GitHub Actions: zero avisos de runtime/depreciação no log.
5. Build `:app:assembleDebug` aprovado e artefato APK publicado.
6. Documentação de testes, changelog e retomada atualizados com commit e execução reais.
7. PR revisado e integrado à `main` somente após a evidência acima.

## Limites

- Um CI verde comprova os testes e o build executados pelo workflow; não comprova teste JUnit/Kotlin, instrumentação, instalação em aparelho ou validação física Android.
- Nenhuma alteração de reward, fitness, penalidades ou critérios de aprendizagem está autorizada como atalho para corrigir CI.
- Não remover, desativar ou marcar testes como xfail/skip para obter aprovação.
