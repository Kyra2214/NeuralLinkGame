# Auditoria de experimentação autônoma, curiosidade e aprendizagem causal
**Data:** 2026-12-07  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Base inspecionada:** `0f2b71cc7dc52ceb581535d56939ffebb53c17eb`  
**Escopo:** novidade, memória de resultados, execução A→B, arquivo comportamental, currículo e testes relacionados. Inspeção estática; nenhum teste executado.

## 1. Resumo executivo

Existe um mecanismo de curiosidade por novidade de observações/transições, com persistência e redução do sinal em revisitas. Ele é conectado ao executor A→B, mas não constitui um ciclo de experimentação científica do indivíduo. Não foram encontrados, no caminho neural padrão, objetos gerais para hipótese, previsão anterior à ação, intervenção controlada, comparação de resultado e revisão causal.

Há também um risco de viés na novidade coletiva: o arquivo compartilhado é atualizado sequencialmente enquanto os indivíduos são processados. Se vários indivíduos experimentam a mesma transição na mesma rodada, o primeiro pode receber o sinal de novidade mais alto e os seguintes recebem sinal menor por causa da ordem de iteração, não por diferença na qualidade de sua própria investigação.

## 2. Achados

### E1. Curiosidade mede novidade estatística, não valor explicativo
**Severidade:** alta.

`CuriosityArchive` calcula assinaturas quantizadas de observação, ação e próxima observação. A novidade diminui com a contagem de visitas. O arquivo não representa o que foi descoberto, qual hipótese foi testada, se a transição foi útil ou se a informação explica uma propriedade do mundo.

Uma transição nova pode ser aleatória, inútil ou prejudicial. Novidade não é sinônimo de aprendizagem.

### E2. O sinal chamado intrinsic_reward não atualiza o cérebro como recompensa de aprendizagem
**Severidade:** alta.

No executor A→B, o sinal é acumulado em `curiosity_scores`, usado como critério secundário na ordenação de candidatos Alfa e incluído no `BehaviorArchive`. Não é adicionado ao `ScoreTracker` como recompensa de ação, nem há atualização de pesos neurais no caminho de decisão. O nome do campo não deve ser interpretado como prova de aprendizagem intrínseca do cérebro.

### E3. Arquivo global cria dependência da ordem de processamento
**Severidade:** alta.

Uma única instância de `CuriosityArchive` é compartilhada pela população. O laço percorre os episódios sequencialmente e chama `observe_transition()` imediatamente após cada passo. A primeira ocorrência de uma assinatura é registrada antes da próxima vida ser avaliada. Indivíduos posteriores que viverem transição equivalente na mesma rodada podem receber novidade menor.

A avaliação de novidade deveria ser independente da ordem, por exemplo calculando o conjunto da rodada contra um snapshot comum e consolidando as contagens em lote depois de avaliar todos.

### E4. A curiosidade não é uma escolha neural explícita
**Severidade:** média-alta.

O indivíduo não escolhe entre observar, explorar, repetir para confirmar, variar uma condição ou testar uma hipótese. A novidade é calculada externamente depois da ação. A rede não recebe uma interface geral para propor experiências ou escolher qual incerteza reduzir.

### E5. Memória contexto-ação valida padrões, mas não explica causalidade
**Severidade:** alta.

`LearningMemoryRepository` agrega evidência para uma assinatura de observação e ação. Três sucessos e mais sucessos que falhas podem validar um padrão; três falhas podem refutá-lo. Isso é útil como memória empírica, mas não prova que a ação causou o resultado, não isola variáveis e não identifica condições necessárias/suficientes.

### E6. Memória semântica agrega recompensa por contexto, não hipóteses experimentais
**Severidade:** alta.

`SemanticMemory` agrupa observações quantizadas e estatísticas de recompensa. Preserva evidência de contexto/resultado, mas não armazena previsão anterior, variável manipulada, grupo de controle, resultado esperado, resultado observado ou revisão explícita de uma hipótese.

### E7. Currículo e geradores de fases são experimentos do treinador, não experiências escolhidas pelo indivíduo
**Severidade:** média-alta.

O currículo pode gerar variações de fase, rotas alternativas, mapas inéditos e ajustar dificuldade por taxa de sucesso. Isso permite experimentação externa reproduzível, mas não demonstra que o indivíduo formulou a pergunta, escolheu a intervenção ou entendeu o resultado.

### E8. A avaliação pode confundir descoberta, desempenho e causalidade
**Severidade:** alta.

Uma nova assinatura, uma recompensa positiva, conclusão de objetivo ou descendente com desempenho superior são evidências de naturezas diferentes. Nenhuma delas, isoladamente, prova que o indivíduo descobriu uma regra causal. Os resultados devem distinguir exploração, retenção, generalização, uso de hipótese e causalidade demonstrada.

### E9. Limite do arquivo pode zerar novidade de estados novos
**Severidade:** média.

Quando `max_signatures` é atingido, assinaturas novas deixam de ser registradas e recebem novidade zero. O comportamento é explícito e testado, mas o sistema não emite uma evidência de saturação para o agente/experimento nem oferece política de compactação/evicção com preservação de proveniência. Um experimento longo pode deixar de reconhecer novidade sem que isso signifique que o mundo deixou de oferecer informação nova.

## 3. Ciclo de experimentação necessário

1. **Pergunta:** o indivíduo identifica uma incerteza relevante.
2. **Hipótese:** registra uma explicação provisória com escopo e evidência.
3. **Predição:** declara antes da ação o que espera observar.
4. **Intervenção:** escolhe uma ação/variação que pode discriminar hipóteses.
5. **Observação:** registra estado anterior, ação efetivamente executada e estado posterior.
6. **Atribuição:** separa efeito da ação, eventos simultâneos, regras automáticas e fatores externos.
7. **Comparação:** compara predição, resultado e alternativas/controle.
8. **Revisão:** confirma, restringe, refuta ou mantém a hipótese em aberto.
9. **Retenção:** armazena conclusão com proveniência, confiança e validade contextual.
10. **Transferência:** testa em objeto/contexto novo e procura contraexemplos.

O indivíduo deve poder escolher não experimentar, adiar, repetir para confirmar ou ignorar uma hipótese. O executor não deve fabricar uma intenção experimental que a rede não declarou.

## 4. Testes de regressão propostos

Nenhum teste abaixo foi executado.

1. Avaliar indivíduos na mesma rodada contra o mesmo snapshot de novidade e confirmar invariância à ordem.
2. Reordenar a população e confirmar que scores individuais de curiosidade permanecem iguais.
3. Verificar que curiosidade não é confundida com recompensa extrínseca nem com atualização de pesos.
4. Demonstrar que uma transição nova mas prejudicial não é automaticamente tratada como conhecimento útil.
5. Exigir registro de hipótese e previsão antes da intervenção.
6. Registrar variável manipulada, fatores constantes e fatores externos.
7. Comparar resultado observado com previsão e preservar discrepância.
8. Distinguir evento produzido por ação individual de regra automática do cenário.
9. Testar repetição de experimento para confirmação sem penalização por repetição útil.
10. Testar variação de uma variável mantendo as demais constantes.
11. Refutar hipótese com contraexemplo sem apagar evidência anterior.
12. Restringir hipótese a condições/material/contexto quando a transferência falha.
13. Distinguir correlação contexto-ação de relação causal demonstrada.
14. Verificar se o indivíduo consultou e usou hipótese antes da ação.
15. Medir utilidade informacional separada de novidade estatística.
16. Sinalizar saturação do arquivo de curiosidade e preservar contagens/proveniência.
17. Testar reinício e recuperação do arquivo de curiosidade com integridade.
18. Comparar curiosidade individual, coletiva e herdada sem mistura de identidades.
19. Validar que a seleção por curiosidade não supera silenciosamente o score primário ou regras de missão.
20. Avaliar experimentação com controle aleatório, controle sem intervenção e múltiplas seeds.

## 5. Prioridade sugerida

1. Eliminar viés de ordem no arquivo coletivo de novidade.
2. Separar novidade, utilidade informacional, recompensa e causalidade.
3. Criar o contrato de hipótese/predição/intervenção/resultado/revisão.
4. Integrar a decisão experimental ao ciclo neural sem automatizar a intenção pelo executor.
5. Fortalecer atribuição causal e controle de fatores externos.
6. Validar retenção e transferência de hipóteses em contextos novos.
7. Expor saturação e qualidade dos arquivos de curiosidade.

## 6. Limites desta rodada

- Inspecionados diretamente: `evolution/curiosity.py`, `memory/semantic_memory.py`, `memory/learning_memory.py`, `examples/run_a_to_b_population.py`, `curriculum/orchestrator.py`, `curriculum/progression.py`, `curriculum/novel.py`, `curriculum/generalization.py`, `curriculum/assessment.py` e testes de curiosidade, memória de habilidades e repetição.
- Achado de viés de ordem é inferência estática do laço sequencial e do arquivo compartilhado; não foi reproduzido por execução.
- Nenhum teste executado.
- Nenhum código de produção ou teste alterado.
- Nenhum CI, PR ou merge iniciado.
- `main` permanece intocada.
