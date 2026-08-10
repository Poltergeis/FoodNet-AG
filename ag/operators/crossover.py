import random
from .base import CruzaBase


class CruzaOX(CruzaBase):
    """
    Order Crossover (OX) sobre la secuencia de pedidos, con cruza de punto único
    sobre el vector de tiempos de despacho.

    Proceso por hijo:
      1. Se extrae la permutación pura de IDs de pedidos de cada padre.
      2. Se aplica OX estándar sobre esas dos permutaciones.
      3. Se redistribuyen N-1 puntos de corte aleatorios en la secuencia
         resultante para formar N sub-rutas.
      4. El vector de despachos se cruza con punto único independientemente.
    """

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

    # ------------------------------------------------------------------
    # Operadores internos — rutas
    # ------------------------------------------------------------------

    def _ox(self, p1: list[str], p2: list[str]) -> list[str]:
        """OX estándar: copia un segmento de p1, rellena en orden desde p2."""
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

        return hijo  # type: ignore[return-value]

    def _distribuir(self, pedidos: list[str], n_repartidores: int) -> list[list[str]]:
        """
        Inserta N-1 puntos de corte aleatorios (con reemplazo) en la secuencia
        de pedidos para formar N sub-rutas. Las rutas vacías son válidas.
        """
        n = len(pedidos)
        cortes = sorted(random.choices(range(n + 1), k=n_repartidores - 1))

        rutas: list[list[str]] = []
        prev = 0
        for corte in cortes:
            rutas.append(pedidos[prev:corte])
            prev = corte
        rutas.append(pedidos[prev:])
        return rutas

    # ------------------------------------------------------------------
    # Operadores internos — despachos
    # ------------------------------------------------------------------

    def _cruzar_despachos(
        self, d1: list[int], d2: list[int]
    ) -> tuple[list[int], list[int]]:
        """
        Cruza de punto único sobre el vector de tiempos de despacho.
        Elige un punto de corte k en [0, N] y combina los vectores:
          hijo1 = d1[:k] + d2[k:]
          hijo2 = d2[:k] + d1[k:]
        """
        n = len(d1)
        if n <= 1:
            return list(d1), list(d2)
        k = random.randint(0, n)
        return d1[:k] + d2[k:], d2[:k] + d1[k:]
