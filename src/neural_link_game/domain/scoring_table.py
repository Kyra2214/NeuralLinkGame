"""Tabela oficial de pontuação de descobertas (Fase B, 2026-12-09).

Fonte normativa: missão pós-forense 12×12, Fase B, e
``docs/forense-12x12/fase-B-pontuacao-selecao.md``. Os valores abaixo são
os ÚNICOS valores oficiais de recompensa por descoberta — nenhum outro
valor pode ser inventado por produtores de descoberta, claims ou score.

Regras que a tabela impõe (numeradas como na missão):

1. Descoberta global legítima é pontuada uma única vez (deduplicação por
   identidade do registro — ver ``memory/collective_memory.py``).
2. Consultar descoberta já compartilhada não gera pontos.
3. Conhecimento compartilhado não é transferência automática de pontuação.
4. Tentativa ≠ competência comprovada (ver ``memory/learning_memory.py``:
   habilidade só é validada após ``VALIDATION_SUCCESSES`` sucessos).
5. Descobrir mecanismo ≠ aprender a utilizá-lo.
6. Descobrir inimigo ≠ descobrir como derrotá-lo.
7. Encontrar B ≠ concluir a missão.
8. +100 só após conclusão efetiva do evento final.
9. Concluir = entrar efetivamente em B (satisfazer o objetivo final),
   não aproximar-se.
10. Não inventar novos valores.

Mapeamento tipo → valor (``discovery_id`` usa o prefixo como tipo):

- ``spatial-cell`` — descobrir áreas: +1.
- ``door-opened`` / ``entity-activated`` — descobrir mecanismos: +2.
- ``enemy-found`` — descobrir inimigos: +2 (sem produtor nesta fase).
- ``enemy-defeated`` — descobrir como derrotar um inimigo: +10
  (sem produtor nesta fase).
- ``item-collected`` — descobrir itens: +2.
- ``item-used`` — descobrir como usar um item: +3 (sem produtor nesta
  fase; "descobrir mecanismo ≠ aprender a utilizá-lo", regra 5).
- ``final-point-found`` — achar o ponto final B (B_FOUND): +50.
  A descoberta é o FATO de ter encontrado B, sem coordenadas em
  nenhuma parte (id, evidência ou bus): o token ``"goal"`` é segredo
  de missão em ``memory/access_policy.py``, por isso o id usa
  ``final-point-found`` e não ``goal-found``.
- ``phase-solution`` — descobrir como passar/concluir o final
  (B_ENTERED): +100. É o evento de conclusão efetiva (fase vencida).

Sem valor oficial (``reward_for_discovery`` devolve ``None`` — nenhum
claim é criado, nenhuma recompensa arbitrária é atribuída):

- ``objective-completion`` — a conclusão de um objetivo intermediário
  já é paga pela descoberta do feito que a produziu (item coletado +2,
  porta aberta +2, solução da fase +100); pagar de novo seria pontuar
  o mesmo feito duas vezes, contra a regra 1.
- Qualquer tipo futuro sem entrada nesta tabela: a arquitetura permite
  novos tipos de descoberta, mas eles só passam a pontuar quando um
  valor oficial for definido aqui — nunca por padrão implícito.

A tabela é a ÚNICA fonte dos valores de claim (memória coletiva) e do
``ScoreTracker.consume`` para eventos ``discovery.new`` com tipo
reconhecido. ``ScorePolicy.new_discovery`` permanece como fallback
legado para eventos sem tipo reconhecível — nunca como valor oficial.
"""

from __future__ import annotations

# Tipo de descoberta (prefixo do discovery_id) → pontos oficiais.
OFFICIAL_DISCOVERY_REWARDS: dict[str, int] = {
    "spatial-cell": 1,
    "door-opened": 2,
    "entity-activated": 2,
    "enemy-found": 2,
    "enemy-defeated": 10,
    "item-collected": 2,
    "item-used": 3,
    # trap-found (compartilhamento 2026-12-10): descobrir uma armadilha
    # vale +2 para o PRIMEIRO descobridor, como enemy-found/item-collected;
    # os demais ganham a informação (a localização), não pontos.
    "trap-found": 2,
    "final-point-found": 50,
    "phase-solution": 100,
}

# Tipos da tabela que ainda não têm produtor de descoberta nesta fase.
# O valor existe (é oficial), mas nenhuma descoberta desse tipo é emitida.
TYPES_WITHOUT_PRODUCER: frozenset[str] = frozenset({
    "enemy-found",
    "enemy-defeated",
    "item-used",
})


def discovery_kind(discovery_id: str) -> str:
    """Tipo de uma descoberta: o prefixo do ``discovery_id`` antes de ``:``."""
    if not isinstance(discovery_id, str) or not discovery_id.strip():
        raise ValueError("discovery_id não pode ser vazio.")
    return discovery_id.partition(":")[0]


def reward_for_discovery(discovery_id: str) -> int | None:
    """Pontos oficiais do tipo de descoberta, ou ``None`` sem valor oficial.

    ``None`` significa "sem recompensa": o feito pode ser registrado como
    conhecimento, mas nenhum claim é criado e nenhum ponto é atribuído —
    a regra 10 proíbe inventar um valor para cobrir o tipo.
    """
    return OFFICIAL_DISCOVERY_REWARDS.get(discovery_kind(discovery_id))
