from enum import Enum, auto


class Estado(Enum):
    MAPEAR = auto()
    RONDA = auto()
    INVESTIGAR = auto()
    AVISAR = auto()
    PERSEGUIR = auto()
    VOLVER_A_BASE = auto()


def main():
    print("Vigilante de museo: estructura inicial")


if __name__ == "__main__":
    main()
