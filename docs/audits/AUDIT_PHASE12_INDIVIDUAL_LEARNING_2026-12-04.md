# Auditoria da Fase 12: indivíduo neural e aprendizado individual

**Data:** 2026-12-04  
**Branch:** `main`  
**Checkpoint:** CP-100  
**Base auditada:** CP-099 / `45913671372ccfe0bfe2707bdc81acc368b9133e`

## Escopo

Confronto da Fase 12 do Roadmap com o indivíduo modular, o ciclo de episódio, a gravação de experiência, o score, os snapshots e a análise de aprendizado. Auditoria estática; nenhum teste, build, benchmark ou experimento foi executado.

## Requisitos confirmados no núcleo

- `ModularIndividual` conecta `SensorSuite`, corpo, movimento e `BrainPort`; valida as dimensões de entrada/saída e mantém observação, decisão e ação separadas.
- `EpisodeRunner.run_brain()` executa observação → decisão neural → ação → cenário/física/objetivos → consequências, sem controlador externo.
- Cada tick grava a observação usada, a ação aplicada, a posição e os eventos. `ExperienceBuffer` mantém observação, ação, recompensa incremental, próxima observação, terminalidade e contexto, validando finitude, dimensões e ordem dos ticks.
- `ScoreTracker` separa score de descoberta de métricas de conclusão, passos, distância, colisões, erros e mortes. Colisão física não é automaticamente classificada como caminho errado.
- Há produtores automáticos no episódio para entrada em nova célula, coleta de item, abertura de porta, ativação de entidade, conclusão de objetivo e solução da fase. A classificação de novidade continua delegada ao sistema de memória conectado; sem classificador, o chamador precisa informar explicitamente `is_new`.
- `report_wrong_path()` publica `path.wrong` e aplica o contrato de pontuação, mas a busca estática não encontrou chamadores no código atual. Portanto, o evento continua dependente de um produtor semântico explícito; não inferir erro a partir de colisão ou repetição.
- O episódio preserva estados inicial/final, trajetória, eventos, observações, ações e traces neurais. `IndividualSnapshot` e `FileIndividualRepository` persistem estado individual versionado; `FileBrainRepository` persiste os parâmetros do cérebro separadamente.
- `EpisodeRunner.reset()` recria o ambiente com a mesma fase/configuração e reconecta o mesmo cérebro e as políticas/memórias anexadas. A reprodutibilidade efetiva ainda depende da validação final.
- `EpisodeComparison.from_results()` compara score, conclusão, passos e distância entre dois resultados.

## Lacunas e limites reais

1. **Comparação antes/depois:** existe a estrutura de domínio `EpisodeComparison`, mas não foi encontrado fluxo integrado no laboratório para selecionar duas execuções e apresentar a comparação. A interface visual de execução individual também está explicitamente adiada para a Fase 24.
2. **Erros semânticos:** `report_wrong_path()` está disponível, porém sem chamadores identificados. Regras/entidades que realmente conheçam uma consequência semântica deverão produzir o evento; colisões isoladas não bastam.
3. **Aprendizado:** o episódio acumula experiência e consequência, mas não atualiza pesos por gradiente durante a vida. A adaptação dos parâmetros ocorre no ciclo evolutivo da Fase 14. Não chamar mera execução/movimento de aprendizagem comprovada.
4. **Descobertas:** os produtores automáticos cobrem os eventos listados acima; não representam uma classificação universal de qualquer evento do cenário. A validação e a recompensa coletiva seguem as regras da memória, inclusive confirmação independente quando aplicável.

## Decisão

O núcleo da Fase 12 está implementado. Não foi identificado defeito de produção que justifique alteração nesta auditoria. A fase permanece parcial (`[~]`) por causa do fluxo de comparação no laboratório, dos produtores semânticos de erro ainda não ligados e da visualização individual, que pertence à Fase 24. As lacunas devem ser tratadas nas frentes correspondentes sem inventar heurísticas de erro.

**Próximo submódulo:** auditoria da Fase 13, população e execução paralela.
