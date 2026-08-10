from dataclasses import dataclass, field
from typing import Optional
import uuid


def _nuevo_id() -> str:
    return str(uuid.uuid4())[:8]


@dataclass
class Pedido:
    id: str
    idx_ubicacion: int       # índice en la matriz de distancias (0 = depósito)
    horario_prometido: float  # minutos desde t=0 en que debe llegar


@dataclass
class Repartidor:
    id: str
    idx: int                 # índice de este repartidor (orden en el genoma)
    velocidad_kmh: float     # velocidad promedio en km/h
    capacidad_max: int       # máximo número de pedidos
    tipo_vehiculo: str


@dataclass
class Individuo:
    genoma: list[list[str]]        # [[id_pedido, ...], ...] — una lista por repartidor
    generacion_nacimiento: int
    despachos: list[int] = field(default_factory=list)  # offset de salida en min por repartidor
    id: str = field(default_factory=_nuevo_id)
    fitness: Optional[float] = None
    edad: int = 0
    id_padre1: Optional[str] = None
    id_padre2: Optional[str] = None
    fue_mutado: bool = False
    # Métricas brutas (antes de normalizar)
    distancia_total: Optional[float] = None
    retraso_total: Optional[float] = None
    equilibrio_carga: Optional[float] = None
    es_valido: bool = True


@dataclass
class Pareja:
    padre1_id: str
    padre2_id: str
    hijos: list[Individuo]
    generacion: int


@dataclass
class RegistroMutacion:
    individuo_id: str
    genoma_anterior: list[list[str]]
    genoma_actual: list[list[str]]
    generacion: int
    posicion1: int  # índice plano del primer elemento intercambiado
    posicion2: int  # índice plano del segundo elemento intercambiado


@dataclass
class EstadisticasGeneracion:
    numero: int
    mejor_fitness: float
    peor_fitness: float
    promedio_fitness: float
    varianza_fitness: float
    mejor_individuo_id: str
    mejor_distancia: Optional[float]
    mejor_retraso: Optional[float]
    mejor_equilibrio: Optional[float]
    promedio_distancia: Optional[float]
    promedio_retraso: Optional[float]
    promedio_equilibrio: Optional[float]


@dataclass
class Generacion:
    numero: int
    individuos: list[Individuo]
    estadisticas: Optional[EstadisticasGeneracion] = None

    @property
    def mejor_individuo(self) -> Optional[Individuo]:
        con_fitness = [i for i in self.individuos if i.fitness is not None]
        return max(con_fitness, key=lambda x: x.fitness) if con_fitness else None

    @property
    def peor_individuo(self) -> Optional[Individuo]:
        con_fitness = [i for i in self.individuos if i.fitness is not None]
        return min(con_fitness, key=lambda x: x.fitness) if con_fitness else None

    @property
    def promedio_aptitud(self) -> float:
        fitnesses = [i.fitness for i in self.individuos if i.fitness is not None]
        return sum(fitnesses) / len(fitnesses) if fitnesses else 0.0
