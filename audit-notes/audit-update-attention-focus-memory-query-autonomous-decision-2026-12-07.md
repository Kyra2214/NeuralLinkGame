# Auditoria de atenção, seleção de informação e autonomia decisória
**Data:** 2026-12-07  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Escopo:** inspeção estática do ciclo `observe → decide → step`, planejamento contextual, consulta de memória e atualização automática do mundo. Nenhum teste foi executado.

## 1. Resumo executivo

A decisão de movimento no fluxo neural padrão é produzida pelo cérebro. Memórias coletivas e episódicas só substituem a ação quando políticas opcionais estão conectadas e selecionam uma transição compatível. O replay está desativado no fluxo padrão do serviço, conforme auditoria/documentação anterior.

Isso não significa que toda decisão cognitiva seja neural. O executor escolhe quando ingerir mensagens, quais memórias consultar, como construir o contexto, quais sinais agregados entram na observação e quando atualizar mundo, cenário e objetivos. Algumas decisões especializadas possuem saídas neurais próprias; outras permanecem como políticas fixas do executor.

## 2. Achados

### A1. A rede escolhe ação física e alguns modos especializados, mas não escolhe livremente o foco cognitivo
**Severidade:** alta para autonomia geral.

`EpisodeRunner.decide()` executa o cérebro sobre a observação e extrai a ação física. Quando habilitadas, saídas extras permitem decidir aceite de oferta espacial, publicação voluntária e `plan_mode`. Não há, no contrato observado, uma saída geral para selecionar entre investigar, consultar uma memória específica, formular/testar hipótese, interagir com objeto, pedir ajuda ou alternar foco.

A rede recebe sensores e sinais agregados de memória, mas a consulta e a montagem desses sinais são organizadas externamente. Assim, perceber sinais de memória não equivale a decidir deliberadamente qual memória examinar.

### A2. Recuperação de memória é disparada pelo executor, não por uma consulta neural geral
**Severidade:** alta.

Depois da ação neural, `decide()` calcula `context_id` por um resolver ou pelo estado de fase/objetivos. Se políticas estiverem conectadas, consulta memória coletiva e/ou episódica e pode substituir a ação neural por replay. Não há uma escolha neural geral de consultar/não consultar, escolher fonte, pedir mais evidência ou comparar hipóteses.

No serviço padrão, as políticas de replay são configuradas como desativadas/ausentes, então a ação permanece neural. Isso reduz interferência externa, mas também significa que a presença de memória sensorial não prova recuperação deliberada de conteúdo.

### A3. Planejamento contextual decide modo, mas o mecanismo de avaliação e penalidade é externo
**Severidade:** média-alta.

Com planejamento contextual ligado, a rede escolhe `plan_mode` por saída extra. O executor cria/atualiza `IndividualPlanner`, mede novidade, informação produzida e repetição, e aplica penalidade quando o avaliador retorna `penalty_delta`.

A escolha do modo é neural, mas a definição de coerência, janela, evidência de informação e consequência de pontuação é regra externa. A auditoria não encontrou um mecanismo neural geral que possa questionar a métrica, propor uma hipótese alternativa ou escolher deliberadamente uma investigação controlada.

### A4. Interações e atualizações automáticas do mundo não são decisões equivalentes
**Severidade:** alta para diagnóstico causal.

No ciclo `step()`, o executor aplica a ação física, atualiza `ScenarioSystem`, física e `ObjectiveSystem`. Essas atualizações podem produzir eventos e efeitos sem uma saída neural universal de interação. Uma regra de cenário pode abrir uma porta ou executar efeito declarativo; isso não prova que o indivíduo decidiu conscientemente interagir com aquele objeto.

O contrato de ação física também não representa, por si só, selecionar alvo, examinar propriedades, usar ferramenta ou ativar mecanismo. Portanto, sucesso de um efeito automático não deve ser contado como habilidade de interação aprendida.

### A5. A ordem de decisão e ingestão é imposta pelo ciclo do executor
**Severidade:** média-alta para oportunidades de aprendizagem.

No modo de recebimento contínuo, mensagens são ingeridas antes da observação usada pela rede. Em seguida, a rede decide; a ação é aplicada; cenário, física e objetivos atualizam; eventos são registrados e pontuados. Essa ordem é determinística no caminho sequencial, mas o indivíduo não escolhe quando pausar a ação para investigar, solicitar observação adicional ou executar uma experiência de múltiplas etapas.

Isso pode ser adequado como contrato de simulação, mas não deve ser confundido com autonomia temporal ou investigativa.

## 3. Distinções necessárias

- **Ação neural:** saída física calculada pelo cérebro.
- **Decisão neural especializada:** saída adicional para uma escolha delimitada, como publicar ou selecionar modo de plano.
- **Política do executor:** regra externa que escolhe fonte, momento, contexto ou transformação.
- **Efeito automático do mundo:** consequência de cenário, física ou objetivos sem decisão neural de interação equivalente.
- **Uso de memória:** só pode ser afirmado quando existe vínculo entre conteúdo recuperado, decisão, ação e consequência; sinal agregado não basta.

## 4. Testes de regressão propostos

Nenhum teste abaixo foi executado.

1. Instrumentar cada decisão com ID correlacionando observação, trace, saídas, política externa, ação final e consequência.
2. Verificar que no serviço padrão a ação final é igual à ação neural quando replay está desativado.
3. Ativar replay deliberadamente e provar, por trace, quando e por qual registro a ação foi substituída.
4. Confirmar que nenhum sensor de memória executa ação ou altera pesos implicitamente.
5. Adicionar uma mecânica de teste desconhecida e verificar que não exige novo nome em allowlists do executor para ser percebida como experiência.
6. Distinguir efeito automático de cenário de interação intencional pelo indivíduo.
7. Verificar que abrir porta por regra declarativa não seja registrado como habilidade neural de abrir porta.
8. Testar se o indivíduo consegue selecionar entre observar, consultar memória, investigar e agir sem regra externa escolher a opção por ele.
9. Garantir que consultar memória possa ser recusado/adiado pelo cérebro e que a ausência de consulta não gere penalidade automática.
10. Testar planejamento com informação nova que não aproxime o objetivo e garantir que não seja penalizada como improdutiva.
11. Separar a decisão neural do modo de plano da avaliação externa de coerência e penalidade.
12. Verificar que o indivíduo possa revisar uma hipótese após consequência inesperada.
13. Testar ações que exigem selecionar alvo, ferramenta e affordance sem adicionar saída dedicada para cada tipo de objeto.
14. Garantir que a ingestão de mensagem não seja interpretada como atenção ou compreensão.
15. Medir se o conteúdo específico recuperado esteve disponível na observação/estado de trabalho daquela decisão.
16. Comparar ciclo padrão, ciclo com replay e ciclo com controlador externo, documentando as diferenças de autonomia.
17. Verificar que eventos produzidos por cenário, física e objetivos preservem a identidade do agente causador quando houver intenção, e não atribuam intenção quando não houver.
18. Garantir que pausa, observação adicional e investigação multi-etapas sejam representáveis sem depender de heurística escondida do executor.

## 5. Prioridade sugerida

1. Completar a trilha de decisão e causalidade por tick.
2. Separar explicitamente políticas externas de escolhas do cérebro.
3. Criar um contrato geral de atenção/consulta que permita ao indivíduo escolher o que examinar, sem forçar uso de memória.
4. Evoluir interação universal para selecionar alvo, affordance e ação, sem uma saída rígida por objeto.
5. Tornar investigação e experimentação multi-etapas representáveis.
6. Manter avaliação externa observável e contestável, sem confundi-la com aprendizagem neural.

## 6. Limites desta rodada

- Inspeção estática dos caminhos citados.
- Nenhum teste executado.
- Nenhum código de produção ou teste alterado.
- Nenhum CI, PR ou merge iniciado.
- `main` permanece intocada.
