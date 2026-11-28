"""Grafo de linhagem entre indivíduos e gerações."""

from dataclasses import dataclass, field
from typing import Any

from neural_link_game.evolution.population import Population


@dataclass(frozen=True, slots=True)
class GenealogyNode:
    member_id: str
    brain_id: str
    generation: int
    parent_ids: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "member_id": self.member_id,
            "brain_id": self.brain_id,
            "generation": self.generation,
            "parent_ids": list(self.parent_ids),
        }


@dataclass(slots=True)
class GenealogyGraph:
    nodes: dict[str, GenealogyNode] = field(default_factory=dict)

    def add_population(self, population: Population) -> None:
        for member in population.members:
            existing = self.nodes.get(member.member_id)
            if existing is not None:
                expected = GenealogyNode(
                    member_id=member.member_id,
                    brain_id=member.brain_id,
                    generation=member.generation,
                    parent_ids=member.parent_ids,
                )
                if existing == expected:
                    continue
                raise ValueError(f"Indivíduo já registrado com dados diferentes: {member.member_id}")
            missing = [parent for parent in member.parent_ids if parent not in self.nodes]
            if missing:
                raise ValueError(
                    f"Progenitores ainda não registrados para {member.member_id}: {missing}"
                )
            if any(
                self.nodes[parent].generation >= member.generation
                for parent in member.parent_ids
            ):
                raise ValueError("Um progenitor precisa pertencer a uma geração anterior.")
            self.nodes[member.member_id] = GenealogyNode(
                member_id=member.member_id,
                brain_id=member.brain_id,
                generation=member.generation,
                parent_ids=member.parent_ids,
            )

    def ancestors(self, member_id: str) -> tuple[GenealogyNode, ...]:
        if member_id not in self.nodes:
            raise KeyError(f"Indivíduo não encontrado na genealogia: {member_id}")
        found: dict[str, GenealogyNode] = {}
        pending = list(self.nodes[member_id].parent_ids)
        while pending:
            parent_id = pending.pop()
            if parent_id in found:
                continue
            parent = self.nodes[parent_id]
            found[parent_id] = parent
            pending.extend(parent.parent_ids)
        return tuple(sorted(found.values(), key=lambda node: (node.generation, node.member_id)))

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "GenealogyGraph":
        graph = cls()
        for item in data.get("nodes", ()):
            node = GenealogyNode(
                member_id=str(item["member_id"]),
                brain_id=str(item["brain_id"]),
                generation=int(item["generation"]),
                parent_ids=tuple(item.get("parent_ids", ())),
            )
            if node.member_id in graph.nodes:
                raise ValueError(f"ID duplicado na genealogia: {node.member_id}")
            graph.nodes[node.member_id] = node
        for node in graph.nodes.values():
            for parent_id in node.parent_ids:
                if parent_id not in graph.nodes:
                    raise ValueError(f"Progenitor ausente na genealogia: {parent_id}")
                if graph.nodes[parent_id].generation >= node.generation:
                    raise ValueError("Progenitor deve pertencer a geração anterior.")
        return graph

    def to_dict(self) -> dict[str, Any]:
        return {
            "nodes": [
                self.nodes[member_id].to_dict()
                for member_id in sorted(self.nodes)
            ]
        }
