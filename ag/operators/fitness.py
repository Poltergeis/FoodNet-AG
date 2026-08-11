import math
from .base import AptitudBase
from ..models import Individuo, Pedido, Repartidor
from ..config import ConfigAG

DEPOT_IDX = 0


class AptitudSumaPonderada(AptitudBase):
    def calcular_metricas_brutas(
        self,
        individuo: Individuo,
        pedidos: list[Pedido],
        repartidores: list[Repartidor],
        matriz_distancias: list[list[float]],
        config: ConfigAG,
    ) -> None:
        pedido_map = {p.id: p for p in pedidos}
        valido, _ = self._validar(individuo, pedidos, repartidores)
        individuo.es_valido = valido

        if not valido:
            individuo.distancia_total = None
            individuo.retraso_total = None
            individuo.equilibrio_carga = None
            return

        dist, retraso, equilibrio = self._metricas(
            individuo, pedido_map, repartidores, matriz_distancias, config
        )
        individuo.distancia_total = dist
        individuo.retraso_total = retraso
        individuo.equilibrio_carga = equilibrio

    def normalizar_y_asignar_fitness(
        self,
        individuos: list[Individuo],
        config: ConfigAG,
    ) -> None:
        validos = [i for i in individuos if i.es_valido]

        if not validos:
            for ind in individuos:
                ind.fitness = -100_000.0
            return

        dists = [i.distancia_total for i in validos]
        retrasos = [i.retraso_total for i in validos]
        equilibrios = [i.equilibrio_carga for i in validos]

        min_d, max_d = min(dists), max(dists)
        min_r, max_r = min(retrasos), max(retrasos)
        min_e, max_e = min(equilibrios), max(equilibrios)

        for ind in validos:
            nd = _norm(ind.distancia_total, min_d, max_d)
            nr = _norm(ind.retraso_total, min_r, max_r)
            ne = _norm(ind.equilibrio_carga, min_e, max_e)
            ind.fitness = 1.0 - (
                config.peso_distancia * nd
                + config.peso_retraso * nr
                + config.peso_equilibrio * ne
            )

        peor_valido = min(i.fitness for i in validos)

        for ind in individuos:
            if not ind.es_valido:
                ind.fitness = peor_valido - 10_000.0

    def _validar(
        self,
        individuo: Individuo,
        pedidos: list[Pedido],
        repartidores: list[Repartidor],
    ) -> tuple[bool, str]:
        todos_ids = {p.id for p in pedidos}
        asignados: list[str] = []

        for i, ruta in enumerate(individuo.genoma):
            if len(ruta) > repartidores[i].capacidad_max:
                return False, f"Repartidor {i} supera capacidad"
            asignados.extend(ruta)

        if len(asignados) != len(set(asignados)):
            return False, "Pedidos duplicados en el genoma"

        if set(asignados) != todos_ids:
            return False, "Pedidos faltantes o extras en el genoma"

        return True, ""

    def _metricas(
        self,
        individuo: Individuo,
        pedido_map: dict[str, Pedido],
        repartidores: list[Repartidor],
        matriz_distancias: list[list[float]],
        config: ConfigAG,
    ) -> tuple[float, float, float]:
        distancia_total = 0.0
        retraso_total = 0.0
        tiempos_trabajo: list[float] = []

        for i, ruta in enumerate(individuo.genoma):
            rep = repartidores[i]
            despacho = individuo.despachos[i] if i < len(individuo.despachos) else 0

            if not ruta:
                tiempos_trabajo.append(float(despacho))
                continue

            tiempo_acum = float(despacho)
            loc_actual = DEPOT_IDX

            for pid in ruta:
                pedido = pedido_map[pid]
                dest = pedido.idx_ubicacion

                dist_seg = matriz_distancias[loc_actual][dest]
                distancia_total += dist_seg

                t_viaje = (dist_seg / rep.velocidad_kmh) * 60.0 * config.factor_trafico
                tiempo_acum += t_viaje

                retraso_total += max(0.0, tiempo_acum - pedido.horario_prometido)

                tiempo_acum += config.tiempo_servicio_min
                loc_actual = dest

            tiempos_trabajo.append(tiempo_acum)

        equilibrio = _desviacion_estandar(tiempos_trabajo)
        return distancia_total, retraso_total, equilibrio


def _norm(valor: float, minimo: float, maximo: float) -> float:
    if maximo == minimo:
        return 0.0
    return (valor - minimo) / (maximo - minimo)


def _desviacion_estandar(valores: list[float]) -> float:
    n = len(valores)
    if n <= 1:
        return 0.0
    media = sum(valores) / n
    return math.sqrt(sum((v - media) ** 2 for v in valores) / n)
