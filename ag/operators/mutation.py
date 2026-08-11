import random
from .base import MutacionBase
from ..config import ConfigAG


class MutacionSwap(MutacionBase):
    def mutar(
        self,
        genoma: list[list[str]],
        despachos: list[int],
        config: ConfigAG,
    ) -> tuple[list[list[str]], list[int], int, int]:
        plano = [
            (i, j)
            for i, ruta in enumerate(genoma)
            for j in range(len(ruta))
        ]

        if len(plano) < 2:
            return [list(r) for r in genoma], list(despachos), 0, 0

        idx1, idx2 = random.sample(range(len(plano)), 2)
        i1, j1 = plano[idx1]
        i2, j2 = plano[idx2]

        nuevo_genoma = [list(ruta) for ruta in genoma]
        nuevo_genoma[i1][j1], nuevo_genoma[i2][j2] = (
            nuevo_genoma[i2][j2],
            nuevo_genoma[i1][j1],
        )

        nuevos_despachos = list(despachos)
        if nuevos_despachos:
            i_rep = random.randrange(len(nuevos_despachos))
            delta = random.choice([-1, 1]) * config.despacho_paso_min
            nuevos_despachos[i_rep] = max(
                0,
                min(config.despacho_maximo_min, nuevos_despachos[i_rep] + delta),
            )

        return nuevo_genoma, nuevos_despachos, idx1, idx2
