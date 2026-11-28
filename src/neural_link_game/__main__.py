"""Entrada mínima executável do pacote."""

from neural_link_game import __version__


def main() -> int:
    print(f"NeuralLinkGame {__version__}")
    print("Fundação do projeto carregada. Engine, editor e cérebro ainda estão em implementação.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
