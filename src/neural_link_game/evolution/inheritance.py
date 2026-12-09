"""Herança de conhecimento validado entre gerações (Fase D, pós-forense 12×12).

Causa raiz (módulo 02 da forense): só os pesos do cérebro atravessavam
gerações; mapa, memória, trajetória e histórico eram zerados no nascimento
e nenhum elo levava o conhecimento registrado à decisão do descendente.
A Fase C ligou o canal conhecimento→decisão *dentro* da vida (sensor de
mapa individual + ``LearnedSkillSensor`` + estagnação); esta fase liga a
cadeia *entre* vidas, usando os mecanismos de herança já existentes:

- ``PopulationFactory`` / ``PopulationBreeder.breed`` /
  ``breed_replacement`` (o filho nasce aqui — é aqui que a herança entra);
- ``episode.inherited_knowledge`` + ``spatial_map_knowledge`` (o mapa
  herdado semeia o ``IndividualSpatialMap`` na primeira observação, com
  origem ``"memory"`` — nunca ``"own"``);
- ``LearningMemoryRepository`` com ``inherited_records`` (habilidades
  validadas herdadas chegam ao ``LearnedSkillSensor`` como contexto).

O QUE É TRANSMITIDO (só conhecimento validado, com proveniência):

- mapa espacial conhecido: células visitadas pelo ancestral + células
  que ele próprio herdou (a cadeia acumula — o neto recebe o que o avô
  sabia, com o ``original_source_id`` de quem primeiro conheceu a célula);
- habilidades validadas: padrões (contexto → ação) com 3+ sucessos,
  como contexto do sensor — nunca como sequência de movimentos nem como
  decisão substituída (o cérebro continua decidindo; ``last_memory_
  decision`` continua ``None``);
- habilidades refutadas: evidência negativa semeada no banco do filho
  (o sensor nunca as sugere; o filho precisa superar o saldo herdado
  para validar a mesma estratégia);
- competências comprovadas: só via habilidades validadas acima — o
  contador de competência (Fase B) continua medindo só a experiência
  própria (habilidades herdadas não entram em ``validated_skill_count``).

O QUE NÃO É TRANSMITIDO (herança de conhecimento ≠ herança de resultados):

- pontuação acumulada (o ``ScoreTracker`` do filho nasce zerado);
- rota pronta até B, sequência fixa de movimentos, solução automática;
- recompensas já recebidas pelo ancestral (claims pertencem ao primeiro
  descobridor — Fase B — e caducam com ele);
- trajetória e histórico bruto (o filho só recebe o ``"born"`` com o
  resumo da herança).

REVISÃO DE SEGREDO (antes de transmitir qualquer mapa):

- o mapa do ancestral nunca contém células secretas de objetivo
  (``_record_spatial_visit`` não as registra — módulo 04);
- aqui elas são filtradas DE NOVO contra ``_secret_cells()`` do pai
  (defesa em profundidade; o contador de excluídas vai para o resumo);
- ``spatial_map_knowledge`` filtra uma terceira vez na leitura (módulo
  04/11), por isso nem um registro antigo/importado com a célula de B
  semeia o mapa do filho;
- habilidades validadas carregam só ``context_hash`` (sha256 de sensores
  em [-1, 1]) + ação em [-1, 1]: nenhuma coordenada de mundo viaja na
  herança, e nenhuma célula de objetivo (B, chave, porta) é transmitida
  como posição — a semântica de chave/porta/teleporte é Fase E e fica
  fora desta fase.

ARQUITETURA 2+X: nenhum banco novo. A herança viaja nos artefatos da
própria vida do pai (mapa individual + repositório de aprendizagem) para
os artefatos da vida do filho, no ``breed`` — o mesmo lugar onde os pesos
já viajavam. A memória coletiva continua sendo o acervo durável por
experimento (``CollectiveMemory`` com ``experiment_id`` obrigatório e
recusa de reabertura com outro experimento — módulo 36): as descobertas
validadas ficam lá, isoladas por experimento e recuperáveis pelo
descendente via ``query_for_agent``; a herança de linhagem é o canal que
as traz para a decisão, sem transformar a memória coletiva num
compartilhamento global (Fase E).
"""
from __future__ import annotations

import hashlib
from typing import Any

from neural_link_game.engine.episode import _extract_cell_coordinates
from neural_link_game.memory.population_memory import InheritedKnowledge


def _map_record(
    *, knowledge_key: str, cell: tuple[int, int], map_id: str,
    original_source_id: str,
) -> InheritedKnowledge:
    x, y = cell
    return InheritedKnowledge(
        record_id="inherited-" + hashlib.sha256(
            f"{original_source_id}\0{knowledge_key}".encode("utf-8")
        ).hexdigest()[:24],
        knowledge_key=knowledge_key,
        kind="spatial-cell",
        payload={
            "map_id": map_id,
            "layer_id": "default",
            "block_id": f"{x}:{y}",
            "cell": {"x": x, "y": y},
        },
        original_source_id=original_source_id,
        evidence=(),
    )


def build_inherited_map_records(parent_episode: Any, *, parent_id: str) -> tuple[dict[str, Any], tuple[InheritedKnowledge, ...]]:
    """Registros de mapa herdáveis do ancestral (Fase D).

    Fontes, nesta ordem (a primeira fonte vence por chave — é a origem
    da primeira vez que a célula passou a ser conhecida, como
    ``IndividualSpatialMap.origin``):

    1. registros ``spatial-cell`` que o próprio pai herdou (a cadeia
       acumula: o neto recebe o que o avô sabia, com o
       ``original_source_id`` original);
    2. células visitadas pelo pai nesta vida (``visited_cell_set`` —
       só visitas próprias; o mapa do pai nunca registra células
       secretas, e aqui elas são filtradas de novo).

    Devolve ``(resumo, registros)``; o resumo conta células herdadas,
    de cada fonte, e secretas excluídas. Células secretas de objetivo
    (B, chave, porta — ``_secret_cells()``) nunca entram, mesmo que um
    registro antigo as traga.
    """
    map_id = getattr(
        parent_episode, "spatial_map_id",
        f"{parent_episode.phase.phase_id}:revision:{parent_episode.phase.revision}",
    )
    secret = set(getattr(parent_episode, "_secret_cells")())
    records: dict[str, InheritedKnowledge] = {}
    carried_forward = 0
    from_parent_visits = 0
    secret_excluded = 0
    for inherited in getattr(parent_episode, "inherited_knowledge", ()):
        if getattr(inherited, "kind", None) != "spatial-cell":
            continue
        key = str(inherited.knowledge_key)
        cells = _extract_cell_coordinates(inherited.payload) | _extract_cell_coordinates(key)
        if any(cell in secret for cell in cells):
            # Um registro é uma célula; qualquer coordenada secreta nele
            # exclui o registro inteiro (a visão espacial filtra de novo
            # na leitura — módulo 04/11 — mas o registro nem viaja).
            secret_excluded += 1
            continue
        if key in records:
            continue
        records[key] = InheritedKnowledge(
            record_id=str(inherited.record_id),
            knowledge_key=key,
            kind="spatial-cell",
            payload=dict(inherited.payload),
            original_source_id=str(inherited.original_source_id),
            evidence=getattr(inherited, "evidence", ()),
        )
        carried_forward += 1
    parent_map = parent_episode.individual_map
    for cell in sorted(parent_map.visited_cell_set()):
        if cell in secret:
            secret_excluded += 1
            continue
        key = f"spatial-cell:{map_id}:default:{cell[0]}:{cell[1]}"
        if key in records:
            continue
        records[key] = _map_record(
            knowledge_key=key, cell=cell, map_id=map_id,
            original_source_id=parent_id,
        )
        from_parent_visits += 1
    summary = {
        "map_cells": len(records),
        "map_cells_carried_forward": carried_forward,
        "map_cells_from_parent_visits": from_parent_visits,
        "secret_cells_excluded": secret_excluded,
    }
    return summary, tuple(records[key] for key in sorted(records))


def transfer_inheritance(parent_member: Any, child_member: Any) -> dict[str, Any]:
    """Transmite o conhecimento validado do pai ao filho (Fase D).

    Chamado pelo reprodutor (``breed`` / ``breed_replacement``), depois
    de o filho nascer com episódio e cérebro próprios. Não toca nos
    pesos (o reprodutor já os herdou/mutou), no placar (zerado), na
    trajetória (vazia) nem nas recompensas (do pai, não do filho).

    Habilidades validadas vão para a memória do filho como contexto
    (``inherit_validated_skills`` — fora do banco, sem virar experiência
    pessoal); refutadas vão como evidência negativa semeada
    (``inherit_refuted_skills``). Sem repositório de aprendizagem no
    filho (aprendizagem individual desligada), as habilidades são
    ignoradas — não há canal até a decisão — e o resumo registra o
    motivo; o mapa viaja mesmo assim (é semeado sob demanda se o sensor
    for ligado depois).
    """
    if parent_member is None or child_member is None:
        raise ValueError("Herança exige pai e filho.")
    parent_episode = parent_member.episode
    child_episode = child_member.episode
    parent_id = str(parent_member.member_id)
    map_summary, map_records = build_inherited_map_records(
        parent_episode, parent_id=parent_id
    )
    existing = tuple(getattr(child_episode, "inherited_knowledge", ()))
    known_keys = {
        str(record.knowledge_key) for record in existing
        if getattr(record, "kind", None) == "spatial-cell"
    }
    new_records = tuple(
        record for record in map_records
        if str(record.knowledge_key) not in known_keys
    )
    child_episode.inherited_knowledge = existing + new_records
    # Se o mapa do filho já foi semeado (não é o caso no nascimento, mas
    # a transferência pode ser chamada depois), as células novas entram
    # diretamente — a semeadura é one-shot e não as veria.
    if getattr(child_episode, "_individual_map_seeded", False):
        for record in new_records:
            for cell in _extract_cell_coordinates(record.payload):
                child_episode.individual_map.add_known(cell)
    parent_repo = getattr(parent_episode, "learning_memory", None)
    child_repo = getattr(child_episode, "learning_memory", None)
    skills_summary: dict[str, Any] = {
        "validated_skills": 0,
        "refuted_skills": 0,
        "skills_skipped": None,
    }
    if parent_repo is None:
        skills_summary["skills_skipped"] = "pai_sem_repositorio_de_aprendizagem"
    elif child_repo is None:
        skills_summary["skills_skipped"] = "filho_sem_repositorio_de_aprendizagem"
    else:
        skills_summary["validated_skills"] = child_repo.inherit_validated_skills(
            parent_repo.validated_skills()
        )
        skills_summary["refuted_skills"] = child_repo.inherit_refuted_skills(
            parent_repo.refuted_skills()
        )
    return {
        "parent_id": parent_id,
        "child_id": str(child_member.member_id),
        **map_summary,
        **skills_summary,
    }
