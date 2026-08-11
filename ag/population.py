import random
from .models import Individuo, Pedido, Repartidor
from .config import ConfigAG


def inicializar_poblacion(
    pedidos: list[Pedido],
    repartidores: list[Repartidor],
    tam_poblacion: int,
    config: ConfigAG,
) -> list[Individuo]:
    ids_pedidos = [p.id for p in pedidos]
    individuos = []

    for _ in range(tam_poblacion):
        genoma = _asignar_aleatorio(ids_pedidos, repartidores)
        despachos = _generar_despachos(len(repartidores), config)
        individuos.append(
            Individuo(genoma=genoma, generacion_nacimiento=0, despachos=despachos)
        )

    return individuos


def _asignar_aleatorio(
    ids_pedidos: list[str],
    repartidores: list[Repartidor],
) -> list[list[str]]:
    mezclados = ids_pedidos.copy()
    random.shuffle(mezclados)

    rutas: list[list[str]] = [[] for _ in repartidores]

    for pid in mezclados:
        candidatos = [
            i for i, r in enumerate(repartidores) if len(rutas[i]) < r.capacidad_max
        ]
        elegido = random.choice(candidatos) if candidatos else random.randrange(len(repartidores))
        rutas[elegido].append(pid)

    return rutas


def _generar_despachos(n_repartidores: int, config: ConfigAG) -> list[int]:
    n_pasos = config.despacho_maximo_min // config.despacho_paso_min
    return [
        random.randint(0, n_pasos) * config.despacho_paso_min
        for _ in range(n_repartidores)
    ]
