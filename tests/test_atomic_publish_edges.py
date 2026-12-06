"""Cobertura dos caminhos atômico e fallback de publicação sem sobrescrita."""

import os
import shutil

import pytest

from neural_link_game.persistence.atomic_publish import link_or_copy_no_overwrite


def test_link_permission_failure_falls_back_to_exclusive_copy(tmp_path, monkeypatch):
    source = tmp_path / "source.tmp"
    destination = tmp_path / "destination.bin"
    source.write_bytes(b"payload")

    def unavailable(*args):
        raise PermissionError("hard links indisponíveis")

    monkeypatch.setattr(os, "link", unavailable)
    link_or_copy_no_overwrite(source, destination)

    assert destination.read_bytes() == b"payload"
    assert source.read_bytes() == b"payload"


def test_link_failure_does_not_fallback_over_an_existing_destination(tmp_path, monkeypatch):
    source = tmp_path / "source.tmp"
    destination = tmp_path / "destination.bin"
    source.write_bytes(b"new")
    destination.write_bytes(b"old")

    def unavailable(*args):
        raise OSError("filesystem sem hard links")

    monkeypatch.setattr(os, "link", unavailable)
    with pytest.raises(FileExistsError):
        link_or_copy_no_overwrite(source, destination)

    assert destination.read_bytes() == b"old"


def test_link_file_exists_error_is_not_swallowed(tmp_path, monkeypatch):
    source = tmp_path / "source.tmp"
    destination = tmp_path / "destination.bin"
    source.write_bytes(b"new")
    destination.write_bytes(b"old")

    def already_exists(*args):
        raise FileExistsError(destination)

    monkeypatch.setattr(os, "link", already_exists)
    with pytest.raises(FileExistsError):
        link_or_copy_no_overwrite(source, destination)

    assert destination.read_bytes() == b"old"


def test_missing_source_does_not_leave_a_destination(tmp_path, monkeypatch):
    monkeypatch.delattr(os, "link", raising=False)
    source = tmp_path / "missing.tmp"
    destination = tmp_path / "destination.bin"

    with pytest.raises(FileNotFoundError):
        link_or_copy_no_overwrite(source, destination)

    assert not destination.exists()


def test_copy_failure_removes_the_partial_destination(tmp_path, monkeypatch):
    monkeypatch.delattr(os, "link", raising=False)
    source = tmp_path / "source.tmp"
    destination = tmp_path / "destination.bin"
    source.write_bytes(b"payload")

    def partial_then_fail(reader, writer):
        writer.write(reader.read(3))
        raise RuntimeError("falha durante a cópia")

    monkeypatch.setattr(shutil, "copyfileobj", partial_then_fail)
    with pytest.raises(RuntimeError, match="falha durante a cópia"):
        link_or_copy_no_overwrite(source, destination)

    assert not destination.exists()


def test_unsupported_link_operation_falls_back_to_copy(tmp_path, monkeypatch):
    source = tmp_path / "source.tmp"
    destination = tmp_path / "destination.bin"
    source.write_bytes(b"payload")

    def unsupported(*args):
        raise NotImplementedError("link não implementado")

    monkeypatch.setattr(os, "link", unsupported)
    link_or_copy_no_overwrite(source, destination)

    assert destination.read_bytes() == b"payload"


def test_fallback_fails_closed_when_atomic_noreplace_is_unavailable(
    tmp_path, monkeypatch
):
    from neural_link_game.persistence import atomic_publish

    monkeypatch.delattr(os, "link", raising=False)
    source = tmp_path / "source.tmp"
    destination = tmp_path / "destination.bin"
    source.write_bytes(b"payload")

    def unavailable(*args):
        raise NotImplementedError("renameat2 indisponível")

    monkeypatch.setattr(atomic_publish, "_rename_noreplace", unavailable)
    with pytest.raises(NotImplementedError, match="renameat2 indisponível"):
        link_or_copy_no_overwrite(source, destination)

    assert not destination.exists()
    assert list(tmp_path.glob("*.publishing")) == []


def test_fallback_atomic_rename_never_overwrites_existing_destination(tmp_path):
    from neural_link_game.persistence import atomic_publish

    source = tmp_path / "source.tmp"
    destination = tmp_path / "destination.bin"
    source.write_bytes(b"new")
    destination.write_bytes(b"old")

    with pytest.raises(FileExistsError):
        atomic_publish._rename_noreplace(source, destination)

    assert destination.read_bytes() == b"old"
