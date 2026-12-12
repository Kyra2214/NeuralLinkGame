"""Sondas de caracterização — coorte fase 2 (2026-12-12).

Propósito: deixar a decisão de Alexandre sobre "coorte completa" pronta
com evidência executável, SEM mudar comportamento de produção.

Três naturezas distintas, nunca confundidas nos nomes/docstrings:

1. **Comportamento real atual** — ``BirthScheduler`` e
   ``TemporalPopulationRunner`` de produção, sem mocks do predicado
   (testes ``test_atual_*`` e ``test_fantasma_*``). A única injeção é a
   falha de nascimento (breeder que levanta), para caracterizar o que
   acontece HOJE quando ``breed_replacement`` falha depois de
   ``release()`` já ter consumido o pedido.
2. **Simulação em memória da regra proposta** — o modelo ``_Sim``
   abaixo replica a cadência FIFO (``birth_interval=5``), a ordem
   morte→nascimento do ``step`` e a receita da Onda 2 (vidas
   ``randint(100, 200)``, seed 7 — receita que reproduz exatamente os
   números-base publicados: pop 30, 3.000 ticks, 552 nascidos,
   527 mortes, 0 gerações). As regras 1–4 e o sucesso combinado são
   modelados POR FORA; nenhum código de produção é tocado. Passar
   aqui prova a aritmética da regra no modelo, NÃO prova que o runner
   real se comportaria assim — isso exige os testes de validação
   listados no documento que acompanha estas sondas
   (``INVESTIGACAO-COORTE-FASE2-2026-12-12.md``).
3. **Cenários roteirizados** — vidas fixas escolhidas para isolar um
   mecanismo (ex.: fecho prematuro do predicado antigo quando a
   coorte seguinte ainda só tem 1 nascido). Provam possibilidade
   construtiva, não frequência em produção.

Nenhum teste aqui enfraquece guarda alguma: os de comportamento real
afirmam o comportamento atual, incluindo os travamentos.
"""

import random
from collections import Counter, deque

import pytest

from neural_link_game.evolution.experiment_lifecycle import BirthScheduler


# ---------------------------------------------------------------------------
# Modelo em memória (simulação — NÃO é código de produção)
# ---------------------------------------------------------------------------

class _Sim:
    """Réplica mínima do scheduler + regras candidatas de fecho.

    Ordem por tick igual à do runner real: mortes observadas primeiro
    (``_observe_finished``), nascimentos libertados depois
    (``advance``/``release``). Cadência: cada enfileiramento reserva
    ``max(earliest, next_birth)`` e avança o relógio de 5 em 5, como
    ``_reserve_slot``. Etiqueta de nascimento igual à de
    ``record_birth`` atual: ``max(temporal_generation, pedido)`` —
    ou seja, um pedido antigo libertado depois de a geração avançar
    nasce etiquetado com a geração corrente, não com a do pedido.
    """

    def __init__(self, pop, rule, *, window=200, success_rate=0.0, lives=None):
        self.pop = pop
        self.rule = rule
        self.window = window
        self.rng = random.Random(7)
        self.success_rng = random.Random(99)
        self.success_rate = success_rate
        self.lives = deque(lives) if lives is not None else None
        self.pending = deque()
        self.held = []
        self.alive = []
        self.next_birth = 0
        self.current_gen = 0
        self.completed = []
        self.close_tick = {}
        self.deaths_by_gen = Counter()
        self.born_by_gen = Counter()
        self.live_by_gen = Counter()
        self.deaths = 0
        self.born = 0
        self.successes = 0
        self.alive_hist = []
        self.events = []
        for index in range(1, pop + 1):
            self._enqueue(str(index), None, (index - 1) * 5, 0)

    def _reserve(self, earliest):
        scheduled = max(earliest, self.next_birth)
        self.next_birth = scheduled + 5
        return scheduled

    def _enqueue(self, lineage, parent, earliest, gen, *, held=False):
        request = {"lineage": lineage, "parent": parent, "gen": gen,
                   "sched": None if held else self._reserve(earliest)}
        (self.held if held else self.pending).append(request)
        return request

    def _life(self):
        if self.lives is not None:
            return self.lives.popleft()
        return self.rng.randint(100, 200)

    def _release(self, tick):
        while self.pending and self.pending[0]["sched"] <= tick:
            request = self.pending.popleft()
            if self.rule == "op3":
                label = self.current_gen
            else:
                self.current_gen = max(self.current_gen, request["gen"])
                label = self.current_gen
            self.alive.append({
                "id": f"{request['lineage']}.{self.born}",
                "lineage": request["lineage"], "gen": label,
                "req_gen": request["gen"], "birth": tick,
                "death": tick + self._life(), "success": False,
            })
            self.born += 1
            self.born_by_gen[label] += 1
            self.live_by_gen[label] += 1

    def _close(self, gen, tick):
        if gen not in self.completed:
            self.completed.append(gen)
            self.close_tick[gen] = tick

    def _terminal(self, member, tick, *, success=False):
        """Morte (ou sucesso contado como terminal, nas regras *_success)."""
        self.alive.remove(member)
        gen = member["gen"]
        self.live_by_gen[gen] -= 1
        self.deaths_by_gen[gen] += 1
        if success:
            self.successes += 1
        else:
            self.deaths += 1
        if self.rule in ("op1", "op1_success", "hibrido"):
            counter_closes = self.deaths_by_gen[gen] >= self.pop
            old_closes = (
                self.rule == "hibrido"
                and self.live_by_gen[gen] == 0
                and not any(r["gen"] == gen for r in self.pending)
            )
            if counter_closes or old_closes:
                self._close(gen, tick)
                self.events.append((tick, gen, counter_closes, old_closes,
                                    self.deaths_by_gen[gen]))
                replacement = gen + 1
            else:
                replacement = gen
            self._enqueue(member["lineage"], member["id"], tick + 5, replacement)
        elif self.rule in ("op2", "op2_success"):
            self._enqueue(member["lineage"], member["id"], tick + 5,
                          gen + 1, held=True)
            if self.live_by_gen[gen] == 0 and not any(
                r["gen"] == gen for r in self.pending
            ):
                self._close(gen, tick)
                held = [r for r in self.held if r["gen"] == gen + 1]
                self.held = [r for r in self.held if r["gen"] != gen + 1]
                for request in held:
                    request["sched"] = self._reserve(tick + 5)
                    self.pending.append(request)
        elif self.rule == "op3":
            self._enqueue(member["lineage"], member["id"], tick + 5,
                          self.current_gen)
        elif self.rule == "op4":
            self._enqueue(member["lineage"], member["id"], tick + 5, 0)

    def run(self, ticks):
        self._release(0)
        for tick in range(1, ticks + 1):
            for member in [m for m in list(self.alive) if m["death"] <= tick]:
                if self.success_rate and self.success_rng.random() < self.success_rate:
                    if self.rule in ("op1_success", "op2_success"):
                        self._terminal(member, tick, success=True)
                    else:
                        # Sucesso hoje: congela, ocupa live_by_generation
                        # para sempre, nunca agenda reposição (G3).
                        member["death"] = 10 ** 9
                        member["success"] = True
                        self.successes += 1
                else:
                    self._terminal(member, tick)
            if self.rule == "op3" and tick % self.window == 0:
                self._close(self.current_gen, tick)
                self.current_gen += 1
                for member in self.alive:
                    self.live_by_gen[member["gen"]] -= 1
                    member["gen"] = self.current_gen
                    self.live_by_gen[member["gen"]] += 1
            self._release(tick)
            self.alive_hist.append(len(self.alive))
        return self


# ---------------------------------------------------------------------------
# 1. Comportamento real atual (BirthScheduler de produção)
# ---------------------------------------------------------------------------

def test_atual_receita_base_pop30_zero_geracoes():
    """Receita Onda 2 no scheduler real: 527 mortes, 0 gerações."""
    rng = random.Random(7)
    scheduler = BirthScheduler.initial(30)
    alive = []

    def add(events, tick):
        for event in events:
            alive.append((event["member_id"], event["lineage_root"],
                          tick + rng.randint(100, 200),
                          event["temporal_generation"]))

    add(scheduler.release(tick=0), 0)
    for tick in range(1, 3001):
        for member in [m for m in list(alive) if m[2] <= tick]:
            alive.remove(member)
            scheduler.record_death(member[1], member[0], tick=tick,
                                   birth_generation=member[3])
        add(scheduler.advance(1), tick)
    assert len(scheduler.born) == 552
    assert len(scheduler.deaths) == 527
    assert scheduler.completed_generations == []
    assert len(alive) + len(scheduler.pending) == 30


def test_atual_mortes_simultaneas_toda_populacao_nao_fecha():
    """Toda a população morre no mesmo tick: coorte não fecha (pop 3)."""
    scheduler = BirthScheduler.initial(3)
    scheduler.release(tick=0)
    scheduler.advance(10)
    for lineage in ("1", "2", "3"):
        scheduler.record_death(lineage, lineage, tick=10, birth_generation=0)
    assert scheduler.completed_generations == []
    # Reposições FIFO espaçadas de 5: 15, 20, 25 — nunca simultâneas
    # no runner (advance(1) por tick), mesmo com mortes simultâneas.
    assert [r.scheduled_tick for r in scheduler.pending] == [15, 20, 25]
    assert [r.temporal_generation for r in scheduler.pending] == [0, 0, 0]


def test_atual_reposicao_atrasada_pela_fila_e_release_em_salto():
    """Fila cheia atrasa a reposição muito além de morte+5; um salto
    de relógio liberta vários nascimentos no mesmo tick (release não
    impõe cadência na libertação, só no agendamento)."""
    scheduler = BirthScheduler.initial(5)
    scheduler.release(tick=0)
    # Morre antes de os iniciais nascerem: reposição vai para trás dos
    # 4 iniciais pendentes (slots 5,10,15,20) → nasce no tick 25.
    request = scheduler.record_death("1", "1", tick=0, birth_generation=0)
    assert request.scheduled_tick == 25
    released = scheduler.release(tick=25)
    assert [e["member_id"] for e in released] == ["2", "3", "4", "5", "1.1"]


def test_atual_pop1_fecha_pop2_nao():
    for pop, expected in ((1, [0]), (2, [])):
        scheduler = BirthScheduler.initial(pop)
        scheduler.release(tick=0)
        scheduler.advance(5 * (pop - 1))
        for lineage in [str(i) for i in range(1, pop + 1)]:
            scheduler.record_death(lineage, lineage,
                                   tick=scheduler.global_tick,
                                   birth_generation=0)
        assert scheduler.completed_generations == expected


# ---------------------------------------------------------------------------
# 2. Simulação das regras candidatas (modelo — não é o runner real)
# ---------------------------------------------------------------------------

def test_sim_op1_fecho_e_composicao_pop30():
    """Opção 1 limpa: gen 0 fecha no tick 298 com 30 mortes — mas
    nasceram 59 etiquetados gen 0 até lá, 29 estão vivos e só 3 são
    originais iniciais. '29/30 sobreviventes' é leitura errada:
    são 29/59 nascidos na janela, 3/30 originais."""
    sim = _Sim(30, "op1").run(298)
    assert sim.close_tick[0] == 298
    assert sim.deaths_by_gen[0] == 30
    assert sim.born_by_gen[0] == 59
    alive_gen0 = [m for m in sim.alive if m["gen"] == 0]
    assert len(alive_gen0) == 29
    originals = [m for m in alive_gen0 if m["birth"] < 150
                 and int(m["id"].split(".")[1]) < 30]
    assert len(originals) == 3
    # Contador de mortes != nascidos: divergem por construção.
    assert sim.born == 59 and sim.deaths == 30 and len(sim.pending) == 1


def test_sim_op1_ritmo_e_35_geracoes():
    sim = _Sim(30, "op1").run(3000)
    assert [sim.close_tick[g] for g in range(3)] == [298, 614, 938]
    long = _Sim(30, "op1").run(11252)
    assert len(long.completed) >= 35
    assert long.close_tick[34] == 11252
    # Mortes totais até ao 35.º fecho: 2.036 — não 1.050 (35×30).
    assert long.deaths == 2036


def test_sim_hibrido_seed7_predicado_antigo_redundante():
    """Coexistência OR numa só autoridade, seed 7: o predicado antigo
    nunca fecha antes do contador (inflow rápido). O congelamento
    410/22 da onda anterior NÃO se reproduz neste modelo — era
    artefacto de duas autoridades (contador externo por geração
    corrente + scheduler a etiquetar pedidos)."""
    sim = _Sim(30, "hibrido").run(3000)
    assert [sim.close_tick[g] for g in range(3)] == [298, 614, 938]
    premature = [e for e in sim.events if e[3] and not e[2]]
    assert premature == []


def test_sim_hibrido_fecho_prematuro_roteirizado():
    """Mas o predicado antigo PODE fechar com contador < pop: basta a
    coorte seguinte ter 1 nascido e ele morrer antes de chegar o
    segundo (sobreviventes longos/sucesso/falha de nascimento).
    Roteirizado, pop 3: gen 0 fecha por contador; o único gen 1
    morre → predicado antigo fecha gen 1 com contador 1/3 e a
    reposição salta para gen 2. Na opção 1 limpa, gen 1 continua
    aberta e a reposição é gen 1."""
    # Vidas: iniciais morrem cedo (contador fecha gen 0); reposições
    # gen 0 vivem muito; o único gen 1 morre depressa.
    lives = [10, 11, 12, 500, 500, 20, 500, 500, 500, 500]
    hybrid = _Sim(3, "hibrido", lives=list(lives)).run(120)
    assert hybrid.completed[:2] == [0, 1]
    premature = [e for e in hybrid.events if e[1] == 1 and e[3] and not e[2]]
    assert premature and premature[0][4] == 1  # contador 1 de 3
    clean = _Sim(3, "op1", lives=list(lives)).run(120)
    assert clean.completed == [0]


def test_sim_op2_coorte_congelada_e_populacao_encolhe():
    sim = _Sim(30, "op2").run(3000)
    assert [sim.close_tick[g] for g in range(3)] == [315, 641, 959]
    assert all(sim.born_by_gen[g] == 30 for g in range(3))
    assert all(sim.deaths_by_gen[g] == 30 for g in range(3))
    first = _Sim(30, "op2").run(315)
    assert len(first.alive) == 0  # fecho = último original morreu
    assert sum(first.alive_hist) == 4164  # indivíduo-ticks gen 0
    op1 = _Sim(30, "op1").run(315)
    assert sum(op1.alive_hist) == 6849  # mesma janela, opção 1
    long = _Sim(30, "op2").run(11335)
    assert long.close_tick[34] == 11335
    assert long.deaths == 1050  # 35×30 exato: cada coorte, pop mortes


def test_sim_op3_janela_tempo():
    for window, deaths_at_close in ((200, 14), (500, 66), (1000, 158)):
        sim = _Sim(30, "op3", window=window).run(window)
        assert sim.close_tick[0] == window
        assert sim.deaths == deaths_at_close
    # Fecha mesmo se ninguém morrer/só houver sucesso: é o relógio.
    frozen = _Sim(30, "op3", window=200, success_rate=1.0).run(200)
    assert frozen.completed == [0]


def test_sim_sucesso_ortogonal_bloqueia_op1_op2_sem_contar():
    """Sucesso congelado (hoje) bloqueia opção 1 e 2; contado como
    terminal, ambas fecham. É ortogonal: muda o que conta como fim
    de vida, não a definição de coorte."""
    for rule, counted in (("op1", "op1_success"), ("op2", "op2_success")):
        blocked = _Sim(30, rule, success_rate=0.5).run(3000)
        assert blocked.completed == []
        assert blocked.successes > 0
        flowing = _Sim(30, counted, success_rate=0.5).run(3000)
        assert len(flowing.completed) >= 3


def test_sim_pop1_todas_coincidem_exceto_janela():
    for rule in ("op1", "op2"):
        sim = _Sim(1, rule).run(3000)
        assert len(sim.completed) == 21
        assert sim.close_tick[0] == 141
    window = _Sim(1, "op3", window=200).run(200)
    assert window.close_tick[0] == 200  # relógio, não a morte (141)


# ---------------------------------------------------------------------------
# 3. Fantasma de nascimento falhado (runner real, falha injetada)
# ---------------------------------------------------------------------------

def _wired_pop1(tmp_path, *, limit):
    from neural_link_game.engine.population_runner import PopulationRunner
    from neural_link_game.evolution.breeding import PopulationBreeder
    from neural_link_game.evolution.coordinator import EvolutionCoordinator
    from neural_link_game.evolution.experiment_lifecycle import (
        ExperimentDuration, TemporalPopulationRunner)
    from neural_link_game.evolution.lifecycle import IndividualLifePolicy
    from neural_link_game.evolution.population import PopulationFactory
    from neural_link_game.examples.reference_maps import (
        create_single_goal_400_phase)
    from neural_link_game.memory.collective_memory import CollectiveMemory
    from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory
    from neural_link_game.service.live_run import wire_chat

    phase = create_single_goal_400_phase()
    collective = CollectiveMemory(tmp_path / "c.sqlite3",
                                  experiment_id="coorte-fase2-sonda")
    world = WorldKnowledgeMemory(tmp_path / "w.sqlite3")
    population = PopulationFactory().create(
        phase, population_size=1, seed=7, spatial_chat_decision=True,
        world_knowledge_memory=world)
    coordinator = EvolutionCoordinator(
        collective_memory=collective, world_knowledge_memory=world,
        life_policy=IndividualLifePolicy(max_steps=1000,
                                         minimum_score=-10_000))
    coordinator.begin_generation(population, seed=7)
    wire_chat(population, world)
    breeder = PopulationBreeder()
    runner = TemporalPopulationRunner(
        population, scheduler=BirthScheduler.initial(1), breeder=breeder,
        duration=ExperimentDuration(mode="generations", limit=limit),
        runner=PopulationRunner(population), seed=7)
    return population, runner, breeder


def test_fantasma_nascimento_falhado_trava_pop1(tmp_path):
    """release() consome o pedido e incrementa contadores ANTES de
    breed_replacement. Se ele levanta e o chamador apanha e continua
    (skip sem reconciliação), fica um fantasma: born regista 1.1,
    live_by_generation[1]=1, mas nenhum membro existe — nunca morre,
    e GENERATIONS limit=2 nunca completa, mesmo com pop=1 (o único
    caso que hoje funciona). Hoje, sem rede, a exceção mata a corrida
    antes disso; o fantasma é o que uma rede ingénua criaria."""
    population, runner, breeder = _wired_pop1(tmp_path, limit=2)
    member = population.members[0]
    member.episode.score_tracker.metrics.deaths = 1

    def explode(*args, **kwargs):
        raise ValueError("falha injetada de nascimento")

    breeder.breed_replacement = explode
    with pytest.raises(ValueError, match="falha injetada"):
        for _ in range(10):
            runner.step()
    scheduler = runner.scheduler
    assert [e["member_id"] for e in scheduler.born] == ["1", "1.1"]
    assert scheduler.live_by_generation == {0: 0, 1: 1}  # fantasma
    assert scheduler.pending == []
    assert scheduler.completed_generations == [0]
    assert all(m.member_id != "1.1" for m in population.members)
    # Continuar não recupera: sem vivos nem pendentes, nada acontece.
    for _ in range(50):
        runner.step()
    assert runner.completed is False
    assert scheduler.completed_generations == [0]


def test_fantasma_limit1_completa_apesar_do_fantasma(tmp_path):
    """Nuance: com limit=1, _should_finish só exige fila vazia — a
    corrida 'completa' com o fantasma dentro. O dreno não reconcilia
    vivos; completar != estado consistente."""
    population, runner, breeder = _wired_pop1(tmp_path, limit=1)
    population.members[0].episode.score_tracker.metrics.deaths = 1
    breeder.breed_replacement = lambda *a, **k: (_ for _ in ()).throw(
        ValueError("falha injetada"))
    with pytest.raises(ValueError):
        for _ in range(10):
            runner.step()
    runner.step()
    assert runner.completed is True
    assert runner.scheduler.live_by_generation[1] == 1  # fantasma fica


def test_fantasma_db_individual_orfao_sem_contaminar_heranca(
        tmp_path, monkeypatch):
    """Ordem em breed_replacement: DB individual do filho é criado
    (ficheiro sqlite) ANTES de attach_brain/transfer_inheritance.
    Falha na herança → ficheiro órfão fica; herança/chat do pai não
    são tocados (transfer só lê o pai e escreve no filho descartado;
    cursor de chat é cópia em memória)."""
    from neural_link_game.evolution import breeding
    from neural_link_game.memory.learning_memory import (
        LearningMemoryRepository)

    population, runner, breeder = _wired_pop1(tmp_path, limit=2)
    parent = population.members[0]
    parent_repo = LearningMemoryRepository(tmp_path / "learn" / "1.sqlite3")
    parent.episode.learning_memory = parent_repo
    cursor_before = parent.episode._collective_message_cursor

    def explode(parent_member, child_member):
        raise ValueError("herança injetada")

    monkeypatch.setattr(breeding, "transfer_inheritance", explode)
    # A falha real aqui é ainda mais cedo: ligar o repositório ao pai
    # depois de begin_generation muda a interface do filho e
    # attach_brain recusa por dimensão (classe F2) — depois de o DB
    # individual já ter sido criado, antes da herança. Qualquer falha
    # neste intervalo deixa o mesmo órfão.
    with pytest.raises(ValueError, match="Cérebro espera"):
        breeder.breed_replacement(
            parent, member_id="1.1", brain_id="brain-1-1",
            generation=1, temporal_generation=1, seed=7)
    orphan = tmp_path / "learn" / "1.1.sqlite3"
    assert orphan.exists()  # DB individual órfão
    assert parent.episode._collective_message_cursor == cursor_before
    assert parent_repo.database_path.exists()  # pai intacto
