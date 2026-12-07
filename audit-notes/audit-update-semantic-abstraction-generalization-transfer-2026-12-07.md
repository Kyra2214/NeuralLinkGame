# Auditoria de abstração semântica, generalização e transferência de conhecimento
**Data:** 2026-12-07  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Base inspecionada:** `fac9c2dcaa72cc2e9597c50aceb79f50aae71191`  
**Escopo:** inspeção estática de memória semântica, memória de habilidades, herança e mecanismos de transferência. Nenhum teste foi executado.

## 1. Resumo executivo

O projeto já possui estruturas que representam relações semânticas e padrões contexto-ação. Há uma preocupação explícita em não transformar uma experiência isolada em regra universal: a interpretação de ferramenta/material tenta limitar a relação `can_destroy` a evidências de destruição bem-sucedida.

Mas a abstração ainda é estreita. A memória de habilidades consulta um hash exato de observação quantizada e ação; a memória semântica consulta relações por igualdade exata de sujeito, relação e objeto. Isso permite recuperar evidência conhecida, mas não demonstra capacidade de inferir que um objeto novo compartilha propriedades relevantes com outro objeto já conhecido.

A herança também apresenta uma lacuna: relações semânticas herdadas contribuem para sinais agregados, mas `query_relation()` consulta somente o banco local. Assim, a rede pode receber um resumo numérico da herança sem conseguir recuperar a evidência específica herdada pela consulta semântica.

## 2. Achados

### G1. Memória de habilidades é indexada por contexto exato, não por conceito abstrato
**Severidade:** alta.

`LearningMemoryRepository._signature()` arredonda cada valor sensorial para uma casa decimal e calcula SHA-256. A consulta exige igualdade exata de `context_hash` e retorna ações validadas para esse contexto. A chave da habilidade também inclui a ação arredondada para duas casas.

Isso é uma tabela de padrões contexto-ação, não um modelo de conceito. Não há similaridade semântica, invariantes, atributos de objeto ou regras que permitam transferir uma ação para uma situação diferente.

### G2. Relações semânticas preservam escopo, mas consultam por igualdade literal
**Severidade:** alta.

`SemanticKnowledgeMemory.interpret()` normaliza mensagens em relações como `used_on`, `can_destroy`, `has_property` e `classified_as`. `query_relation()` filtra por igualdade exata de `subject`, `relation` e, quando fornecido, `object`.

A hipótese `hypothesize_tool_material(tool, material)` consulta exatamente o par informado. Se uma ferramenta destruiu madeira, não existe nessa consulta uma inferência para outro material, mesmo que o indivíduo tenha aprendido atributos relevantes em comum. A contenção contra generalização indevida é positiva, mas ainda não existe mecanismo equivalente para generalização justificada.

### G3. Interpretação de destruição depende de tokens textuais no efeito
**Severidade:** média-alta.

A interpretação de `interaction-result` cria `can_destroy` quando o resultado indica sucesso/destruição e o texto de efeito contém tokens como `destroy`, `smash` ou `break`. Isso é uma heurística lexical, não uma interpretação geral de transição de estado. Sinônimos, idiomas, descrições estruturadas ou novos tipos de efeito podem não ser classificados; um texto contendo o token também não prova causalidade por si só.

### G4. Confiança 1.0 pode nascer de uma única mensagem
**Severidade:** alta para confiabilidade epistêmica.

Na interpretação semântica, a confiança recebe 0.5 para resultados parciais/incertos e 1.0 nos demais casos. Não há exigência local de múltiplas fontes independentes, repetição ou experimento controlado antes de atribuir 1.0. A contagem e proveniência de evidência são preservadas, mas o campo de confiança pode ser lido incorretamente como certeza corroborada.

### G5. Evidência semântica herdada não é recuperável por query_relation
**Severidade:** alta para continuidade entre gerações.

O construtor separa registros herdados de tipo `semantic-relation` em `_inherited_relations`. `features()` agrega suas contagens e confiança aos quatro sinais numéricos. Porém, `query_relation()` consulta somente SQLite local; não combina `_inherited_relations` com as linhas locais.

Logo, herdar uma relação pode aumentar os indicadores agregados sem tornar a relação específica recuperável pela interface de consulta. O descendente não tem necessariamente acesso ao conteúdo semântico que originou o sinal.

### G6. Transferência de habilidades verifica compatibilidade superficial de schema
**Severidade:** alta.

A auditoria anterior de `SkillTransferRegistry.evaluate()` encontrou validação por igualdade de `action_schema` e igualdade/prefixo de nomes de sensores. Não verifica semântica e versão de cada dimensão, unidade, normalização, parâmetros, faixas, política de acesso ou equivalência efetiva do comportamento.

Compatibilidade nominal não prova que a mesma habilidade tenha o mesmo significado ou seja útil no corpo/ambiente de destino.

### G7. Evidência de transferência não prova que a habilidade foi usada
**Severidade:** alta para avaliação científica.

O rastreador de transferência considera demonstração na origem e conclusão do objetivo no destino. Isso não demonstra que o indivíduo recuperou, aceitou ou executou a habilidade transferida; pode ter concluído por exploração independente, sorte, regra automática ou outro mecanismo.

### G8. Conhecimento, generalização e seleção evolutiva podem ser confundidos
**Severidade:** alta.

Uma geração melhor pode refletir seleção de indivíduos que já tinham vantagem, mutação, herança de memória ou acaso. Uma habilidade recuperada pode ser memorização de contexto. Concluir um objetivo diferente pode indicar transferência, mas não identifica qual conhecimento foi aplicado. Os indicadores precisam separar retenção, abstração, transferência, plasticidade individual e seleção.

## 3. Contrato necessário para generalização segura

- **Observação:** preservar dados concretos e a origem.
- **Atributo:** representar propriedades observáveis com tipo, unidade, método de obtenção e incerteza.
- **Conceito:** agrupar entidades por propriedades verificadas, não apenas por rótulo.
- **Relação:** registrar sujeito, predicado, objeto, condições e escopo.
- **Hipótese:** propor uma regra transferível sem promovê-la automaticamente a fato.
- **Predição:** registrar o resultado esperado antes da intervenção.
- **Teste:** variar um fator relevante e preservar controle/contexto.
- **Resultado:** registrar estado anterior/posterior, consequência e observabilidade.
- **Revisão:** confirmar, restringir, refutar ou manter hipótese em aberto.
- **Transferência:** testar em entidade/contexto novo e registrar se a habilidade foi realmente consultada e usada.
- **Proveniência:** manter fontes, episódios, indivíduos, gerações, transformações e versões de interpretação.

Generalizar não é copiar uma regra para qualquer objeto. É reconhecer semelhanças relevantes, declarar limites e procurar contraexemplos.

## 4. Testes de regressão propostos

Nenhum teste abaixo foi executado.

1. Reproduzir uma relação semântica local e confirmar consulta exata por sujeito/relação/objeto.
2. Herdar uma relação semântica e confirmar que a consulta específica a recupera, não apenas os agregados.
3. Misturar evidência local e herdada sem duplicar a mesma evidência ou inflar contagens.
4. Confirmar que hash de contexto idêntico recupera habilidade e contexto diferente não é confundido sem regra explícita.
5. Testar pequenas mudanças de observação em torno dos limites de quantização e documentar descontinuidades.
6. Verificar que duas entidades com nomes diferentes, mas atributos equivalentes verificados, podem ser comparadas sem apagar identidade.
7. Verificar que entidades com mesmo rótulo e propriedades incompatíveis não recebem a mesma regra.
8. Exigir escopo/condições para uma hipótese transferível.
9. Confirmar que uma única mensagem não equivale a corroboracão independente.
10. Distinguir confiança da interpretação, frequência de evidência e independência das fontes.
11. Testar sinônimos e efeitos estruturados sem depender exclusivamente de tokens textuais em inglês.
12. Registrar predição antes do teste e comparar com o resultado real.
13. Confirmar que falha em material diferente restringe/refuta hipótese sem apagar evidência original.
14. Testar transferência para objeto novo com IDs e nomes diferentes, mas propriedades relevantes equivalentes.
15. Confirmar que o relatório de transferência identifica recuperação e uso efetivo da habilidade.
16. Criar destino onde o objetivo é concluído por automação/regras e garantir que não seja contado como uso da habilidade.
17. Comparar aprendizagem individual, herança, mutação e seleção com controles separados.
18. Verificar que uma hipótese herdada preserva proveniência e pode ser revisada pelo descendente.
19. Testar versão incompatível de sensores com nomes iguais e dimensões semanticamente diferentes.
20. Medir generalização em vários contextos novos, incluindo contraexemplos, com incerteza e tamanho de amostra.

## 5. Prioridade sugerida

1. Corrigir a recuperabilidade de relações semânticas herdadas.
2. Definir representação de atributos e conceitos com semântica versionada, sem listas fechadas de classes de objetos.
3. Separar evidência, hipótese, confiança, corroboracão e conclusão.
4. Implementar ciclo de predição/intervenção/resultado/revisão.
5. Fortalecer compatibilidade de transferência com semântica completa dos sensores e ações.
6. Instrumentar uso efetivo de memória/habilidade na decisão e consequência.
7. Avaliar transferência em cenários novos, com controles contra automação, sorte e seleção.

## 6. Limites desta rodada

- Inspeção estática direta de `memory/semantic_knowledge.py` e `memory/learning_memory.py`, complementada por achados anteriores sobre `SkillTransferRegistry`, `TransferTracker` e `OverfittingDetector`.
- Os arquivos exatos de alguns componentes de avaliação/transferência não foram localizados nesta rodada; os achados correspondentes permanecem explicitamente vinculados à auditoria estática anterior.
- Nenhum teste executado.
- Nenhum código de produção ou teste alterado.
- Nenhum CI, PR ou merge iniciado.
- `main` permanece intocada.
