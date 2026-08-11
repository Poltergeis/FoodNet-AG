import random
from .base import CruzaBase


class CruzaOX(CruzaBase):
    def cruzar(
        self,
        padre1_genoma: list[list[str]],
        padre1_despachos: list[int],
        padre2_genoma: list[list[str]],
        padre2_despachos: list[int],
        n_repartidores: int,
    ) -> tuple[list[list[str]], list[int], list[list[str]], list[int]]:
        pedidos_p1 = [pid for ruta in padre1_genoma for pid in ruta]
        pedidos_p2 = [pid for ruta in padre2_genoma for pid in ruta]

        if not pedidos_p1:
            vacio = [[] for _ in range(n_repartidores)]
            ceros = [0] * n_repartidores
            return vacio, ceros, vacio, ceros

        seq_h1 = self._ox(pedidos_p1, pedidos_p2)
        seq_h2 = self._ox(pedidos_p2, pedidos_p1)

        desp_h1, desp_h2 = self._cruzar_despachos(padre1_despachos, padre2_despachos)

        return (
            self._distribuir(seq_h1, n_repartidores),
            desp_h1,
            self._distribuir(seq_h2, n_repartidores),
            desp_h2,
        )

    def _ox(self, p1: list[str], p2: list[str]) -> list[str]:
        n = len(p1)
        if n <= 1:
            return p1.copy()

        i, j = sorted(random.sample(range(n), 2))

        hijo: list[str | None] = [None] * n
        hijo[i : j + 1] = p1[i : j + 1]
        ya_usados = set(p1[i : j + 1])

        pos = (j + 1) % n
        for k in range(n):
            candidato = p2[(j + 1 + k) % n]
            if candidato not in ya_usados:
                hijo[pos] = candidato
                ya_usados.add(candidato)
                pos = (pos + 1) % n

        return hijo

    def _distribuir(self, pedidos: list[str], n_repartidores: int) -> list[list[str]]:
        n = len(pedidos)
        cortes = sorted(random.choices(range(n + 1), k=n_repartidores - 1))

        rutas: list[list[str]] = []
        prev = 0
        for corte in cortes:
            rutas.append(pedidos[prev:corte])
            prev = corte
        rutas.append(pedidos[prev:])
        return rutas

    def _cruzar_despachos(
        self, d1: list[int], d2: list[int]
    ) -> tuple[list[int], list[int]]:
        n = len(d1)
        if n <= 1:
            return list(d1), list(d2)
        k = random.randint(0, n)
        return d1[:k] + d2[k:], d2[:k] + d1[k:]
