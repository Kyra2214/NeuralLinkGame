from __future__ import annotations

import os

import pytest

from neural_link_game.persistence.atomic_publish import link_or_copy_no_overwrite


def test_publishes_with_link_when_available(tmp_path):
    source = tmp_path / "a.tmp"
    source.write_bytes(b"dados")
    target = tmp_path / "a.bin"
    link_or_copy_no_overwrite(source, target)
    assert target.read_bytes() == b"dados"


def test_falls_back_to_copy_without_os_link(tmp_path, monkeypatch):
    monkeypatch.delattr(os, "link", raising=False)
    source = tmp_path / "a.tmp"
    source.write_bytes(b"dados")
    target = tmp_path / "a.bin"
    link_or_copy_no_overwrite(source, target)
    assert target.read_bytes() == b"dados"


def test_never_overwrites_existing_target(tmp_path, monkeypatch):
    monkeypatch.delattr(os, "link", raising=False)
    source = tmp_path / "a.tmp"
    source.write_bytes(b"novo")
    target = tmp_path / "a.bin"
    target.write_bytes(b"antigo")
    with pytest.raises(FileExistsError):
        link_or_copy_no_overwrite(source, target)
    assert target.read_bytes() == b"antigo"
