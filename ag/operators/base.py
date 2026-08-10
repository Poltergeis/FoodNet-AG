from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..models import Individuo, Pedido, Repartidor
    from ..config import ConfigAG


class EmparejamientoBase(ABC):
    @abstractmethod
    def emparejar(self, individuos: list["Individuo"]) -> list[tuple["Individuo", "Individuo"]]:
        """
        Agrupa la población en parejas para la cruza.
        Retorna lista de tuplas (padre1, padre2).
        """


class CruzaBase(ABC):
    @abstractmethod
    def cruzar(
        self,
        padre1_genoma: list[list[str]],
        padre1_despachos: list[int],
        padre2_genoma: list[list[str]],
        padre2_despachos: list[int],
        n_repartidores: int,
    ) -> tuple[list[list[str]], list[int], list[list[str]], list[int]]:
        """
        Aplica el operador de cruza sobre dos individuos.
        Retorna (genoma_h1, despachos_h1, genoma_h2, despachos_h2).
        """


class MutacionBase(ABC):
    @abstractmethod
    def mutar(
        self,
        genoma: list[list[str]],
        despachos: list[int],
        config: "ConfigAG",
    ) -> tuple[list[list[str]], list[int], int, int]:
        """
        Aplica el operador de mutación sobre un individuo.
        Retorna (nuevo_genoma, nuevos_despachos, posicion_plana_1, posicion_plana_2).
        """


class AptitudBase(ABC):
    @abstractmethod
    def calcular_metricas_brutas(
        self,
        individuo: "Individuo",
        pedidos: list["Pedido"],
        repartidores: list["Repartidor"],
        matriz_distancias: list[list[float]],
        config: "ConfigAG",
    ) -> None:
        """
        Calcula y asigna las métricas brutas del individuo (distancia_total,
        retraso_total, equilibrio_carga, es_valido) sin aplicar normalización.
        Modifica el individuo in-place.
        """

    @abstractmethod
    def normalizar_y_asignar_fitness(
        self,
        individuos: list["Individuo"],
        config: "ConfigAG",
    ) -> None:
        """
        Aplica normalización dinámica sobre la población completa y asigna
        el fitness a cada individuo. Modifica los individuos in-place.
        Requiere que calcular_metricas_brutas ya haya sido llamado.
        """
