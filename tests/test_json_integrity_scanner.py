"""Scanner de integridade de projetos: JSON corrompido, não finito, SQLite e caminhos."""

import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from neural_link_game.examples.reference_maps import create_simple_route_phase
from neural_link_game.persistence.integrity import JsonIntegrityScanner
from neural_link_game.persistence.phase_codec import encode_phase


class ScannerTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        for name in ("phases", "generations", "knowledge"):
            (self.root / name).mkdir()
        self.scanner = JsonIntegrityScanner(self.root)

    def _codes(self, report) -> dict[str, str]:
        return {issue.path: issue.code for issue in report.issues}

    def test_empty_project_is_valid(self) -> None:
        report = self.scanner.scan()
        self.assertTrue(report.is_valid)
        self.assertEqual(report.checked_files, 0)

    def test_valid_files_pass(self) -> None:
        (self.root / "generations" / "g.json").write_text(json.dumps({"a": 1.5}), encoding="utf-8")
        (self.root / "phases" / "p.json").write_text(encode_phase(create_simple_route_phase()), encoding="utf-8")
        report = self.scanner.scan()
        self.assertTrue(report.is_valid, report.issues)
        self.assertEqual(report.checked_files, 2)

    def test_syntax_error_reports_position_and_other_files_still_checked(self) -> None:
        (self.root / "generations" / "bad.json").write_text('{"a": ', encoding="utf-8")
        (self.root / "generations" / "good.json").write_text("{}", encoding="utf-8")
        report = self.scanner.scan()
        self.assertEqual(report.checked_files, 2)
        issue = report.issues[0]
        self.assertEqual(issue.code, "json.syntax")
        self.assertIn("Linha 1", issue.message)

    def test_non_finite_numbers_are_flagged(self) -> None:
        (self.root / "generations" / "n.json").write_text('{"a": [1, NaN]}', encoding="utf-8")
        (self.root / "generations" / "i.json").write_text('{"a": {"b": Infinity}}', encoding="utf-8")
        report = self.scanner.scan()
        self.assertEqual(set(self._codes(report).values()), {"json.value"})
        self.assertEqual(len(report.issues), 2)

    def test_invalid_utf8_is_a_read_issue(self) -> None:
        (self.root / "knowledge" / "k.json").write_bytes(b"\xff\xfe\x00")
        self.assertEqual(list(self._codes(self.scanner.scan()).values()), ["file.read"])

    def test_semantically_invalid_phase_is_flagged(self) -> None:
        phase = json.loads(encode_phase(create_simple_route_phase()))
        phase["payload"]["objectives"]["objectives"][0]["target_entity_id"] = "ghost"
        (self.root / "phases" / "p.json").write_text(json.dumps(phase), encoding="utf-8")
        report = self.scanner.scan()
        self.assertEqual(self._codes(report), {str(Path("phases") / "p.json"): "json.value"})

    def test_sqlite_ok_and_corrupt(self) -> None:
        good = self.root / "knowledge" / "ok.db"
        connection = sqlite3.connect(good)
        connection.execute("CREATE TABLE t (x INTEGER)")
        connection.commit(); connection.close()
        self.assertTrue(self.scanner.scan().is_valid)
        (self.root / "knowledge" / "broken.sqlite").write_bytes(b"not a database at all" * 50)
        report = self.scanner.scan()
        self.assertEqual(len(report.issues), 1)
        self.assertEqual(report.issues[0].path, str(Path("knowledge") / "broken.sqlite"))
        self.assertEqual(report.issues[0].code, "sqlite.error")

    def test_corrupt_sqlite_does_not_stop_files_checked_after_it(self) -> None:
        (self.root / "knowledge" / "a_broken.sqlite").write_bytes(b"not a database at all" * 50)
        (self.root / "knowledge" / "b_ok.db").write_bytes(b"")  # vazio é um SQLite válido
        (self.root / "knowledge" / "c_bad.json").write_text('{"a": ', encoding="utf-8")
        (self.root / "knowledge" / "d_broken.db").write_bytes(b"\x00garbage" * 80)
        report = self.scanner.scan()
        self.assertEqual(report.checked_files, 4)
        self.assertEqual(self._codes(report), {
            str(Path("knowledge") / "a_broken.sqlite"): "sqlite.error",
            str(Path("knowledge") / "c_bad.json"): "json.syntax",
            str(Path("knowledge") / "d_broken.db"): "sqlite.error",
        })

    def test_unexpected_error_is_not_swallowed(self) -> None:
        (self.root / "knowledge" / "x.db").write_bytes(b"")
        from unittest import mock
        with mock.patch.object(JsonIntegrityScanner, "_check_sqlite", side_effect=RuntimeError("bug")):
            with self.assertRaises(RuntimeError):
                self.scanner.scan()

    def test_logical_sqlite_failures_use_their_own_code_and_scan_continues(self) -> None:
        knowledge = self.root / "knowledge"
        fk = sqlite3.connect(knowledge / "a_fk.db")
        fk.executescript(
            "CREATE TABLE a(id INTEGER PRIMARY KEY);"
            "CREATE TABLE b(a_id INTEGER REFERENCES a(id));INSERT INTO b VALUES(99);")
        fk.commit(); fk.close()
        memory = sqlite3.connect(knowledge / "b_memory.db")
        memory.executescript(
            "CREATE TABLE memory_metadata(k);CREATE TABLE discoveries(x);"
            "CREATE TABLE discovery_evidence(y);")
        memory.commit(); memory.close()
        (knowledge / "c_bad.json").write_text('{"a": ', encoding="utf-8")
        report = self.scanner.scan()
        self.assertEqual(report.checked_files, 3)
        self.assertEqual(self._codes(report), {
            str(Path("knowledge") / "a_fk.db"): "sqlite.logic",
            str(Path("knowledge") / "b_memory.db"): "sqlite.logic",
            str(Path("knowledge") / "c_bad.json"): "json.syntax",
        })
        messages = {issue.path: issue.message for issue in report.issues}
        self.assertIn("chave estrangeira", messages[str(Path("knowledge") / "a_fk.db")])
        self.assertIn("memória coletiva", messages[str(Path("knowledge") / "b_memory.db")])

    def test_index_inconsistent_with_table_is_a_logic_failure(self) -> None:
        path = self.root / "knowledge" / "idx.db"
        connection = sqlite3.connect(path)
        connection.executescript(
            "CREATE TABLE t(id INTEGER PRIMARY KEY, v TEXT);CREATE INDEX i ON t(v);")
        connection.executemany("INSERT INTO t(v) VALUES(?)", [(f"valor-{n:03d}",) for n in range(50)])
        connection.commit(); connection.close()
        data = path.read_bytes()
        offset = data.index(b"valor-025")  # altera só uma das cópias (tabela ou índice)
        path.write_bytes(data[:offset] + b"valor-Z25" + data[offset + 9:])
        (issue,) = self.scanner.scan().issues
        self.assertEqual(issue.code, "sqlite.logic")
        self.assertIn("integrity_check", issue.message)

    def test_semantic_phase_failure_keeps_json_value_code(self) -> None:
        phase = json.loads(encode_phase(create_simple_route_phase()))
        phase["payload"]["objectives"]["objectives"][0]["target_entity_id"] = "ghost"
        (self.root / "phases" / "p.json").write_text(json.dumps(phase), encoding="utf-8")
        self.assertEqual(list(self._codes(self.scanner.scan()).values()), ["json.value"])

    def test_sha256_matches_and_rejects_outside_or_missing(self) -> None:
        import hashlib
        (self.root / "generations" / "g.json").write_bytes(b"{}")
        self.assertEqual(self.scanner.sha256("generations/g.json"), hashlib.sha256(b"{}").hexdigest())
        with self.assertRaises(FileNotFoundError):
            self.scanner.sha256("generations/none.json")
        with self.assertRaises(ValueError):
            self.scanner.sha256("../outside.json")

    def test_scan_rejects_directory_outside_project(self) -> None:
        with self.assertRaises(ValueError):
            self.scanner.scan(directories=("../",))


if __name__ == "__main__":
    unittest.main()
