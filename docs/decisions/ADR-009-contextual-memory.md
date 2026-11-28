# ADR-009: memória episódica e memória coletiva contextual

**Estado:** aceita para a primeira implementação, com integração do agente ainda em evolução.  
**Data:** 2026-11-28

## Contexto

Uma descoberta útil precisa sobreviver ao fim do episódio e à eliminação de seu autor. Ao mesmo tempo, uma informação válida em uma fase ou região não pode ser aplicada cegamente em outra. O sistema também precisa distinguir a trajetória de um indivíduo do conhecimento que pode ser compartilhado.

## Decisões

1. A memória episódica individual e a memória coletiva são armazenamentos separados.
2. Ambas usam SQLite da biblioteca padrão, sem dependência de serviço externo.
3. A memória episódica preserva experiências, eventos, métricas, snapshots e identidade de episódio/indivíduo/geração.
4. A memória coletiva armazena descobertas e evidências; não compartilha pesos ou parâmetros neurais.
5. A identidade contextual de uma descoberta combina fase, revisão, contexto explícito e ID semântico.
6. Contexto é obrigatório para registrar/consultar conhecimento coletivo.
7. Descobertas validadas exigem estado, ação e consequência não vazios. O produtor/revisor declara a validade; o banco não infere segurança a partir de colisões.
8. Estados candidate, validated, refuted e disputed são preservados com histórico. Refutações não apagam evidências anteriores.
9. Somente descobertas validated são retornadas à consulta destinada ao agente.
10. A memória coletiva é compartilhada imediatamente dentro da geração. Conclusões de objetivos e da fase são os primeiros produtores automáticos de descoberta; outros produtores precisam declarar semântica e contexto.
11. Uma política de replay exato pode reutilizar uma ação coletiva validada quando o vetor sensorial coincide no contexto consultado. Se houver ações conflitantes dentro do limite de distância configurado, o cérebro neural permanece como fallback. O replay não modifica pesos nem topologia.
12. O resolvedor padrão combina fase, revisão e assinatura dos estados dos objetivos antes da ação; o mesmo contexto pré-ação é usado ao registrar a consequência. Contextos mais específicos podem ser fornecidos por callback.
13. A memória episódica pode reproduzir transições do próprio indivíduo somente quando vierem de episódio bem-sucedido, com recompensa não negativa e contexto pré-ação idêntico. Episódios malsucedidos são preservados, mas não alimentam replay.
14. A memória coletiva validada tem prioridade; a memória episódica é consultada quando não há registros coletivos naquele contexto.
15. A pontuação +2 é aplicada quando o episódio reporta uma descoberta já validada e ela é a primeira ocorrência contextual. Duplicatas recebem 0. A promoção tardia de candidato cria uma reivindicação idempotente atribuída à primeira evidência; o coordenador a aplica antes da avaliação/seleção quando ainda está na geração. Após a seleção, o histórico pode ser ajustado, mas a seleção passada não é refeita.

## Consequências

- Descobertas persistem independentemente do score, morte ou seleção do autor.
- Evidências permitem rastrear origem e contexto, além de comparar confirmações e refutações.
- A separação evita confundir memória de trajetória com conhecimento generalizável.
- O replay coletivo exato e o replay episódico de transições bem-sucedidas estão integrados na fronteira de decisão do episódio. Generalização para estados próximos permanece pendente.
- SQLite facilita execução local e exportação portátil, mas backup, migração e recuperação robusta pertencem às fases posteriores.

## Revisão

Revisar após ligar produtores de descoberta adicionais, definir recompensa tardia e integrar consultas ao comportamento do agente. Resultados negativos e refutações devem permanecer no histórico.
