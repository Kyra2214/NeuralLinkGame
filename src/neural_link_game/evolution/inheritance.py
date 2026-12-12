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
- paredes inferidas (H-G10): as paredes do mapa do ancestral + as que
  ele próprio herdou, com o portão próprio de segredo — nunca viaja
  parede que seja célula secreta ou adjacente a ela (Chebyshev ≤ 1),
  porque as paredes do quartinho de B, juntas, triangulariam B sem
  validação coletiva. Marcos NÃO viajam (D8, decisão 3 pendente);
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
  (``_record_spatial_visit`` não as registra — módulo 04 — e o portão
  é SEMÂNTICO desde a onda H-G2: nenhuma das 100 minicélulas da célula
  de B/chave/porta é registrada, não só a minicélula central);
- aqui elas são filtradas DE NOVO contra as células semânticas
  secretas do pai (defesa em profundidade; o contador de excluídas
  vai para o resumo) — o filtro por minicélula única deixava as
  outras 99 herdarem a forma do quartinho (H-G2/D7);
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

from neural_link_game.engine.episode import (
    INFERRED_WALL_KIND,
    _cell_is_secret,
    _extract_cell_coordinates,
    _record_frame,
    _wall_is_secret_or_adjacent,
)
from neural_link_game.engine.spatial_grid import minicell_to_grid_cell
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


def _wall_record(
    *, knowledge_key: str, cell: tuple[int, int], map_id: str,
    original_source_id: str,
) -> InheritedKnowledge:
    """Registro de parede inferida herdável (H-G10).

    Mesmo formato de identidade do registro de célula (``block_id`` e
    ``cell``), mas tipo próprio (``INFERRED_WALL_KIND``) e prefixo
    próprio na chave — a visão espacial (``spatial_map_knowledge``) só
    carrega ``spatial-cell`` e nunca confunde parede com célula
    conhecida. A semeadura acontece em ``transfer_inheritance`` (direto
    no mapa do filho) e em ``_ensure_individual_map_seeded`` (caminho
    sem transferência).
    """
    x, y = cell
    return InheritedKnowledge(
        record_id="inherited-" + hashlib.sha256(
            f"{original_source_id}\0{knowledge_key}".encode("utf-8")
        ).hexdigest()[:24],
        knowledge_key=knowledge_key,
        kind=INFERRED_WALL_KIND,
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
       secretas, e aqui elas são filtradas de novo);
    3. paredes inferidas pelo pai (H-G10): registros
       ``inferred-wall`` que ele herdou (a cadeia acumula) + as paredes
       do seu próprio mapa (``walls()``). Marcos NÃO viajam (D8 —
       decisão 3 pendente).

    Devolve ``(resumo, registros)``; o resumo conta células herdadas,
    de cada fonte, paredes herdadas, e secretas excluídas. Células secretas de objetivo
    (B, chave, porta) nunca entram, mesmo que um registro antigo as
    traga — o portão é SEMÂNTICO (H-G2/D7): qualquer minicélula da
    célula semântica do alvo é excluída, não só a minicélula central.
    Registros em quadro semântico (aceites via chat, chave
    ``...:semantic:<x>:<y>``) são comparados diretamente com as
    células semânticas secretas. Paredes têm portão PRÓPRIO, mais
    largo (H-G10): além da célula secreta, qualquer parede adjacente
    a ela (Chebyshev ≤ 1) é excluída — as duas paredes do quartinho
    de B, juntas, triangulariam B sem validação coletiva.
    """
    map_id = getattr(
        parent_episode, "spatial_map_id",
        f"{parent_episode.phase.phase_id}:revision:{parent_episode.phase.revision}",
    )
    secret_semantic_getter = getattr(parent_episode, "_secret_semantic_cells", None)
    if callable(secret_semantic_getter):
        secret_semantic = frozenset(secret_semantic_getter())
    else:
        # Episódio legado/mock sem o leitor semântico: deriva das
        # minicélulas secretas (o portão continua semântico).
        secret_semantic = frozenset(
            minicell_to_grid_cell(cell)
            for cell in getattr(parent_episode, "_secret_cells")()
        )
    records: dict[str, InheritedKnowledge] = {}
    carried_forward = 0
    from_parent_visits = 0
    secret_excluded = 0
    for inherited in getattr(parent_episode, "inherited_knowledge", ()):
        if getattr(inherited, "kind", None) != "spatial-cell":
            continue
        key = str(inherited.knowledge_key)
        cells = _extract_cell_coordinates(inherited.payload) | _extract_cell_coordinates(key)
        frame = _record_frame(
            knowledge_key=key,
            payload=inherited.payload if isinstance(inherited.payload, dict) else None,
        )
        if any(
            _cell_is_secret(cell, secret_semantic_cells=secret_semantic, frame=frame)
            for cell in cells
        ):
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
        if _cell_is_secret(cell, secret_semantic_cells=secret_semantic, frame="minicell"):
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
    # H-G10 — paredes inferidas: a cadeia acumula (registros herdados
    # do pai) + as paredes do mapa do pai nesta vida. O portão é o
    # próprio de paredes (secreta ou adjacente — ver
    # ``_wall_is_secret_or_adjacent``): a porta fechada e a parede do
    # quartinho nunca viajam, nem por registro antigo.
    wall_records: dict[str, InheritedKnowledge] = {}
    walls_carried_forward = 0
    walls_from_parent = 0
    walls_excluded = 0
    for inherited in getattr(parent_episode, "inherited_knowledge", ()):
        if getattr(inherited, "kind", None) != INFERRED_WALL_KIND:
            continue
        key = str(inherited.knowledge_key)
        cells = _extract_cell_coordinates(inherited.payload) | _extract_cell_coordinates(key)
        if any(
            _wall_is_secret_or_adjacent(cell, secret_semantic_cells=secret_semantic)
            for cell in cells
        ):
            walls_excluded += 1
            continue
        if key in wall_records:
            continue
        wall_records[key] = InheritedKnowledge(
            record_id=str(inherited.record_id),
            knowledge_key=key,
            kind=INFERRED_WALL_KIND,
            payload=dict(inherited.payload),
            original_source_id=str(inherited.original_source_id),
            evidence=getattr(inherited, "evidence", ()),
        )
        walls_carried_forward += 1
    for cell in sorted(parent_map.walls()):
        if _wall_is_secret_or_adjacent(cell, secret_semantic_cells=secret_semantic):
            walls_excluded += 1
            continue
        key = f"inferred-wall:{map_id}:default:{cell[0]}:{cell[1]}"
        if key in wall_records:
            continue
        wall_records[key] = _wall_record(
            knowledge_key=key, cell=cell, map_id=map_id,
            original_source_id=parent_id,
        )
        walls_from_parent += 1
    summary = {
        "map_cells": len(records),
        "map_cells_carried_forward": carried_forward,
        "map_cells_from_parent_visits": from_parent_visits,
        "secret_cells_excluded": secret_excluded,
        "inherited_walls": len(wall_records),
        "inherited_walls_carried_forward": walls_carried_forward,
        "inherited_walls_from_parent": walls_from_parent,
        "walls_excluded_secret_or_adjacent": walls_excluded,
    }
    return summary, tuple(records[key] for key in sorted(records)) + tuple(
        wall_records[key] for key in sorted(wall_records)
    )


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
        if getattr(record, "kind", None) in ("spatial-cell", INFERRED_WALL_KIND)
    }
    new_records = tuple(
        record for record in map_records
        if str(record.knowledge_key) not in known_keys
    )
    child_episode.inherited_knowledge = existing + new_records
    # H-G10: as paredes herdadas entram direto no mapa do filho — o
    # mapa existe desde o nascimento e ``add_wall`` é idempotente, por
    # isso funciona tenha o mapa sido semeado ou não (a semeadura em
    # ``_ensure_individual_map_seeded`` reaplica os mesmos registros).
    for record in new_records:
        if getattr(record, "kind", None) != INFERRED_WALL_KIND:
            continue
        for cell in _extract_cell_coordinates(record.payload):
            child_episode.individual_map.add_wall(cell)
    # Se o mapa do filho já foi semeado (não é o caso no nascimento, mas
    # a transferência pode ser chamada depois), as células novas entram
    # diretamente — a semeadura é one-shot e não as veria. O quadro do
    # registro decide a semeadura (H-G1): um registro semântico expande
    # nas 100 minicélulas; um registro minicélula semeia a minicélula.
    if getattr(child_episode, "_individual_map_seeded", False):
        seed_semantic = getattr(child_episode, "_seed_semantic_cell", None)
        for record in new_records:
            # Paredes não são células conhecidas: já foram aplicadas
            # acima (H-G10) e nunca entram como ``add_known``.
            if getattr(record, "kind", None) == INFERRED_WALL_KIND:
                continue
            frame = _record_frame(
                knowledge_key=str(record.knowledge_key),
                payload=record.payload if isinstance(record.payload, dict) else None,
            )
            for cell in _extract_cell_coordinates(record.payload):
                if frame == "semantic" and callable(seed_semantic):
                    seed_semantic(cell)
                else:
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
