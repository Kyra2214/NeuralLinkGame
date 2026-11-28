"""Fluxos pseudoaleatórios nomeados e reproduzíveis."""

import hashlib
import random


class RandomStreamFactory:
    """Cria fluxos independentes derivados de uma semente raiz.

    O nome do fluxo é convertido por BLAKE2, evitando depender do hash()
    aleatório entre processos do Python.
    """

    def __init__(self, seed: int) -> None:
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise TypeError("seed deve ser um número inteiro.")
        self._seed = seed

    @property
    def seed(self) -> int:
        return self._seed

    def create_stream(self, name: str) -> random.Random:
        if not name or not name.strip():
            raise ValueError("O nome do fluxo não pode ser vazio.")
        material = f"{self._seed}:{name}".encode("utf-8")
        digest = hashlib.blake2b(material, digest_size=16).digest()
        stream_seed = int.from_bytes(digest, byteorder="big", signed=False)
        return random.Random(stream_seed)
