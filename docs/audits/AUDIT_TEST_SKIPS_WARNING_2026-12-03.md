# Auditoria: remoção dos skips e do warning de pytest

**Data:** 2026-12-03  
**Branch:** `main`  
**Commit validado:** `a1794c774acf3fb4f5ecac74b7a77f52aa87b7d2`  
**CI final:** [#279](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47010056189)

## Objetivo

Investigar os dois testes ignorados e o warning recorrente da suíte Python, corrigindo as causas sem apagar cobertura, mascarar avisos ou confundir simulação multiplataforma com validação física Android.

## Achado 1: dois testes ignorados

O workflow executa em `ubuntu-24.04`. A opção `-rs` no pytest (introduzida no commit `296e9c50f4df345198a536b22d1149bc9c688bb9`, CI #277) revelou as duas razões:

- `tests/test_hard_memory_limit.py:53`: `RLIMIT_AS é aplicado somente no Android`.
- `tests/test_hard_memory_limit.py:62`: `RLIMIT_AS é aplicado somente no Android`.

Ambos estavam sob `@unittest.skipUnless(sys.platform == "android", ...)`. A cobertura era útil, mas não executava no runner Linux.

### Correção

Os dois casos foram convertidos em testes multiplataforma. O arquivo agora injeta um módulo `resource` simulado em `sys.modules`, força `sys.platform` para `android` apenas no escopo do teste e substitui a leitura de memória virtual por um valor controlado.

A cobertura exercita:

1. aplicação do limite `RLIMIT_AS` e alteração do limite soft;
2. preservação do limite hard;
3. restauração dos valores anteriores ao sair do context manager;
4. rejeição de um limite inferior à memória virtual atual.

O fixture simulado foi corrigido após a primeira execução revelar argumentos obrigatórios sem valores padrão. A falha ficou registrada no CI #278; o commit seguinte corrigiu o fixture e o CI #279 aprovou.

**Limite:** esses testes exercitam o contrato Python e o fluxo de chamadas da API simulada. Não provam que um kernel Android real aceitará o limite, nem que o processo terá o comportamento esperado sob pressão de memória. Teste em aparelho/Termux continua pendente.

## Achado 2: warning de ZIP duplicado

O teste `tests/test_project_integrity.py::ProjectIntegrityTests::test_backup_detects_tampered_archive_payload` cria intencionalmente uma segunda entrada `knowledge/facts.json` no ZIP para simular adulteração. A biblioteca `zipfile` emite `UserWarning` ao escrever o nome duplicado.

### Correção

A escrita foi envolvida por `self.assertWarnsRegex(UserWarning, "Duplicate name")`. O teste continua exigindo que a biblioteca emita o aviso esperado, mas o warning é capturado e validado no próprio teste. Não foi usado filtro global, supressão genérica ou remoção da condição de adulteração.

O CI #276 confirmou que o warning não aparece mais como warning não tratado do pytest.

## Evidência de CI

| Execução | Resultado | Significado |
|---|---|---|
| [#276](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47009667561) | Sucesso, 493 pass, 2 skipped | Warning ZIP capturado; ainda não exibia razões dos skips |
| [#277](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47009678345) | Sucesso, 493 pass, 2 skipped | `-rs` identificou os dois skips Android-only |
| [#278](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47009969386) | Falha, 1 failed, 494 passed | Erro no fixture novo: faltavam valores padrão de `soft` e `hard` |
| [#279](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47010056189) | **Sucesso, 495 passed, 0 skipped, 0 pytest warnings, 9 subtests** | Correção final validada; APK debug compilado e publicado |

## Conclusão

Os dois skips foram removidos por substituição de testes condicionados à plataforma por testes simulados que executam no CI. O warning de ZIP permanece como comportamento intencional testado, mas deixa de poluir o resumo de warnings do pytest. A suíte final passou integralmente no CI #279.

Os logs ainda podem conter avisos de depreciação de versões de GitHub Actions/Node.js. Eles são avisos da infraestrutura do workflow, não warnings do pytest, e não impediram a execução de passar.

## Próximos passos

- Manter a simulação no CI para regressão multiplataforma.
- Acrescentar validação Android real quando houver testes instrumentados ou aparelho/Termux disponível.
- Separar warnings da suíte Python de avisos de manutenção do runner/actions ao auditar futuras execuções.
