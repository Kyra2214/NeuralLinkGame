# Auditoria da Fase 12: aprendizado individual

**Data:** 2026-12-06  
**Branch:** `audit/phase-12-individual-learning-validation-2026-12-06`  
**Base:** branch da Fase 11, commit `55a9365a3be0992bd0f278520a5bd25c00642676`

## Escopo auditado

Foram inspecionados `domain/experience.py`, `memory/learning_memory.py`, `engine/individual_planning.py`, `lab/learning_analysis.py`, os repositórios de episódios e os caminhos de reinicialização/retensão. A auditoria separou registro de experiência, memória, análise de resultados, planejamento e evidência de aprendizagem.

## Evidência executada

Os seguintes comandos foram executados localmente com `PYTHONPATH=src python3 -m pytest -q`:

- Experiência, memória, análise, planejamento, retenção e integração: **200 passed** em 1,93 s.
- Persistência, reinicialização, repositórios e ciclo de vida: **87 passed** em 0,92 s.
- Buffer de experiência, isolamento entre indivíduos, memória herdada e consultas coletivas: **106 passed, 19 subtests passed** em 0,73 s.

Total desta fase: **393 testes aprovados e 19 subtests aprovados**, em execução local. Esses números não são resultados de CI.

## Constatações

- **Implementado e testado:** `ExperienceBuffer` registra observação, ação, recompensa, próxima observação, terminalidade e contexto, validando finitude, dimensões e ordem temporal.
- **Implementado e testado:** a memória de habilidades persiste em SQLite, rejeita movimento neutro sem consequência, não transforma falha isolada em conhecimento permanente, refuta padrões com evidência negativa suficiente e consulta apenas habilidades validadas no contexto.
- **Implementado e testado:** persistência, recuperação após reinicialização, retenção, importação/serialização e isolamento por identidade/experimento nos caminhos cobertos.
- **Implementado e testado:** planejamento usa o mapa individual e declara conhecimento local; os testes verificam que não consulta mapa global nem transforma a ausência de B em erro de caminho.
- **Implementado e testado:** `learning_analysis` é somente leitura, separa indicadores de exploração, perdas, conclusão, progresso, herança e comparação filho-pais, e retorna veredito inconclusivo quando há dados insuficientes.
- **Validado parcialmente:** reutilização de estratégias é exercitada por testes de consulta e sensores, mas a eficácia comportamental em tarefa nova não foi demonstrada.

## Separação obrigatória de evidências

1. **Mecanismo:** implementado nos módulos e exercitado pelos testes listados.
2. **Validação técnica:** os contratos e a persistência foram aprovados nas execuções locais registradas.
3. **Aprendizagem experimental:** **não comprovada nesta fase**. Não foi executado protocolo controlado que compare desempenho antes/depois ou contra controle sob seeds e parâmetros registrados.
4. **Retenção:** persistência e recuperação técnica foram testadas; retenção comportamental prolongada não foi medida.
5. **Transferência:** não comprovada. A existência de consulta, herança ou ação reutilizada não prova generalização para mapas/tarefas inéditos.

## Regra de B

O planejamento individual usa somente observações, ações e `IndividualSpatialMap` da vida. O módulo de análise pode receber a posição de B para calcular métricas de pesquisa, mas isso não é enviado ao cérebro nem usado pelo planejador para fornecer uma ação privilegiada. A auditoria não encontrou recompensa por aproximação no mecanismo de experiência individual coberto nesta fase.

## Limitações e pendências

- Não foram executados Android, JUnit/Kotlin, aparelho físico ou benchmark de desempenho.
- Não foi realizado experimento controlado de aprendizagem A→B, retenção ou transferência.
- A análise de progresso por distância até B é uma métrica de observação do laboratório, não evidência causal e não deve ser confundida com aprendizagem.
- A memória de habilidades valida padrões por repetição de consequências, mas isso não demonstra competência geral nem garante que uma estratégia funcione em contexto não observado.

## Conclusão da fase

A Fase 12 está **validada tecnicamente em parte**, com seus mecanismos de experiência, persistência, consulta e planejamento exercitados. A fase permanece **pendente de evidência experimental** de aprendizagem, retenção comportamental e transferência. Não houve alteração de código de produção ou testes, nem CI ou merge.
