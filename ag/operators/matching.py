import random
from .base import EmparejamientoBase
from ..models import Individuo


class EmparejamientoAzar(EmparejamientoBase):
    """
    Emparejamiento aleatorio sin preferencia por aptitud.
    Mezcla la población y forma parejas consecutivas.
    Si la población es impar, el último individuo no participa en esta generación.
    """

    def emparejar(self, individuos: list[Individuo]) -> list[tuple[Individuo, Individuo]]:
        mezclados = individuos.copy()
        random.shuffle(mezclados)
        parejas = []
        for i in range(0, len(mezclados) - 1, 2):
            parejas.append((mezclados[i], mezclados[i + 1]))
        return parejas
