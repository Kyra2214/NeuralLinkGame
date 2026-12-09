# Auditoria de autonomia para escolher objetivos intermediários e agenda própria
**Data:** 2026-12-07  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Base inspecionada:** `b87bcb2faee4ec00b60339540970f446b47fab67`  
**Escopo:** grafo de objetivos, execução, objetivos compartilhados, decisão neural e fronteira entre avaliação e agenda individual. Inspeção estática; nenhum teste executado.

## 1. Resumo executivo

O projeto tem um avaliador externo de missão e um grafo declarativo de objetivos com dependências, condições e grupos all/any. O indivíduo não precisa receber a definição de B para que o ambiente verifique a conclusão. Essa separação é importante e deve ser preservada.

O que falta é uma agenda intermediária realmente autônoma. O grafo é fornecido pela fase, o executor ativa objetivos elegíveis e tenta reivindicar tarefas compartilhadas automaticamente. O caminho neural não apresenta uma saída geral para propor, escolher, priorizar, suspender, abandonar ou criar objetivos próprios. Portanto, a existência de objetivos intermediários no grafo não significa que o indivíduo os escolheu.

## 2. Achados

### O1. Objetivos da fase são definidos externamente
**Severidade:** alta para autonomia.

`ObjectiveGraph` recebe uma lista de `ObjectiveDefinition`, dependências, condições, grupos e política all/any. O modelo não registra autor (indivíduo ou ambiente), motivação, prioridade subjetiva, evidência, confiança, custo esperado ou estado de consentimento do indivíduo. O grafo é contrato de avaliação, não agenda própria.

### O2. Executor ativa e tenta executar objetivos sem escolha neural
**Severidade:** alta.

Em `ObjectiveSystem.update()`, o executor percorre todos os objetivos, verifica pré-requisitos, tenta claim no quadro compartilhado e ativa automaticamente o objetivo quando as precondições combinam. Não há uma etapa de escolha neural entre objetivos elegíveis.

### O3. Objetivos compartilhados são reivindicados automaticamente
**Severidade:** alta para cooperação autônoma.

Quando há `SharedObjectiveBoard`, o `ObjectiveSystem` chama `claim()` para o objetivo elegível. A infraestrutura permite claims, leases, conclusão compartilhada e liberação, mas o indivíduo não escolhe explicitamente qual tarefa reivindicar ou negociar com colegas no caminho padrão.

### O4. Vocabulário de objetivos é limitado a sete tipos operacionais
**Severidade:** média-alta.

`ObjectiveKind` enumera `REACH`, `COLLECT`, `ACTIVATE`, `SURVIVE`, `ELIMINATE`, `AVOID` e `TRANSPORT`. O executor implementa cada tipo com semântica específica. Isso cobre tarefas úteis, mas não representa genericamente investigar, aprender mecanismo, testar hipótese, obter ferramenta, ensinar, pedir ajuda, observar, esperar por condição ou resolver uma tarefa que ainda não possui tipo codificado.

### O5. Conclusão de objetivo pode ocorrer por regra automática ou contato
**Severidade:** alta para interpretação de comportamento.

`COLLECT` conclui por contato físico e adiciona o item ao inventário; `ACTIVATE` verifica estado de porta/cenário, que pode ter sido alterado por regra declarativa; `REACH` conclui por zona. Isso permite avaliar resultado sem expor B, mas não prova que o indivíduo escolheu conscientemente aquele subobjetivo ou compreendeu o mecanismo.

### O6. Condições de objetivo também são avaliadas por uma lista fixa
**Severidade:** média-alta.

`_condition_match()` reconhece tipos como proximidade, evento, estado de entidade, item coletado, porta aberta, tempo decorrido, colisão e morte. `ObjectiveCondition.data` é extensível como payload, mas o executor só implementa os tipos conhecidos e retorna falso para outros. Uma condição nova exige alteração central.

### O7. O modelo não separa objetivo escolhido, obrigação externa e tarefa sugerida
**Severidade:** alta.

O status pending/active/completed/failed não identifica se o objetivo foi imposto pela missão, sugerido por outro indivíduo, escolhido voluntariamente, criado como hipótese ou aceito como tarefa de equipe. Também não registra por que o indivíduo mantém ou abandona a intenção.

### O8. Não há ciclo geral de motivação e revisão da agenda
**Severidade:** alta.

Não há contrato comum para gerar opções de objetivo a partir de necessidade/curiosidade, comparar valor esperado, risco, custo e incerteza, escolher, monitorar progresso, detectar conflito, revisar prioridade e registrar o motivo da revisão. O planejamento contextual curto não substitui esse ciclo.

### O9. O objetivo de missão e a agenda do indivíduo precisam continuar separados
**Severidade:** crítica de arquitetura.

O ambiente deve continuar sabendo se B foi alcançado para medir sucesso. Isso não autoriza o objetivo final a aparecer como uma intenção que o indivíduo escolheu, nem a guiar a agenda por coordenadas, distância ou recompensa de proximidade. O avaliador deve verificar; o indivíduo deve descobrir o que fazer.

## 3. Contrato necessário para autonomia

- Manter o objetivo final como critério externo e secreto de avaliação.
- Permitir ao indivíduo criar objetivos intermediários sem modificar a missão externa.
- Distinguir objetivo próprio, tarefa compartilhada, requisito de cenário e sugestão recebida.
- Representar intenção com motivo, evidência, prioridade, custo, risco, prazo e critério de conclusão.
- Permitir escolher entre tarefas elegíveis e reivindicar uma tarefa somente após decisão própria.
- Permitir negociar, recusar, delegar, pedir ajuda, suspender e abandonar.
- Permitir objetivos não espaciais e objetivos ainda não reconhecidos pelo executor.
- Permitir condições composicionais extensíveis, sem enum/lista fixa como único caminho.
- Registrar previsão e resultado para avaliar se o objetivo intermediário realmente ajudou.
- Não punir exploração legítima, espera, investigação ou revisão apenas por não gerar progresso espacial.
- Impedir que B, suas coordenadas, pistas ou proxy de proximidade contaminem agenda, herança, chat ou sensores.

## 4. Testes de regressão propostos

Nenhum teste abaixo foi executado.

1. Manter objetivo B oculto enquanto o avaliador detecta sucesso.
2. Criar objetivo intermediário individual sem alterar o grafo externo da missão.
3. Oferecer múltiplos objetivos elegíveis e exigir escolha neural explícita.
4. Confirmar que o executor não ativa tarefa opcional antes da escolha.
5. Escolher não reivindicar tarefa compartilhada e preservar autonomia.
6. Reivindicar uma tarefa, liberar e selecionar outra com registro do motivo.
7. Pedir ajuda/delegar a tarefa e registrar aceite/recusa do destinatário.
8. Criar objetivo de investigação sem tipo operacional predefinido.
9. Criar objetivo de esperar por evento temporal observável.
10. Abandonar objetivo próprio sem marcar missão externa como fracassada.
11. Pausar e retomar objetivo com estado, evidência e proveniência.
12. Revisar prioridade após ameaça, mudança de regra ou nova evidência.
13. Diferenciar objetivo imposto, sugerido, aceito e criado pelo indivíduo.
14. Verificar que contato automático/ScenarioSystem não prova escolha deliberada.
15. Verificar que concluir objetivo de equipe não prova compreensão individual.
16. Validar condição extensível por capability/handler registrado.
17. Rejeitar handler de objetivo incompatível de forma explícita, sem marcar falha cognitiva do indivíduo.
18. Confirmar que o objetivo externo não é inserido em sensores, memória ou mensagens.
19. Medir valor de objetivos intermediários por retenção/transferência e não apenas score.
20. Comparar indivíduos com agenda autônoma, agenda externa e controle aleatório em múltiplas seeds.

## 5. Prioridade sugerida

1. Formalizar separação entre missão externa, objetivo individual e tarefa compartilhada.
2. Adicionar decisão neural de escolha/gerenciamento de objetivos.
3. Permitir objetivos não espaciais e intenções investigativas.
4. Tornar condições e handlers extensíveis e versionados.
5. Instrumentar motivo, previsão, progresso, revisão e resultado de cada objetivo.
6. Validar autonomia sem vazamento de B e sem recompensa indireta de proximidade.

## 6. Limites desta rodada

- Inspecionados diretamente: `domain/objectives.py`, `engine/objectives.py`, `engine/episode.py`, `cooperation/team.py` e `service/grid_phase.py`.
- Os achados descrevem o executor de objetivos e o protótipo de quadro compartilhado; não afirmam que todo recurso cooperativo está ligado ao executor A→B padrão.
- Nenhum teste executado.
- Nenhum código de produção ou teste alterado.
- Nenhum CI, PR ou merge iniciado.
- `main` permanece intocada.
