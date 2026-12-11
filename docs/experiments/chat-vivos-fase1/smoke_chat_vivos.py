"""Smoke da Fase 1 — chat dos vivos, ponta a ponta com cérebros reais.

Roda uma população real (factory + coordenador, sem cérebros
scriptados) por N gerações na fase de referência e mede o canal:

- descobertas espaciais validadas viram ofertas;
- ofertas chegam a indivíduos VIVOS (pendentes + resolvidas);
- o cérebro aceita (origem "chat" no mapa) e o aceite fica registrado
  como ``accepted_from_chat`` com proveniência — para isso o smoke liga
  ``individual_memory`` via ``PopulationMemoryManager`` (o mesmo padrão
  do exemplo run_a_to_b; a factory não liga essa memória privada);
- o chat semântico flui durante a vida;
- B, se validado, continua fora do canal de ofertas.

Uso:
    PYTHONPATH=src python docs/experiments/chat-vivos-fase1/smoke_chat_vivos.py [--generations 2]
    [--population 6] [--seed 7] [--output DIR]

Saída: JSON com as medidas + PASS/FAIL por critério. Código de saída 0
só quando todos os critérios passam.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

from neural_link_game.engine.events import issue_evaluator_authorization
from neural_link_game.evolution.coordinator import EvolutionCoordinator
from neural_link_game.evolution.lifecycle import IndividualLifePolicy
from neural_link_game.evolution.population import PopulationFactory
from neural_link_game.examples.reference_maps import create_single_goal_400_phase
from neural_link_game.memory.collective_memory import CollectiveMemory
from neural_link_game.memory.population_memory import PopulationMemoryManager
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generations", type=int, default=1)
    parser.add_argument("--population", type=int, default=4)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--max-steps", type=int, default=200)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    output = args.output or Path(tempfile.mkdtemp(prefix="nlg-chat-smoke-"))
    output.mkdir(parents=True, exist_ok=True)
    phase = create_single_goal_400_phase()
    collective = CollectiveMemory(
        output / "collective.sqlite3", experiment_id="smoke-chat-vivos-fase1"
    )
    world_knowledge = WorldKnowledgeMemory(output / "world.sqlite3")
    population_memory = PopulationMemoryManager(
        output / "population", experiment_id="smoke-chat-vivos-fase1"
    )
    population = PopulationFactory().create(
        phase,
        population_size=args.population,
        seed=args.seed,
        individual_learning=True,
        spatial_chat_decision=True,
        learning_memory_dir=output / "learning",
        world_knowledge_memory=world_knowledge,
    )
    for member in population.members:
        member.episode.individual_memory = population_memory.acquire(
            member.member_id
        )
    coordinator = EvolutionCoordinator(
        collective_memory=collective,
        world_knowledge_memory=world_knowledge,
        life_policy=IndividualLifePolicy(max_steps=args.max_steps, minimum_score=-30),
    )
    coordinator.run_generations(
        population, generation_count=args.generations, seed=args.seed
    )

    authorization = issue_evaluator_authorization()
    offers = collective.validated_spatial_offers(
        phase_id=phase.phase_id,
        phase_revision=phase.revision,
        authorization=authorization,
    )
    delivered = accepted = ignored = chat_cells = 0
    accepted_from_chat = 0
    semantic_received = 0
    members_with_offers = 0
    for member in population.members:
        episode = member.episode
        pending = len(episode.pending_collective_map_messages())
        resolved = len(episode._resolved_collective_map_message_ids)
        if pending + resolved > 0:
            members_with_offers += 1
        delivered += pending + resolved
        chat_cells += episode.individual_map.origin_counts().get("chat", 0)
        semantic_received += len(episode.collective_chat_knowledge)
        memory = getattr(episode, "individual_memory", None)
        if memory is not None:
            accepted_from_chat += sum(
                1
                for item in memory.query_local_evidence(kind="spatial-cell")
                if item["outcome"] == "accepted_from_chat"
            )
    # Aceites vs. ignorados: o mapa com origem "chat" conta os aceites
    # (cada aceite marca exatamente uma célula); o resto dos resolvidos
    # foi ignorado pelo cérebro.
    accepted = chat_cells
    ignored = max(delivered - accepted - sum(
        len(m.episode.pending_collective_map_messages())
        for m in population.members
    ), 0)

    summary = {
        "output_dir": str(output),
        "generations": args.generations,
        "population_size": args.population,
        "validated_spatial_offers": len(offers),
        "members_with_offers": members_with_offers,
        "offers_delivered_to_living": delivered,
        "offers_accepted_map_chat_cells": accepted,
        "offers_ignored": ignored,
        "accepted_from_chat_records": accepted_from_chat,
        "semantic_messages_received": semantic_received,
        "b_validated": collective.validated_final_point(
            phase_id=phase.phase_id,
            phase_revision=phase.revision,
            authorization=authorization,
        )
        is not None,
    }
    criteria = {
        "uma descoberta produz uma oferta": summary["validated_spatial_offers"] > 0,
        "a oferta chega a um vivo": summary["offers_delivered_to_living"] > 0,
        "o vivo utiliza o conhecimento (origem chat no mapa)": summary["offers_accepted_map_chat_cells"] > 0,
        "aceite registrado com proveniência (accepted_from_chat)": summary["accepted_from_chat_records"] > 0,
        "chat semântico flui em vida": summary["semantic_messages_received"] > 0,
    }
    summary["criteria"] = criteria
    summary["pass"] = all(criteria.values())
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0 if summary["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
