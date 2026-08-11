import random
from .base import EmparejamientoBase
from ..models import Individuo


class EmparejamientoAzar(EmparejamientoBase):
    def emparejar(self, individuos: list[Individuo]) -> list[tuple[Individuo, Individuo]]:
        mezclados = individuos.copy()
        random.shuffle(mezclados)
        parejas = []
        for i in range(0, len(mezclados) - 1, 2):
            parejas.append((mezclados[i], mezclados[i + 1]))
        return parejas
