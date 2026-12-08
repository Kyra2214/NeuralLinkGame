

### Implementação incremental — journal recuperável de falhas do EventBus (módulo 0.31)

O módulo 0.31 tratou a lacuna de volatilidade identificada no portão integrado. `WorldEvent` pode ser reconstruído de seu envelope, `DispatchFailure` pode ser serializada, e `EventBus` expõe journal versionado por `failures_snapshot()` e restaura falhas por `restore_failures_snapshot()`. Falhas permanecem observáveis quando o retry ainda falha; handlers ausentes não são tratados como sucesso.

A unidade não declara persistência automática, atomicidade distribuída ou retry automático: o chamador ainda deve armazenar o journal e registrar handlers compatíveis após reinício.

Evidência: `audit-notes/module-00-31-event-failure-journal.md`; regressão focada: **23 passed**; suíte completa: **2.342 passed, 33 subtests passed** em 71,52 s; `py_compile` e `git diff --check` aprovados.

A Fase 0 permanece aberta. **Próxima unidade:** revalidar o portão integrado e selecionar a próxima lacuna comprovada sem implementar aceitação cognitiva da Fase 2.
