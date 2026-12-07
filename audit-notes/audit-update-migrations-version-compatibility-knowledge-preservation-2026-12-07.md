# Auditoria de migrações, compatibilidade entre versões e preservação de conhecimento
**Data:** 2026-12-07  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Escopo:** inspeção estática dos migradores JSON, planejamento de atualização, snapshots individuais e migrações internas de bancos SQLite. Nenhum código de produção ou teste foi alterado. Nenhum teste foi executado.

## 1. Resumo executivo

O projeto já possui mecanismos reais de migração e atualização não destrutiva. Portanto, seria incorreto afirmar que não existe suporte a versões antigas. O problema arquitetural é que os mecanismos são distribuídos por formato e subsistema, com contratos diferentes de compatibilidade, cobertura e preservação semântica.

A migração de um arquivo pode ser considerada concluída sem que o sistema prove que o significado cognitivo dos dados antigos foi preservado. Em especial, snapshots antigos recebem defaults e bancos SQLite têm migrações próprias, fora do planejador de atualização de arquivos JSON.

## 2. Achados

### M1. O planejador e o migrador mantêm registros de formatos elegíveis em lugares separados
**Severidade:** média-alta.

`ProjectUpdatePlanner.plan()` identifica explicitamente `generation_checkpoint` v1 e `individual_snapshot` v1 como candidatos para v2. `migrate_document()` mantém outro conjunto de condições para executar exatamente essas migrações e aceitar v2.

A elegibilidade e a execução, portanto, não derivam de um único registro de migrações. Uma futura migração adicionada a apenas um dos dois lugares pode gerar falso bloqueio, falso candidato ou divergência entre o que o plano promete e o que o executor aceita.

**Limite:** não foi adicionada uma migração nova para provocar divergência em runtime.

### M2. A migração de snapshot individual preenche campos ausentes com defaults que podem inventar estado
**Severidade:** alta para fidelidade histórica.

Para `individual_snapshot` v1, `migrate_document()` preenche campos ausentes como tipo circular, dimensões visuais/colisor iguais a zero, velocidade de roda zero, saúde 3/3 e inventário vazio. O snapshot v2 também é aceito sem transformação adicional.

Esses defaults tornam o documento estruturalmente carregável, mas não distinguem:
- valor realmente observado e salvo;
- valor ausente porque o formato antigo não o representava;
- valor assumido pelo migrador.

Assim, um snapshot antigo pode reaparecer como se o indivíduo tivesse corpo circular, saúde cheia e inventário vazio, mesmo que o estado histórico real seja desconhecido. O formato não registra incerteza nem proveniência dos valores inferidos.

**Conclusão estática:** a migração preenche lacunas com valores concretos sem marcador de origem.  
**Limite:** não foi executado round-trip de snapshot legado para observar o efeito comportamental.

### M3. O hash introduzido na migração de checkpoint não é um contrato universal de integridade para todos os formatos
**Severidade:** alta para confiança na recuperação.

Na migração de checkpoint v1 para v2, o migrador define `schema_version=2` e acrescenta `payload_sha256`. Já a migração de snapshot individual v1 para v2 não acrescenta digest. Documentos v2 são aceitos pelo migrador por uma condição simples de versão.

Logo, a presença de `schema_version=2` não significa, por si só, que todos os documentos tenham o mesmo contrato de integridade. Também não há, no migrador inspecionado, validação universal de digest para todos os tipos antes de declarar o documento compatível.

**Limite:** esta constatação descreve o contrato do migrador; não afirma que todos os carregadores do projeto deixam de validar integridade por conta própria.

### M4. Migrações SQLite são locais aos subsistemas e não aparecem como candidatos no planejador geral
**Severidade:** média-alta para atualização completa.

O planejador de atualização percorre arquivos JSON em `checkpoints/` e `experiments/`, reconhecendo os dois tipos citados. Em paralelo, bancos têm inicializadores próprios: por exemplo, `WorldKnowledgeMemory` mantém `_SCHEMA_VERSION = 2`, migra v1 adicionando colunas e rejeita versões diferentes; outros repositórios mantêm suas próprias tabelas de metadados e rotinas de evolução.

Isso pode ser uma escolha válida de migração sob demanda, mas não existe no fluxo inspecionado um relatório unificado que diga quais bancos serão migrados, quais versões serão encontradas, quais migrações ocorrerão e quais formatos permanecerão incompatíveis. A atualização de um projeto não oferece, portanto, uma visão única de compatibilidade de todos os dados persistidos.

**Limite:** não foi feita atualização real de projeto nem inspeção exaustiva de cada banco SQLite; o achado é sobre a separação observada entre o planejador JSON e os inicializadores de subsistemas.

## 3. Contratos que precisam permanecer separados

- **Compatibilidade estrutural:** o documento pode ser decodificado e os campos obrigatórios existem.
- **Integridade:** o conteúdo corresponde ao digest declarado e à origem esperada.
- **Fidelidade semântica:** os valores mantêm o significado que tinham quando foram registrados.
- **Compatibilidade cognitiva:** sensores, ações, unidades, ordem de entradas e semântica permanecem compatíveis com o cérebro.
- **Proveniência:** cada valor informa se foi observado, herdado, migrado, inferido ou preenchido por default.
- **Compatibilidade experimental:** dados continuam vinculados ao experimento, fase, revisão e execução de origem.

Passar em um desses contratos não comprova os demais.

## 4. Testes de regressão propostos

Nenhum teste abaixo foi executado nesta auditoria.

1. Garantir que planejador e executor consultem o mesmo registro de migrações.
2. Adicionar uma migração de teste e confirmar que ela aparece no plano e é executável sem duplicar regras.
3. Migrar snapshot v1 com cada campo opcional ausente e exigir marcador explícito de valor legado desconhecido/default.
4. Garantir que um campo inferido nunca seja apresentado como estado histórico observado.
5. Migrar snapshot v1 e comparar estado que pode ser preservado exatamente com estado que precisa permanecer desconhecido.
6. Rejeitar ou sinalizar combinações incoerentes, como tipo circular com dimensões retangulares legadas.
7. Validar digest de checkpoint v2 antes de aceitar o documento; alterar um byte e exigir rejeição.
8. Definir e testar política equivalente de integridade para snapshot v2.
9. Garantir que schema desconhecido futuro seja preservado em backup e bloqueado para execução, sem downgrade silencioso.
10. Fazer inventário de todos os bancos SQLite e versões, gerando plano de migração unificado.
11. Migrar cada banco da versão N para N+1 e verificar dados, índices, constraints e transações.
12. Simular falha no meio de uma migração SQLite e garantir rollback integral ou retomada idempotente.
13. Verificar que backup anterior à migração permanece restaurável e byte a byte inalterado.
14. Confirmar que migração não cruza dados de experimentos e preserva namespace/proveniência.
15. Testar migração de memória com evidências contraditórias, confiança, autoria e referências herdadas sem transformar hipótese em fato.
16. Fazer comparação cognitiva antes/depois: hash de sensores, ordem, dimensões, unidades, parâmetros e semântica.
17. Exigir relatório que classifique cada campo como preservado, transformado, inferido, descartado ou desconhecido.
18. Testar cadeia de migrações de múltiplas versões, incluindo salto de versão e formato sem caminho de migração.
19. Verificar que migração repetida seja idempotente e não duplique evidências, registros ou referências.
20. Confirmar que o carregador recuse estado migrado estruturalmente válido, mas cognitivamente incompatível, até haver migração/declaração explícita.

## 5. Prioridade sugerida

1. Criar registro único e declarativo de migrações por tipo/formato.
2. Tornar explícitos os defaults e a incerteza introduzidos em dados legados.
3. Unificar o inventário e o relatório de compatibilidade dos arquivos e bancos.
4. Definir contrato comum de integridade e proveniência, sem confundir hash com autenticidade.
5. Vincular migração estrutural à validação semântica do contrato sensorial/cognitivo.
6. Só depois automatizar migrações em lote, sempre preservando backup e origem.

## 6. Limites desta rodada

- Inspeção estática somente.
- Nenhum teste executado.
- Nenhum código de produção ou teste alterado.
- Nenhum CI, PR ou merge iniciado.
- `main` não foi alterada.
