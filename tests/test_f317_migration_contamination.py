"""Testes da Fase F (F3.17): migração negativa (grupo C) e contaminação (grupo D).

Âmbito: só testes. Nenhum código de produção é alterado nesta fase
(a correção foi feita na Fase C).

Grupo C — migração na forma NEGATIVA (decisão D-B3 da Fase B: não construir
migração explícita agora; apenas rejeição com erro claro + instrução).
Estes testes provam que não existe nenhum caminho de migração/adoção
AUTOMÁTICO:

- C-neg-1: nenhum mecanismo automático (flag, parâmetro, script ou
  endpoint do fluxo gerenciado) é capaz de reetiquetar um banco legado com
  um namespace novo — provado por enumeração exaustiva (grep do flag em
  ``src/``, escritas em ``world_knowledge_metadata`` e pontos de abertura
  de banco). Desde a Fase I (D-5) existe UM caminho explícito e sancionado
  — a ferramenta de operador ``lab/migrate_world_knowledge.py`` — e a
  enumeração passa a admiti-lo como a única excepção, distinguível pela
  marca de adoção; tudo o resto continua proibido.
- C-neg-2: copiar manualmente um banco legado com histórico para um diretório
  isolado de outro experimento NÃO "lava" a proveniência — a abertura
  continua recusada (a proveniência viaja com o arquivo, não com o diretório).
- C-neg-3: um banco com histórico copiado para ``runs/<novo-exp>/`` continua
  recusado em create e resume.

Grupo D — contaminação. Cenário: histórico legado com observações de células
e mensagens coletivas, pré-semeado num banco temporário (nunca um banco real),
incluindo uma observação e uma mensagem NO MESMO MAPA da fase legítima
(armadilha de mesmo mapa: se houvesse qualquer vazamento, ele apareceria
como linhas de ``legacy-agent`` no banco do experimento legítimo). Cada item
tem asserção própria:

- D-1: um experimento novo NÃO consegue ler esse histórico como conhecimento
  próprio (create recusado; nenhuma sessão gerenciada é criada sobre ele).
- D-2: o banco NÃO recebe namespace novo por adoção automática (metadata sem
  ``experiment_id`` após a tentativa).
- D-3: nenhum indivíduo recebe conhecimento indevido por herança, memória
  coletiva ou consulta indireta — verificado por consultas diretas às
  memórias de um experimento legítimo novo e por uma execução mínima
  (1 geração curta), mostrando que nenhuma descoberta/crédito deriva das
  células legadas.
- D-4: a tentativa de reutilização NÃO altera pontuação, seleção,
  comportamento ou decisões do experimento legítimo (comparado contra um
  controle sem o banco legado presente).
- D-5: PROVADO desde a Fase I — a migração explícita existe
  (``neural_link_game.lab.migrate_world_knowledge``) e conserva a origem
  dos registos: ver ``test_f317_explicit_migration_preserves_origin`` e
  ``tests/test_f317_explicit_migration.py``. O teste pulado da Fase F foi
  substituído pelo teste permanente; a lacuna está fechada.

Delimitação: estes testes provam isolamento de LEITURA e de DISPONIBILIDADE
(o histórico legado nunca chega às memórias, às decisões registadas nem aos
créditos do experimento legítimo, e o comportamento observável é idêntico
ao do controle). Não provam contaminação comportamental completa em todos
os regimes possíveis (ex.: gerações longas, outros mapas, outros canais) —
ver o relatório da fase.
"""

import gc
import hashlib
import inspect
import json
import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path

from neural_link_game.engine.spatial_grid import MINI_GRID_SUBDIVISIONS
from neural_link_game.examples.reference_maps import create_simple_route_phase
from neural_link_game.lab.migrate_world_knowledge import (
    migrate_world_knowledge,
)
from neural_link_game.memory import world_knowledge as world_knowledge_module
from neural_link_game.memory.world_knowledge import WorldKnowledgeMemory
from neural_link_game.persistence.backup import ProjectBackup
from neural_link_game.persistence.phase_repository import FilePhaseRepository
from neural_link_game.service import CoreService
from neural_link_game.service import core_service as core_service_module


LEGACY_MAP = "legacy-map"
LEGACY_AGENT = "legacy-agent"
LEGACY_EPISODE = "legacy-episode"
LEGACY_MARKER = "LEGACY-F317-MARKER"
LEGACY_CELL = (3, 4)


def _phase_map_id(phase):
    """O map_id que os episódios usam para esta fase (cf. episode.py)."""
    return (
        f"{phase.phase_id}:revision:{phase.revision}"
        f":grid:{MINI_GRID_SUBDIVISIONS}"
    )


class MigrationContaminationTests(unittest.TestCase):
    def setUp(self):
        self._directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._directory.cleanup)
        self.root = Path(self._directory.name)
        self.phase = create_simple_route_phase()
        FilePhaseRepository(self.root).save(self.phase)
        self.phase_map_id = _phase_map_id(self.phase)
        self.service = CoreService(self.root)

    # -- apoios F3.17 (fase F): bancos temporários, nunca bancos reais -----

    def _seed_legacy_world_knowledge(self, database_path):
        """Banco legado (sem experiment_id) com histórico: mensagem + células.

        Inclui uma observação e uma mensagem NO MESMO MAPA da fase legítima
        (``phase_map_id``): se qualquer canal vazasse o histórico legado para
        o experimento legítimo, ele apareceria como linhas de
        ``legacy-agent`` / ``LEGACY-F317-MARKER`` no banco legítimo.
        """
        database_path.parent.mkdir(parents=True, exist_ok=True)
        legacy = WorldKnowledgeMemory(database_path)
        message_id = legacy.publish_message(
            map_id=LEGACY_MAP, sender_id=LEGACY_AGENT, generation=0,
            episode_id=LEGACY_EPISODE, tick=3, message_type="observation",
            payload={"finding": LEGACY_MARKER},
        )
        legacy.record_cell_observation(
            map_id=LEGACY_MAP, cell_x=LEGACY_CELL[0], cell_y=LEGACY_CELL[1],
            attributes={"color": "green"},
            individual_id=LEGACY_AGENT, generation=0,
            episode_id=LEGACY_EPISODE, tick=3,
        )
        # Armadilha de mesmo mapa: observação e mensagem no mapa da fase.
        legacy.record_cell_observation(
            map_id=self.phase_map_id, cell_x=LEGACY_CELL[0],
            cell_y=LEGACY_CELL[1], attributes={"color": "green"},
            individual_id=LEGACY_AGENT, generation=0,
            episode_id=LEGACY_EPISODE, tick=3,
        )
        legacy.publish_message(
            map_id=self.phase_map_id, sender_id=LEGACY_AGENT, generation=0,
            episode_id=LEGACY_EPISODE, tick=3, message_type="observation",
            payload={"finding": LEGACY_MARKER},
        )
        legacy.close()
        self._checkpoint(database_path)
        return message_id

    @staticmethod
    def _stamp_of(database_path):
        with sqlite3.connect(database_path) as connection:
            row = connection.execute(
                "SELECT value FROM world_knowledge_metadata WHERE key='experiment_id'"
            ).fetchone()
        return row[0] if row else None

    @staticmethod
    def _checkpoint(database_path):
        with sqlite3.connect(database_path) as connection:
            connection.execute("PRAGMA wal_checkpoint(TRUNCATE)")

    @staticmethod
    def _sha256(database_path):
        return hashlib.sha256(database_path.read_bytes()).hexdigest()

    def _create_legitimate(self, service, experiment_id, seed=7):
        created = service.handle("experiments.create", {
            "experiment_id": experiment_id,
            "phase_id": self.phase.phase_id,
            "population_size": 2,
            "seed": seed,
            "max_steps_per_episode": 10,
        })
        self.assertTrue(created["ok"], created)
        return created

    def _run_legitimate_fingerprint(self, root, with_legacy):
        """Execução mínima de um experimento legítimo; devolve a impressão
        comportamental (ciclo + histórico + resumo por indivíduo).

        Com ``with_legacy=True``, o banco legado está presente em
        ``runs/exp-novo/`` e a sua reutilização é tentada (e recusada) antes
        de criar o experimento legítimo. Com ``False``, é o controle: nenhum
        banco legado existe em nenhum lugar.
        """
        phase = create_simple_route_phase()
        FilePhaseRepository(root).save(phase)
        service = CoreService(root)
        if with_legacy:
            self._seed_legacy_world_knowledge(
                root / "runs" / "exp-novo" / "world-knowledge.sqlite3"
            )
            refused = service.handle("experiments.create", {
                "experiment_id": "exp-novo",
                "phase_id": phase.phase_id,
                "population_size": 2,
                "seed": 7,
                "max_steps_per_episode": 10,
            })
            self.assertFalse(refused["ok"], refused)
        created = service.handle("experiments.create", {
            "experiment_id": "exp-legit",
            "phase_id": phase.phase_id,
            "population_size": 2,
            "seed": 7,
            "max_steps_per_episode": 10,
        })
        self.assertTrue(created["ok"], created)
        ran = service.handle("experiments.run_generation", {
            "experiment_id": "exp-legit",
        })
        self.assertTrue(ran["ok"], ran)
        history = service.handle("experiments.history", {
            "experiment_id": "exp-legit",
        })
        self.assertTrue(history["ok"], history)
        generation = service._experiments.read_generation("exp-legit", 0)
        individuals = [
            (
                item["member_id"],
                item["score"],
                item["status"],
                item["new_discoveries"],
                item["known_discoveries"],
                item["collective_communication"]["messages_received"],
            )
            for item in generation["individuals"]
        ]
        return {
            "cycle": ran["result"]["cycle"],
            "history": history["result"],
            "individuals": individuals,
        }

    # -- grupo C (negativo): não existe migração ----------------------------

    def test_f317_no_migration_mechanism_exists(self):
        """C-neg-1 — não existe nenhum mecanismo AUTOMÁTICO capaz de
        reetiquetar um banco legado com um namespace novo.

        Enumeração exaustiva: (1) o nome do flag removido não ocorre em
        ``src/``; (2) o construtor não aceita nenhum parâmetro de
        adoção/migração/legado; (3) as únicas escritas de ``experiment_id``
        em ``world_knowledge_metadata`` em todo o ``src/`` são o INSERT
        canónico (caso sem histórico) e o INSERT da ferramenta de operador
        (sempre acompanhado da marca de adoção, nunca no fluxo gerenciado);
        (4) nenhum ficheiro de migração/CLI toca em conhecimento do mundo,
        excepto a ferramenta de operador sancionada; (5) nenhuma variável
        de ambiente é lida nos dois módulos da porta de namespace.
        """
        repo_root = Path(__file__).resolve().parent.parent
        src_root = repo_root / "src"
        python_files = sorted(src_root.rglob("*.py"))
        self.assertGreater(len(python_files), 0)

        # (1) O flag removido não existe em nenhum código de produção.
        flag_hits = [
            path for path in python_files
            if "allow_legacy_namespace_adoption" in path.read_text(encoding="utf-8")
        ]
        self.assertEqual(flag_hits, [])

        # (2) O construtor não aceita parâmetro de adoção/migração/legado.
        parameters = inspect.signature(WorldKnowledgeMemory.__init__).parameters
        adoption_like = [
            name for name in parameters
            if any(word in name for word in ("adopt", "migrat", "legacy"))
        ]
        self.assertEqual(adoption_like, [])

        # (3) Escritas de experiment_id em world_knowledge_metadata: desde
        # a Fase I (D-5) são exactamente DUAS — o INSERT canónico (só
        # executa quando não há histórico: a guarda de
        # _ensure_experiment_namespace recusa antes, com histórico) e o
        # INSERT da ferramenta de operador, que só executa na mesma
        # transação que grava a marca de adoção, sobre um ficheiro novo, e
        # nunca é chamado pelo fluxo gerenciado. Qualquer terceira escrita
        # é um novo caminho de adoção e faz este teste falhar.
        # O INSERT canónico ocupa duas linhas de string (a segunda traz o
        # ON CONFLICT); por isso cada ocorrência regista a linha e a seguinte.
        writes = []
        for path in python_files:
            lines = path.read_text(encoding="utf-8").splitlines()
            for index, line in enumerate(lines):
                if (
                    "world_knowledge_metadata" in line
                    and "experiment_id" in line
                    and any(
                        keyword in line
                        for keyword in ("INSERT", "UPDATE", "DELETE")
                    )
                ):
                    following = lines[index + 1] if index + 1 < len(lines) else ""
                    writes.append((
                        str(path.relative_to(repo_root)),
                        line.strip() + " " + following.strip(),
                    ))
        self.assertEqual(len(writes), 2, writes)
        by_path = {path: line for path, line in writes}
        self.assertEqual(
            sorted(by_path),
            [
                "src/neural_link_game/lab/migrate_world_knowledge.py",
                "src/neural_link_game/memory/world_knowledge.py",
            ],
        )
        self.assertIn(
            "INSERT INTO world_knowledge_metadata",
            by_path["src/neural_link_game/memory/world_knowledge.py"],
        )
        self.assertIn(
            "ON CONFLICT",
            by_path["src/neural_link_game/memory/world_knowledge.py"],
        )
        self.assertIn(
            "INSERT INTO world_knowledge_metadata",
            by_path["src/neural_link_game/lab/migrate_world_knowledge.py"],
        )
        # A ferramenta de operador grava sempre a marca de adoção junto com
        # o carimbo — nunca um carimbo isolado.
        operator_text = (
            repo_root
            / "src/neural_link_game/lab/migrate_world_knowledge.py"
        ).read_text(encoding="utf-8")
        self.assertIn("namespace_adoption", operator_text)
        self.assertIn('"source": "operator-migration"', operator_text)

        # (4) Nenhum caminho de migração toca em conhecimento do mundo,
        # excepto a ferramenta de operador sancionada: nenhum ficheiro que
        # menciona migração abre, constrói ou escreve num banco de
        # conhecimento do mundo (ficheiro, tabela de metadata ou construção
        # de WorldKnowledgeMemory), com a única excepção da ferramenta de
        # operador (que é o caminho explícito do D-5, fora do fluxo
        # gerenciado). As 4 menções restantes a ``WorldKnowledgeMemory`` em
        # ``collective_memory.py`` (:31, :176, :237, :307) são
        # comentários/docstrings que o citam como comparação de desenho —
        # verificadas por inspeção, não são código que toque num banco de
        # conhecimento do mundo.
        migration_files = [
            path for path in python_files
            if "migrat" in path.read_text(encoding="utf-8").lower()
        ]
        self.assertGreater(len(migration_files), 0)
        touching_world_knowledge = []
        for path in migration_files:
            text = path.read_text(encoding="utf-8")
            if (
                "world-knowledge.sqlite3" in text
                or "world_knowledge_metadata" in text
                or "WorldKnowledgeMemory(" in text
            ):
                touching_world_knowledge.append(str(path.relative_to(repo_root)))
        self.assertEqual(
            touching_world_knowledge,
            ["src/neural_link_game/lab/migrate_world_knowledge.py"],
        )
        scripts = sorted((repo_root / "scripts").glob("*.py"))
        for path in scripts:
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("world-knowledge", text)
            self.assertNotIn("world_knowledge", text)

        # (5) Nenhuma variável de ambiente é lida nos módulos da porta.
        for module in (world_knowledge_module, core_service_module):
            source = inspect.getsource(module)
            self.assertNotIn("allow_legacy_namespace_adoption", source)
            self.assertNotIn("getenv", source)
            self.assertNotIn("environ", source)
        self.assertNotIn(
            "allow_legacy_namespace_adoption",
            inspect.getsource(CoreService._new_session),
        )

    def test_f317_copy_to_isolated_directory_does_not_launder_provenance(self):
        """C-neg-2 — copiar manualmente um banco legado com histórico para um
        diretório isolado de outro experimento NÃO "lava" a proveniência:
        a abertura continua recusada. A proveniência viaja com o arquivo,
        não com o diretório onde ele está.
        """
        source_path = self.root / "legado-original.sqlite3"
        message_id = self._seed_legacy_world_knowledge(source_path)

        # (a) Diretório isolado, fora de runs/: abertura direta recusada.
        isolated = self.root / "isolado" / "world-knowledge.sqlite3"
        isolated.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source_path, isolated)
        with self.assertRaisesRegex(ValueError, "retroativamente"):
            WorldKnowledgeMemory(isolated, experiment_id="exp-outro")
        gc.collect()
        self.assertIsNone(self._stamp_of(isolated))

        # (b) Dentro do diretório runs/ de outro experimento, como arquivo
        # avulso (não o caminho gerenciado): abertura direta recusada na
        # mesma, com o id desse outro experimento.
        spare = self.root / "runs" / "exp-outro" / "copia-legada.sqlite3"
        spare.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source_path, spare)
        with self.assertRaisesRegex(ValueError, "retroativamente"):
            WorldKnowledgeMemory(spare, experiment_id="exp-outro")
        gc.collect()
        self.assertIsNone(self._stamp_of(spare))

        # O original continua intacto e legível sem identidade.
        reopened = WorldKnowledgeMemory(source_path)
        try:
            self.assertEqual(
                [message["message_id"] for message in reopened.read_messages(
                    map_id=LEGACY_MAP, reader_id="reader"
                )],
                [message_id],
            )
        finally:
            reopened.close()

    def test_f317_copied_database_under_runs_is_refused_by_create_and_resume(self):
        """C-neg-3 — um banco com histórico COPIADO para
        ``runs/<novo-exp>/world-knowledge.sqlite3`` continua recusado em
        create e resume. A cópia manual não é um caminho de migração.
        """
        source_path = self.root / "legado-original.sqlite3"
        message_id = self._seed_legacy_world_knowledge(source_path)

        # Create sobre a cópia: recusado, sem sessão, sem carimbo.
        target_id = "exp-novo"
        target_path = self.root / "runs" / target_id / "world-knowledge.sqlite3"
        target_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source_path, target_path)
        created = self.service.handle("experiments.create", {
            "experiment_id": target_id,
            "phase_id": self.phase.phase_id,
            "population_size": 2,
            "seed": 31,
            "max_steps_per_episode": 10,
        })
        self.assertFalse(created["ok"], created)
        self.assertEqual(created["error"]["type"], "ValueError")
        self.assertIn("retroativamente", created["error"]["message"])
        self.assertNotIn(target_id, self.service._sessions)
        self.assertIsNone(self._stamp_of(target_path))

        # Resume sobre a cópia: montar um experimento legítimo com checkpoint
        # íntegro e depois substituir o seu banco pela cópia do legado.
        resume_id = "exp-copia"
        self._create_legitimate(self.service, resume_id, seed=32)
        ran = self.service.handle("experiments.run_generation", {
            "experiment_id": resume_id,
        })
        self.assertTrue(ran["ok"], ran)
        self.service._sessions[resume_id].world_knowledge.close()
        finished = self.service.handle("experiments.finish", {
            "experiment_id": resume_id,
        })
        self.assertTrue(finished["ok"], finished)
        resume_path = self.root / "runs" / resume_id / "world-knowledge.sqlite3"
        self._checkpoint(resume_path)
        resume_path.write_bytes(source_path.read_bytes())
        self.assertIsNone(self._stamp_of(resume_path))

        restarted = CoreService(self.root)
        resumed = restarted.handle("experiments.resume", {
            "experiment_id": resume_id,
            "phase_id": self.phase.phase_id,
            "seed": 32,
        })
        self.assertFalse(resumed["ok"], resumed)
        self.assertEqual(resumed["error"]["type"], "ValueError")
        self.assertIn("retroativamente", resumed["error"]["message"])
        self.assertNotIn(resume_id, restarted._sessions)
        self.assertIsNone(self._stamp_of(resume_path))

        # A recusa não destrói o histórico copiado.
        reopened = WorldKnowledgeMemory(target_path)
        try:
            self.assertEqual(
                [message["message_id"] for message in reopened.read_messages(
                    map_id=LEGACY_MAP, reader_id="reader"
                )],
                [message_id],
            )
        finally:
            reopened.close()

    # -- grupo D: contaminação ----------------------------------------------

    def test_f317_new_experiment_cannot_read_legacy_history(self):
        """D-1 — um experimento novo NÃO consegue ler o histórico legado como
        conhecimento próprio: o create é recusado e nenhuma sessão gerenciada
        é criada sobre ele. A recusa não destrói o histórico (que continua
        legível sem identidade, como permite a política aditiva).
        """
        legacy_path = self.root / "runs" / "exp-novo" / "world-knowledge.sqlite3"
        message_id = self._seed_legacy_world_knowledge(legacy_path)

        created = self.service.handle("experiments.create", {
            "experiment_id": "exp-novo",
            "phase_id": self.phase.phase_id,
            "population_size": 2,
            "seed": 7,
            "max_steps_per_episode": 10,
        })
        self.assertFalse(created["ok"], created)
        self.assertEqual(created["error"]["type"], "ValueError")
        self.assertIn("retroativamente", created["error"]["message"])
        self.assertNotIn("exp-novo", self.service._sessions)
        status = self.service.handle("experiments.status", {
            "experiment_id": "exp-novo",
        })
        self.assertTrue(status["ok"], status)
        self.assertFalse(status["result"]["active"])

        # Nenhuma sessão gerenciada serve o histórico: o único acesso que
        # resta é a leitura direta sem identidade (uso legado, sem namespace).
        reopened = WorldKnowledgeMemory(legacy_path)
        try:
            self.assertEqual(
                [message["message_id"] for message in reopened.read_messages(
                    map_id=LEGACY_MAP, reader_id="reader"
                )],
                [message_id],
            )
            cell = reopened.get_cell_knowledge(
                map_id=LEGACY_MAP, cell_x=LEGACY_CELL[0], cell_y=LEGACY_CELL[1]
            )
            self.assertIsNotNone(cell)
            self.assertEqual(cell["attributes"]["color"]["value"], "green")
        finally:
            reopened.close()

    def test_f317_reuse_attempt_does_not_stamp_legacy_database(self):
        """D-2 — o banco NÃO recebe namespace novo por adoção automática:
        ``world_knowledge_metadata`` continua sem ``experiment_id`` após a
        tentativa de reutilização (create recusado e resume recusado), e os
        bytes do arquivo não mudam.
        """
        legacy_path = self.root / "runs" / "exp-novo" / "world-knowledge.sqlite3"
        self._seed_legacy_world_knowledge(legacy_path)
        before = self._sha256(legacy_path)
        self.assertIsNone(self._stamp_of(legacy_path))

        created = self.service.handle("experiments.create", {
            "experiment_id": "exp-novo",
            "phase_id": self.phase.phase_id,
            "population_size": 2,
            "seed": 7,
            "max_steps_per_episode": 10,
        })
        self.assertFalse(created["ok"], created)
        gc.collect()
        self.assertIsNone(self._stamp_of(legacy_path))
        self.assertEqual(self._sha256(legacy_path), before)

        restarted = CoreService(self.root)
        resumed = restarted.handle("experiments.resume", {
            "experiment_id": "exp-novo",
            "phase_id": self.phase.phase_id,
            "seed": 7,
        })
        self.assertFalse(resumed["ok"], resumed)
        self.assertNotIn("exp-novo", restarted._sessions)
        gc.collect()
        self.assertIsNone(self._stamp_of(legacy_path))
        self.assertEqual(self._sha256(legacy_path), before)
        with sqlite3.connect(legacy_path) as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT COUNT(*) FROM world_knowledge_metadata "
                    "WHERE key='experiment_id'"
                ).fetchone()[0],
                0,
            )

    def test_f317_legitimate_experiment_sees_no_legacy_knowledge(self):
        """D-3 — nenhum indivíduo recebe conhecimento indevido por herança,
        memória coletiva ou consulta indireta.

        Montagem: banco legado presente (com armadilha de mesmo mapa),
        reutilização tentada e recusada, e depois um experimento legítimo
        novo executa 1 geração curta. Verificações, cada uma com asserção
        própria: (1) consultas diretas à memória do experimento legítimo
        não veem nada do legado; (2) o banco legítimo não contém nenhuma
        linha legada (SQLite direto); (3) o registro da geração não contém
        nenhum identificador legado (nenhuma descoberta/crédito deriva das
        células legadas); (4) o conhecimento herdado da geração seguinte
        deriva só de membros legítimos; (5) nenhuma mensagem coletiva chegou
        a nenhum indivíduo.
        """
        legacy_path = self.root / "runs" / "exp-novo" / "world-knowledge.sqlite3"
        self._seed_legacy_world_knowledge(legacy_path)
        refused = self.service.handle("experiments.create", {
            "experiment_id": "exp-novo",
            "phase_id": self.phase.phase_id,
            "population_size": 2,
            "seed": 7,
            "max_steps_per_episode": 10,
        })
        self.assertFalse(refused["ok"], refused)

        self._create_legitimate(self.service, "exp-legit", seed=7)
        ran = self.service.handle("experiments.run_generation", {
            "experiment_id": "exp-legit",
        })
        self.assertTrue(ran["ok"], ran)
        session = self.service._sessions["exp-legit"]
        member_id = session.population.members[0].member_id
        memory = session.world_knowledge

        # (1) Consultas diretas à memória do experimento legítimo.
        self.assertEqual(
            memory.read_messages(map_id=LEGACY_MAP, reader_id=member_id), ()
        )
        self.assertEqual(
            memory.read_recent_messages(map_id=LEGACY_MAP, reader_id=member_id), ()
        )
        self.assertIsNone(memory.get_cell_knowledge(
            map_id=LEGACY_MAP, cell_x=LEGACY_CELL[0], cell_y=LEGACY_CELL[1]
        ))
        self.assertEqual(
            memory.get_known_cells(map_id=LEGACY_MAP, reader_id=member_id), ()
        )
        same_map_messages = memory.read_messages(
            map_id=self.phase_map_id, reader_id=member_id
        )
        self.assertEqual(
            [message for message in same_map_messages
             if message["sender_id"] == LEGACY_AGENT],
            [],
        )
        self.assertEqual(
            [message for message in same_map_messages
             if LEGACY_MARKER in json.dumps(message["payload"])],
            [],
        )
        same_map_cell = memory.get_cell_knowledge(
            map_id=self.phase_map_id, cell_x=LEGACY_CELL[0], cell_y=LEGACY_CELL[1]
        )
        if same_map_cell is not None:
            legacy_rows = [
                item for item in same_map_cell.get("history", [])
                if item["individual_id"] == LEGACY_AGENT
            ]
            self.assertEqual(legacy_rows, [])

        # (2) O banco legítimo não contém nenhuma linha legada (SQLite direto).
        legit_path = self.root / "runs" / "exp-legit" / "world-knowledge.sqlite3"
        self.assertEqual(self._stamp_of(legit_path), "exp-legit")
        memory.close()
        with sqlite3.connect(legit_path) as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT COUNT(*) FROM cell_observations "
                    "WHERE individual_id=?", (LEGACY_AGENT,)
                ).fetchone()[0], 0,
            )
            self.assertEqual(
                connection.execute(
                    "SELECT COUNT(*) FROM cell_observations WHERE map_id=?",
                    (LEGACY_MAP,),
                ).fetchone()[0], 0,
            )
            self.assertEqual(
                connection.execute(
                    "SELECT COUNT(*) FROM collective_messages WHERE sender_id=?",
                    (LEGACY_AGENT,),
                ).fetchone()[0], 0,
            )
            self.assertEqual(
                connection.execute(
                    "SELECT COUNT(*) FROM collective_messages WHERE map_id=?",
                    (LEGACY_MAP,),
                ).fetchone()[0], 0,
            )
            self.assertEqual(
                connection.execute(
                    "SELECT COUNT(*) FROM collective_messages "
                    "WHERE payload_json LIKE ?",
                    (f"%{LEGACY_MARKER}%",),
                ).fetchone()[0], 0,
            )

        # (3) O registro da geração não contém nenhum identificador legado:
        # nenhuma descoberta ou crédito deriva das células legadas.
        generation = self.service._experiments.read_generation("exp-legit", 0)
        blob = json.dumps(generation, sort_keys=True)
        for marker in (LEGACY_MARKER, LEGACY_AGENT, LEGACY_EPISODE, LEGACY_MAP):
            self.assertNotIn(marker, blob)

        # (4) O conhecimento herdado da geração seguinte deriva só de
        # membros legítimos (nenhuma herança do agente legado).
        for member in session.population.members:
            for item in member.episode.inherited_knowledge:
                self.assertNotEqual(item.original_source_id, LEGACY_AGENT)
                self.assertNotIn("legacy", item.knowledge_key)
                self.assertNotIn("legacy", json.dumps(item.payload))

        # (5) Nenhuma mensagem coletiva chegou a nenhum indivíduo.
        for individual in generation["individuals"]:
            self.assertEqual(
                individual["collective_communication"]["messages_received"], 0
            )

    def test_f317_reuse_attempt_does_not_change_legitimate_experiment(self):
        """D-4 — a tentativa de reutilização NÃO altera pontuação, seleção,
        comportamento ou decisões do experimento legítimo: a impressão
        comportamental (ciclo + histórico + resumo por indivíduo) do
        tratamento (banco legado presente + create recusado) é idêntica à
        do controle (nenhum banco legado presente), com os mesmos parâmetros
        e a mesma semente.
        """
        with tempfile.TemporaryDirectory() as treatment_dir, \
                tempfile.TemporaryDirectory() as control_dir:
            treatment = self._run_legitimate_fingerprint(
                Path(treatment_dir), with_legacy=True
            )
            control = self._run_legitimate_fingerprint(
                Path(control_dir), with_legacy=False
            )
        self.assertEqual(treatment["cycle"], control["cycle"])
        self.assertEqual(treatment["history"], control["history"])
        self.assertEqual(treatment["individuals"], control["individuals"])

    def test_f317_explicit_migration_preserves_origin(self):
        """D-5 — a migração explícita válida conserva a origem dos registos.

        Fase I: a migração explícita existe
        (``neural_link_game.lab.migrate_world_knowledge``) e o seu teste de
        contaminação associado prova que a origem é conservada — lendo os
        registos migrados (mensagem e células, incluindo a armadilha de
        mesmo mapa) e a marca de proveniência. Substitui o teste pulado da
        Fase F (``..._NOT_TESTABLE``): a lacuna está fechada.
        """
        source_path = self.root / "legado-original.sqlite3"
        message_id = self._seed_legacy_world_knowledge(source_path)
        source_sha = self._sha256(source_path)
        snapshot_sha = hashlib.sha256(
            ProjectBackup._read_consistent_bytes(source_path)
        ).hexdigest()
        with sqlite3.connect(source_path) as connection:
            source_counts = {
                row[0]: connection.execute(
                    f"SELECT COUNT(*) FROM \"{row[0]}\""
                ).fetchone()[0]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master "
                    "WHERE type='table' AND name NOT LIKE 'sqlite_%'"
                )
            }
        self.assertIsNone(self._stamp_of(source_path))

        destination = (
            self.root / "runs" / "exp-migrado" / "world-knowledge.sqlite3"
        )
        result = migrate_world_knowledge(
            source_path, destination,
            target_experiment_id="exp-migrado",
            source_experiment_id="exp-antigo",
            operator="operador-teste",
            operator_note="preservar run antiga",
        )
        self.assertFalse(result.already_migrated)
        self.assertEqual(result.sha256_before, snapshot_sha)

        # A origem fica intacta e o destino ganha só carimbo + marca.
        self.assertEqual(self._sha256(source_path), source_sha)
        self.assertIsNone(self._stamp_of(source_path))
        self.assertEqual(self._stamp_of(destination), "exp-migrado")
        with sqlite3.connect(destination) as connection:
            destination_counts = {
                row[0]: connection.execute(
                    f"SELECT COUNT(*) FROM \"{row[0]}\""
                ).fetchone()[0]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master "
                    "WHERE type='table' AND name NOT LIKE 'sqlite_%'"
                )
            }
            metadata = {
                str(row[0]): str(row[1])
                for row in connection.execute(
                    "SELECT key, value FROM world_knowledge_metadata"
                )
            }
        for table, count in source_counts.items():
            if table == "world_knowledge_metadata":
                self.assertEqual(destination_counts[table], count + 2)
            else:
                self.assertEqual(destination_counts[table], count, table)

        # A marca de proveniência: origem declarada, hashes, operador.
        mark = json.loads(metadata["namespace_adoption"])
        self.assertEqual(mark["source"], "operator-migration")
        self.assertEqual(mark["source_experiment_id"], "exp-antigo")
        self.assertEqual(mark["target_experiment_id"], "exp-migrado")
        self.assertEqual(mark["sha256_before"], snapshot_sha)
        self.assertEqual(mark["operator"], "operador-teste")

        # Os registos migrados conservam a origem: mesma mensagem, mesmo
        # remetente, mesmo marcador, mesma célula — incluindo a armadilha
        # de mesmo mapa.
        migrated = WorldKnowledgeMemory(
            destination, experiment_id="exp-migrado"
        )
        try:
            messages = migrated.read_messages(
                map_id=LEGACY_MAP, reader_id="reader"
            )
            self.assertEqual(
                [message["message_id"] for message in messages],
                [message_id],
            )
            self.assertEqual(messages[0]["sender_id"], LEGACY_AGENT)
            self.assertEqual(
                messages[0]["payload"], {"finding": LEGACY_MARKER}
            )
            cell = migrated.get_cell_knowledge(
                map_id=LEGACY_MAP, cell_x=LEGACY_CELL[0],
                cell_y=LEGACY_CELL[1],
            )
            self.assertIsNotNone(cell)
            self.assertEqual(cell["attributes"]["color"]["value"], "green")
            same_map_messages = migrated.read_messages(
                map_id=self.phase_map_id, reader_id="reader"
            )
            self.assertEqual(
                [message for message in same_map_messages
                 if message["sender_id"] == LEGACY_AGENT],
                [message for message in same_map_messages
                 if LEGACY_MARKER in json.dumps(message["payload"])],
            )
            self.assertGreater(len(same_map_messages), 0)
        finally:
            migrated.close()

        # O banco migrado é aceite pelo fluxo gerenciado como banco
        # legítimo do experimento de destino.
        created = self.service.handle("experiments.create", {
            "experiment_id": "exp-migrado",
            "phase_id": self.phase.phase_id,
            "population_size": 2,
            "seed": 7,
            "max_steps_per_episode": 10,
        })
        self.assertTrue(created["ok"], created)
        ran = self.service.handle("experiments.run_generation", {
            "experiment_id": "exp-migrado",
        })
        self.assertTrue(ran["ok"], ran)


if __name__ == "__main__":
    unittest.main()
