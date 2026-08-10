"""
Funciones auxiliares para que el frontend consuma el AG sin lógica de procesamiento.
Todo cálculo matemático vive aquí o en los módulos de ag/; app.py solo muestra datos.
"""

import math
from .config import ConfigAG
from .models import Individuo, Pedido, Repartidor
from .operators.crossover import CruzaOX
from .operators.fitness import AptitudSumaPonderada, DEPOT_IDX
from .operators.matching import EmparejamientoAzar
from .operators.mutation import MutacionSwap
from .orchestrator import Orquestador


# ---------------------------------------------------------------------------
# Parseo de datos de entrada
# ---------------------------------------------------------------------------

def cargar_desde_dict(data: dict) -> tuple[
    list[Pedido], list[Repartidor], list[list[float]], dict
]:
    """
    Convierte un dict (parseado desde JSON) en los objetos que el AG necesita.

    Retorna:
        pedidos         — lista de Pedido
        repartidores    — lista de Repartidor
        matriz          — lista de listas de float (distancias en km)
        metadatos       — dict con datos de display (coordenadas, etc.)
    """
    pedidos = [
        Pedido(
            id=p["id"],
            idx_ubicacion=p["idx_ubicacion"],
            horario_prometido=float(p["horario_prometido"]),
        )
        for p in data["pedidos"]
    ]

    repartidores = [
        Repartidor(
            id=r["id"],
            idx=i,
            velocidad_kmh=float(r["velocidad_kmh"]),
            capacidad_max=int(r["capacidad_max"]),
            tipo_vehiculo=r["tipo_vehiculo"],
        )
        for i, r in enumerate(data["repartidores"])
    ]

    matriz: list[list[float]] = data["matriz_distancias"]["filas"]

    metadatos = {
        "deposito": data.get("deposito", {}),
        "pedidos_raw": data["pedidos"],
        "repartidores_raw": data["repartidores"],
    }
    return pedidos, repartidores, matriz, metadatos


def construir_matriz_desde_coordenadas(
    coordenadas: list[tuple[float, float]],
) -> list[list[float]]:
    """
    Genera una matriz de distancias (km) a partir de una lista de (lat, lon).
    El índice 0 corresponde al depósito.
    """
    n = len(coordenadas)
    return [
        [_haversine(*coordenadas[i], *coordenadas[j]) for j in range(n)]
        for i in range(n)
    ]


# ---------------------------------------------------------------------------
# Construcción del orquestador
# ---------------------------------------------------------------------------

def construir_orquestador(
    pedidos: list[Pedido],
    repartidores: list[Repartidor],
    matriz_distancias: list[list[float]],
    config: ConfigAG,
    db_path: str = ":memory:",
) -> Orquestador:
    """Instancia el Orquestador con las implementaciones por defecto."""
    return Orquestador(
        pedidos=pedidos,
        repartidores=repartidores,
        matriz_distancias=matriz_distancias,
        config=config,
        emparejamiento=EmparejamientoAzar(),
        cruza=CruzaOX(),
        mutacion=MutacionSwap(),
        aptitud=AptitudSumaPonderada(),
        db_path=db_path,
    )


# ---------------------------------------------------------------------------
# Detalle de la mejor solución (para visualización)
# ---------------------------------------------------------------------------

def calcular_detalle_rutas(
    individuo: Individuo,
    pedidos: list[Pedido],
    repartidores: list[Repartidor],
    matriz_distancias: list[list[float]],
    config: ConfigAG,
) -> list[dict]:
    """
    Calcula el desglose completo de la mejor solución por repartidor y pedido.

    Retorna una lista de dicts, uno por repartidor:
    {
        "repartidor_id": str,
        "tipo_vehiculo": str,
        "pedidos": [
            {
                "id": str,
                "idx_ubicacion": int,
                "horario_prometido": float,
                "distancia_segmento_km": float,
                "tiempo_llegada_min": float,
                "retraso_min": float,
            },
            ...
        ],
        "distancia_total_km": float,
        "tiempo_total_min": float,
    }
    """
    pedido_map = {p.id: p for p in pedidos}
    resultado = []

    for i, ruta in enumerate(individuo.genoma):
        rep = repartidores[i]
        despacho = individuo.despachos[i] if i < len(individuo.despachos) else 0
        detalle_pedidos = []
        tiempo_acum = float(despacho)
        distancia_ruta = 0.0
        loc_actual = DEPOT_IDX

        for pid in ruta:
            pedido = pedido_map[pid]
            dest = pedido.idx_ubicacion

            dist_seg = matriz_distancias[loc_actual][dest]
            t_viaje = (dist_seg / rep.velocidad_kmh) * 60.0 * config.factor_trafico
            tiempo_acum += t_viaje
            retraso = max(0.0, tiempo_acum - pedido.horario_prometido)

            detalle_pedidos.append(
                {
                    "id": pid,
                    "idx_ubicacion": dest,
                    "horario_prometido": pedido.horario_prometido,
                    "distancia_segmento_km": round(dist_seg, 3),
                    "tiempo_llegada_min": round(tiempo_acum, 2),
                    "retraso_min": round(retraso, 2),
                }
            )

            distancia_ruta += dist_seg
            tiempo_acum += config.tiempo_servicio_min
            loc_actual = dest

        resultado.append(
            {
                "repartidor_id": rep.id,
                "tipo_vehiculo": rep.tipo_vehiculo,
                "despacho_min": despacho,
                "pedidos": detalle_pedidos,
                "distancia_total_km": round(distancia_ruta, 3),
                "tiempo_total_min": round(tiempo_acum, 2),
            }
        )

    return resultado


# ---------------------------------------------------------------------------
# Utilidad interna
# ---------------------------------------------------------------------------

def _haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distancia en km entre dos puntos (lat, lon)."""
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2
    )
    return R * 2 * math.asin(math.sqrt(a))
