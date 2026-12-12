"""Reprodução de uma nova geração por seleção e mutação."""

import random
import hashlib
from typing import Any

from neural_link_game.evolution.evaluation import PopulationEvaluation
from neural_link_game.evolution.diversity import DiversityPolicy, DiversityPreserver
from neural_link_game.evolution.inheritance import transfer_inheritance
from neural_link_game.evolution.mutation import MutationConfig, ParameterMutation
from neural_link_game.evolution.population import (
    Population,
    PopulationFactory,
    PopulationMember,
    _wire_individual_learning,
)
from neural_link_game.memory.learning_memory import LearningMemoryRepository
from neural_link_game.evolution.selection import SelectionPolicy, SelectionOperator
from neural_link_game.evolution.topology import (
    EvolvableTopologyMutator, TopologyMutationConfig,
)


def _next_population_id(population_id: str, generation: int) -> str:
    """Deriva um ID descendente sem descartar o namespace do progenitor."""
    prefix = f"g{generation}-"
    available = 40 - len(prefix)
    if available < 2:
        raise ValueError("generation não permite formar um population_id válido.")
    if len(population_id) <= available:
        return prefix + population_id

    digest = hashlib.sha256(
        f"{generation}\0{population_id}".encode("utf-8")
    ).hexdigest()
    readable_size = max(1, available - 1 - 12)
    digest_size = available - readable_size - 1
    return prefix + population_id[:readable_size] + "-" + digest[:digest_size]


class PopulationBreeder:
    """Cria descendentes por mutação; cruzamento fica desligado nesta versão."""

    def __init__(
        self,
        *,
        selection_policy: SelectionPolicy | None = None,
        mutation_config: MutationConfig | None = None,
        diversity_policy: DiversityPolicy | None = None,
        topology_mutation_config: TopologyMutationConfig | None = None,
    ) -> None:
        self.selection = SelectionOperator(selection_policy)
        self.mutation = ParameterMutation(mutation_config)
        self.diversity = DiversityPreserver(diversity_policy)
        self.topology_mutation_config = topology_mutation_config
        self.topology_mutator = (
            EvolvableTopologyMutator(topology_mutation_config)
            if topology_mutation_config is not None else None
        )

    def breed(
        self,
        population: Population,
        evaluation: PopulationEvaluation,
        *,
        seed: int,
        target_size: int | None = None,
    ) -> Population:
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise ValueError("seed deve ser inteiro.")
        size = population.size if target_size is None else target_size
        if isinstance(size, bool) or not isinstance(size, int) or size < 1:
            raise ValueError("target_size deve ser inteiro positivo.")

        selection_result = self.selection.select(population, evaluation)
        by_id = {member.member_id: member for member in population.members}
        diversity_selection = self.diversity.select_parent_pool(
            population,
            evaluation,
            selection_result.survivor_ids,
        )
        parents = [by_id[member_id] for member_id in diversity_selection.parent_ids]
        elite_parents = [by_id[member_id] for member_id in selection_result.survivor_ids]
        if not parents:
            raise RuntimeError("A seleção não deixou progenitores disponíveis.")

        next_generation = population.generation + 1
        next_population_id = _next_population_id(
            population.population_id, next_generation
        )
        simulation_config = population.members[0].episode.config
        phase = population.members[0].episode.phase
        brain_config = parents[0].brain.config
        cooperative = population.metadata.get("cooperative_interface") or {}
        chat_decision = bool(
            (population.metadata.get("neural_interface") or {}).get("chat_decision", False)
        )
        # Fase C: a aprendizagem individual atravessa gerações como
        # CAPACIDADE (o filho nasce com o canal ligado), não como
        # conteúdo — cada filho ganha um repositório vazio, próprio.
        # Fase D: o CONTEÚDO validado atravessa em
        # ``transfer_inheritance`` (abaixo, por filho): mapa espacial do
        # pai + habilidades validadas/refutadas — nunca placar, rota,
        # trajetória ou recompensas (ver ``evolution/inheritance.py``).
        individual_learning = bool(
            (population.metadata.get("neural_interface") or {}).get("individual_learning", False)
        )
        learning_memory_dir = population.metadata.get("learning_memory_dir")
        next_population = PopulationFactory().create(
            phase,
            population_size=size,
            seed=seed,
            population_id=next_population_id,
            experiment_id=population.metadata.get("experiment_id"),
            simulation_config=simulation_config,
            brain_config=brain_config,
            generation=next_generation,
            cooperative_message_payload_size=int(cooperative.get("message_payload_size", 0)),
            cooperative_max_messages=int(cooperative.get("max_messages", 4) or 4),
            shared_objective_board=population.members[0].episode.shared_objective_board,
            cooperative_role_vocabulary=tuple(cooperative.get("role_vocabulary", ())),
            cooperative_role_ids=(
                tuple(member.role_id for member in population.members)
                if cooperative.get("role_vocabulary")
                else ()
            ),
            spatial_chat_decision=chat_decision,
            individual_learning=individual_learning,
            learning_memory_dir=learning_memory_dir,
        )

        rng = random.Random(seed)
        elite_count = min(self.selection.policy.elite_count, len(elite_parents), size)
        for index, child_member in enumerate(next_population.members):
            if index < elite_count:
                parent = elite_parents[index]
                child_brain = parent.brain.clone()
                mutation_count = 0
                mutation_seed = None
                topology_result = None
                is_elite = True
            else:
                weights = list(range(len(parents), 0, -1))
                parent = rng.choices(parents, weights=weights, k=1)[0]
                mutation_seed = seed + (next_generation * 100_000) + index
                mutation_result = self.mutation.mutate(
                    parent.brain,
                    seed=mutation_seed,
                )
                child_brain = mutation_result.network
                mutation_count = mutation_result.mutated_parameters
                topology_result = (
                    self.topology_mutator.mutate(
                        child_brain, seed=mutation_seed + 700_001
                    )
                    if self.topology_mutator is not None else None
                )
                if topology_result is not None:
                    child_brain = topology_result.network
                is_elite = False

            child_member.parent_ids = (parent.member_id,)
            child_member.role_id = (
                population.members[index].role_id
                if index < len(population.members) else child_member.role_id
            )
            child_member.episode.attach_brain(
                child_brain,
                brain_id=child_member.brain_id,
                generation=next_generation,
            )
            # Fase D: o filho herda o conhecimento VALIDADO do pai
            # (mapa + habilidades) — nunca o placar, a rota, a trajetória
            # ou as recompensas. O resumo fica no evento de nascimento
            # (proveniência da linhagem, auditável depois).
            inheritance = transfer_inheritance(parent, child_member)
            child_member.history.append(
                {
                    "event": "born",
                    "parent_ids": [parent.member_id],
                    "generation": next_generation,
                    "elite": is_elite,
                    "mutated_parameters": mutation_count,
                    "mutation_seed": mutation_seed,
                    "topology_operation": (
                        topology_result.operation if not is_elite and topology_result is not None
                        else None
                    ),
                    "topology_hidden_layers": list(child_brain.config.hidden_layers),
                    "inheritance": inheritance,
                }
            )

        next_population.metadata.update(
            {
                "parent_population_id": population.population_id,
                "parent_generation": population.generation,
                "selection": selection_result.to_dict(),
                "reproduction_seed": seed,
                "mutation": {
                    "parameter_probability": self.mutation.config.parameter_probability,
                    "gaussian_sigma": self.mutation.config.gaussian_sigma,
                    "ensure_at_least_one": self.mutation.config.ensure_at_least_one,
                },
                "crossover": "disabled",
                "topology_mutation": (
                    {
                        "add_neuron_probability": self.topology_mutation_config.add_neuron_probability,
                        "remove_neuron_probability": self.topology_mutation_config.remove_neuron_probability,
                        "prune_connection_probability": self.topology_mutation_config.prune_connection_probability,
                        "regrow_connection_probability": self.topology_mutation_config.regrow_connection_probability,
                        "maximum_neurons_per_layer": self.topology_mutation_config.maximum_neurons_per_layer,
                    }
                    if self.topology_mutation_config is not None else None
                ),
                "diversity_preservation": diversity_selection.to_dict(),
                "diversity_policy": {
                    "parent_pool_size": self.diversity.policy.parent_pool_size,
                },
            }
        )
        return next_population

    def breed_replacement(
        self,
        parent: PopulationMember,
        *,
        member_id: str,
        brain_id: str,
        generation: int,
        seed: int,
        temporal_generation: int = 0,
    ) -> PopulationMember:
        """Cria um único descendente sem substituir a coorte temporal.

        O fluxo clássico ``breed`` continua sendo a barreira de geração. Este método
        é usado somente pelo ciclo temporal: o pai é escolhido pela fila de linhagem,
        o cérebro passa pelo mesmo mutador e o episódio nasce sem carregar sensores,
        coordenadas ou pistas privilegiadas sobre o objetivo.
        """
        if not isinstance(seed, int) or isinstance(seed, bool):
            raise ValueError("seed deve ser inteiro.")
        episode = parent.episode.__class__(
            parent.episode.phase,
            parent.episode.config,
            individual_id=member_id,
            shared_objective_board=parent.episode.shared_objective_board,
            observation_mask=parent.episode.observation_mask,
        )
        episode.spatial_chat_decision_enabled = parent.episode.spatial_chat_decision_enabled
        episode.collective_publish_decision_enabled = parent.episode.collective_publish_decision_enabled
        episode.individual_map_sensor_enabled = parent.episode.individual_map_sensor_enabled
        episode.stagnation_features_enabled = parent.episode.stagnation_features_enabled
        episode.contextual_planning_enabled = parent.episode.contextual_planning_enabled
        episode.planning_penalty = parent.episode.planning_penalty
        episode.spatial_chat_enriched_enabled = parent.episode.spatial_chat_enriched_enabled
        # P-G1 (2026-12-11, auditoria §1 G1): o substituto nasce com a
        # mesma fiação de ``begin_generation`` + ``wire_chat`` que o pai —
        # memória coletiva, classificador/validador de descobertas, chat
        # semântico (banco de chat), modo de recepção, publicação e
        # política de vida. Sem isto o substituto nascia desconectado:
        # suas descobertas nunca validavam/pontuavam, nunca recebia
        # ofertas nem chat, e vivia até ``max_steps_per_episode`` em vez
        # do limite da política. A fiação é herdada do pai (a referência
        # viva da linhagem), nunca recriada: os bancos fixos são os
        # mesmos objetos — nenhuma consulta nova por tick ao banco geral
        # e nenhuma fila nova (REGRAS_DO_PROJETO.md §8.2).
        # Cursor do chat: o substituto continua a conversa da linhagem a
        # partir da posição de leitura do pai (decisão provisória; a
        # semântica de recém-nascido é a decisão 8 da auditoria, ainda
        # aberta — ver ARQUITETURA-2DB-PLUS-X.md).
        episode.collective_memory = parent.episode.collective_memory
        episode.discovery_classifier = parent.episode.discovery_classifier
        episode.discovery_validation_checker = parent.episode.discovery_validation_checker
        episode.world_knowledge_memory = parent.episode.world_knowledge_memory
        episode.collective_receive_mode = parent.episode.collective_receive_mode
        episode.collective_publish_enabled = parent.episode.collective_publish_enabled
        episode.life_policy = parent.episode.life_policy
        episode.spatial_map_id = parent.episode.spatial_map_id
        episode._collective_message_cursor = parent.episode._collective_message_cursor
        # Onda 2 (C-B5/C-B3): o substituto continua a leitura do pai sem
        # reler o histórico (dedup de evidência) nem re-aceitar o que o
        # pai já aceitou — mesmas referências, como o cursor acima.
        episode._collective_transition_evidence_message_ids = (
            parent.episode._collective_transition_evidence_message_ids
        )
        episode._collective_interaction_acceptance = (
            parent.episode._collective_interaction_acceptance
        )
        # Fase C: o filho temporal nasce com o canal de aprendizagem
        # ligado (mesma interface do pai) e um repositório próprio, no
        # mesmo diretório do pai — nunca com o repositório do pai.
        # Fase D: o conteúdo validado do pai chega a esse repositório
        # próprio via ``transfer_inheritance`` (abaixo) — como contexto
        # herdado, não como experiência pessoal do filho.
        parent_repo = getattr(parent.episode, "learning_memory", None)
        if parent_repo is not None:
            from pathlib import Path

            child_repo = LearningMemoryRepository(
                Path(parent_repo.database_path).parent / f"{member_id}.sqlite3"
            )
            _wire_individual_learning(episode, child_repo)
        mutation = self.mutation.mutate(parent.brain, seed=seed)
        child_brain = mutation.network
        topology_result = (
            self.topology_mutator.mutate(child_brain, seed=seed + 700_001)
            if self.topology_mutator is not None else None
        )
        if topology_result is not None:
            child_brain = topology_result.network
        episode.attach_brain(child_brain, brain_id=brain_id, generation=generation)
        child = PopulationMember(
            member_id=member_id,
            brain_id=brain_id,
            episode=episode,
            generation=generation,
            temporal_generation=temporal_generation,
            parent_ids=(parent.member_id,),
            role_id=parent.role_id,
        )
        # Fase D: o filho temporal herda o conhecimento validado do pai
        # (mapa + habilidades), como no ciclo de gerações — nunca o
        # placar, a rota ou as recompensas.
        inheritance = transfer_inheritance(parent, child)
        child.history.append({
            "event": "born",
            "parent_ids": [parent.member_id],
            "generation": generation,
            "temporal_generation": temporal_generation,
            "elite": False,
            "mutated_parameters": mutation.mutated_parameters,
            "mutation_seed": seed,
            "topology_operation": (
                topology_result.operation if topology_result is not None else None
            ),
            "topology_hidden_layers": list(child_brain.config.hidden_layers),
            "inheritance": inheritance,
        })
        return child
