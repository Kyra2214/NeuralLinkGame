# Segunda Auditoria Independente — NeuralLinkGame

**Status:** em andamento  
**Repositório:** `Kyra2214/NeuralLinkGame`  
**Branch auditada:** `fix/audit-independent-2026-12-06`  
**Branch de auditoria:** `audit/second-independent-2026-12-06`

## Identificação da versão

- SHA de `main` verificado: `6dca6f508348ecd5dc6e530e23a003e7b44c3250`
- SHA declarado no protocolo para a branch de correções: `ae710fff74eb671dd48c0a64c0ea5173221676d8`
- SHA remoto efetivamente verificado para a branch de correções: `8b27be2dad716c8d9240c71eeb4e62854f3f193d`
- **Divergência:** o SHA remoto não corresponde ao SHA declarado. A auditoria prossegue sobre o SHA remoto efetivamente encontrado, sem alterar a branch de correções.
- Commit inicial da branch de auditoria: `8b27be2dad716c8d9240c71eeb4e62854f3f193d`

A branch de auditoria foi criada diretamente do SHA remoto efetivo. Nenhum código de produção ou teste foi alterado nesta etapa.

## Metodologia

A auditoria combinará inspeção estática, execução dos CLIs e executores reais, sondas adversariais independentes, comparação entre caminhos de execução e verificação de persistência/recuperação. Os testes existentes serão tratados como evidência, não como prova suficiente.

Cada módulo será documentado com comandos, evidências, resultado e limitações. Achados serão classificados como crítico, alto, médio ou baixo. Resultados serão distinguidos entre aprovado, reprovado, inconclusivo, não executado e não reproduzido.

## Escopo

Serão reexaminados os 13 módulos definidos no protocolo, os achados A01–A13 e eventuais achados novos A14 em diante. Não serão feitas correções na implementação auditada.

## Registro de progresso

Ver [`PROGRESSO_SEGUNDA_AUDITORIA_2026-12-06.md`](PROGRESSO_SEGUNDA_AUDITORIA_2026-12-06.md).

## Achados

Ainda não investigados.

## Módulo 1 — Documentação e contratos

**Status:** parcialmente conforme. Relatório detalhado: [`audit-notes/module-01.md`](audit-notes/module-01.md).

O módulo confirmou estaticamente os contratos centrais de penalidade, exclusão padrão de `goal` nos raios, autorização explícita para `goal_vector`/proximidade, ranking `score` como padrão e elitismo `1`. A reprodução direta de `ScoreTracker.apply_repeated_cell_penalty(...)` levantou `RuntimeError`, sem aplicação indevida observada do `-30`.

Foram reproduzidas as seguintes inconsistências documentais:

- **DOC-01 (médio):** o README apresenta `main` em `ad11534` como fotografia de estado sem marcar claramente que é histórica.
- **DOC-02 (médio):** o changelog e o fechamento anterior tratam `ae710fff…` como SHA final, enquanto o SHA remoto efetivo auditado é `8b27be2…`.
- **DOC-03 (médio):** `docs/DECISIONS.md` ainda menciona comunicação para cinco indivíduos, mas o executor atual fixa dez por padrão.
- **DOC-04 (baixo/médio):** `ScorePolicy.repeated_cell` continua serializando `-30`, embora a API de aplicação esteja suspensa; a aplicação indevida não foi reproduzida.
- **DOC-05 (médio):** o help da CLI A→B ainda descreve `contextual` como desligando `-50/pressão`, contradizendo a regra e a implementação corrigida.

Limitações principais: `pytest` não está instalado; portanto, a suíte e regressões pytest não foram executadas. `compileall`, scripts estáticos e reproduções Python diretas foram executados. Não foram alterados arquivos de produção, testes ou configurações.
