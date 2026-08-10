import random
from .config import ConfigAG
from .database import PersistenciaSQLite
from .models import (
    EstadisticasGeneracion,
    Generacion,
    Individuo,
    Pareja,
    Pedido,
    RegistroMutacion,
    Repartidor,
)
from .operators.base import AptitudBase, CruzaBase, EmparejamientoBase, MutacionBase
from .population import inicializar_poblacion


class Orquestador:
    """
    Punto central de coordinación del Algoritmo Genético.

    Flujo por generación:
      1. Emparejar (population_size / 2 parejas).
      2. Cruzar cada pareja (con probabilidad).
      3. Mutar cada hijo (con probabilidad).
      4. Calcular métricas brutas de los hijos nuevos.
      5. Combinar padres + hijos; re-normalizar toda la población junta.
      6. Ordenar por fitness y podar hasta tam_poblacion.
      7. Persistir estadísticas e individuos en SQLite.
      8. Evaluar criterio de parada.
    """

    def __init__(
        self,
        pedidos: list[Pedido],
        repartidores: list[Repartidor],
        matriz_distancias: list[list[float]],
        config: ConfigAG,
        emparejamiento: EmparejamientoBase,
        cruza: CruzaBase,
        mutacion: MutacionBase,
        aptitud: AptitudBase,
        db_path: str = "ag_history.db",
    ):
        self.pedidos = pedidos
        self.repartidores = repartidores
        self.matriz_distancias = matriz_distancias
        self.config = config
        self.emparejamiento = emparejamiento
        self.cruza = cruza
        self.mutacion = mutacion
        self.aptitud = aptitud
        self.db = PersistenciaSQLite(db_path)

        self._generacion_actual: Generacion | None = None
        self._num_generacion: int = 0
        self._historial_varianzas: list[float] = []
        self._terminado: bool = False

    # ------------------------------------------------------------------
    # Interfaz principal
    # ------------------------------------------------------------------

    def inicializar(self) -> None:
        """Crea la población inicial, evalúa aptitud y persiste la generación 0."""
        self.db.inicializar()
        poblacion = inicializar_poblacion(
            self.pedidos, self.repartidores, self.config.tam_poblacion, self.config
        )
        self._evaluar_poblacion(poblacion)
        self._generacion_actual = Generacion(numero=0, individuos=poblacion)
        self._registrar_generacion()
        self._num_generacion = 0

    def avanzar_generacion(self) -> bool:
        """
        Ejecuta una generación completa.
        Retorna True si el algoritmo debe continuar, False si terminó.
        """
        if self._terminado:
            return False
        if self._num_generacion >= self.config.max_generaciones:
            self._terminado = True
            return False
        if not self.config.ignorar_criterio_varianza and self._varianza_convergida():
            self._terminado = True
            return False

        self._num_generacion += 1
        nuevos, registros_parejas, registros_mutacion = self._reproducir()

        # Calcular métricas brutas solo para los hijos nuevos
        for hijo in nuevos:
            self.aptitud.calcular_metricas_brutas(
                hijo, self.pedidos, self.repartidores, self.matriz_distancias, self.config
            )

        # Combinar padres + hijos y re-normalizar juntos para comparación justa
        combinados = self._generacion_actual.individuos + nuevos
        self.aptitud.normalizar_y_asignar_fitness(combinados, self.config)

        # Podar: conservar los tam_poblacion mejores
        combinados.sort(
            key=lambda x: x.fitness if x.fitness is not None else float("-inf"),
            reverse=True,
        )
        supervivientes = combinados[: self.config.tam_poblacion]

        for ind in supervivientes:
            ind.edad += 1

        self._generacion_actual = Generacion(
            numero=self._num_generacion, individuos=supervivientes
        )
        self._registrar_generacion()

        # Persistir
        for ind in nuevos:
            self.db.guardar_individuo(ind)
        for pareja in registros_parejas:
            self.db.guardar_pareja(pareja)
        for reg in registros_mutacion:
            self.db.guardar_mutacion(reg)

        return True

    def ejecutar(self) -> Generacion:
        """Ejecuta el AG completo desde la generación 0 hasta el criterio de parada."""
        self.inicializar()
        while self.avanzar_generacion():
            pass
        return self._generacion_actual

    # ------------------------------------------------------------------
    # Consultas para el frontend
    # ------------------------------------------------------------------

    def get_latest_metrics(self) -> dict:
        """Snapshot del estado actual para consumo del frontend."""
        if self._generacion_actual is None:
            return {"terminado": self._terminado}

        stats = self._generacion_actual.estadisticas
        mejor = self._generacion_actual.mejor_individuo

        return {
            "generacion": self._num_generacion,
            "terminado": self._terminado,
            "mejor_fitness": stats.mejor_fitness if stats else None,
            "peor_fitness": stats.peor_fitness if stats else None,
            "promedio_fitness": stats.promedio_fitness if stats else None,
            "varianza_fitness": stats.varianza_fitness if stats else None,
            "mejor_distancia_total": stats.mejor_distancia if stats else None,
            "mejor_retraso_total": stats.mejor_retraso if stats else None,
            "mejor_equilibrio_carga": stats.mejor_equilibrio if stats else None,
            "promedio_distancia": stats.promedio_distancia if stats else None,
            "promedio_retraso": stats.promedio_retraso if stats else None,
            "promedio_equilibrio": stats.promedio_equilibrio if stats else None,
            "mejor_individuo_id": mejor.id if mejor else None,
            "mejor_genoma": mejor.genoma if mejor else None,
        }

    def get_historico(self) -> list[dict]:
        """Historial completo de generaciones desde SQLite."""
        return self.db.obtener_historial_generaciones()

    # ------------------------------------------------------------------
    # Lógica interna
    # ------------------------------------------------------------------

    def _reproducir(
        self,
    ) -> tuple[list[Individuo], list[Pareja], list[RegistroMutacion]]:
        """Empareja, cruza y muta. Retorna (nuevos_individuos, parejas, mutaciones)."""
        parejas_raw = self.emparejamiento.emparejar(self._generacion_actual.individuos)
        nuevos: list[Individuo] = []
        registros_parejas: list[Pareja] = []
        registros_mutacion: list[RegistroMutacion] = []

        for padre1, padre2 in parejas_raw:
            if random.random() < self.config.probabilidad_cruza:
                genoma_h1, desp_h1, genoma_h2, desp_h2 = self.cruza.cruzar(
                    padre1.genoma, padre1.despachos,
                    padre2.genoma, padre2.despachos,
                    len(self.repartidores),
                )
            else:
                genoma_h1 = [list(r) for r in padre1.genoma]
                desp_h1   = list(padre1.despachos)
                genoma_h2 = [list(r) for r in padre2.genoma]
                desp_h2   = list(padre2.despachos)

            hijo1 = Individuo(
                genoma=genoma_h1,
                despachos=desp_h1,
                generacion_nacimiento=self._num_generacion,
                id_padre1=padre1.id,
                id_padre2=padre2.id,
            )
            hijo2 = Individuo(
                genoma=genoma_h2,
                despachos=desp_h2,
                generacion_nacimiento=self._num_generacion,
                id_padre1=padre1.id,
                id_padre2=padre2.id,
            )

            for hijo in (hijo1, hijo2):
                if random.random() < self.config.probabilidad_mutacion:
                    genoma_antes = [list(r) for r in hijo.genoma]
                    nuevo_genoma, nuevos_despachos, pos1, pos2 = self.mutacion.mutar(
                        hijo.genoma, hijo.despachos, self.config
                    )
                    hijo.genoma = nuevo_genoma
                    hijo.despachos = nuevos_despachos
                    hijo.fue_mutado = True
                    registros_mutacion.append(
                        RegistroMutacion(
                            individuo_id=hijo.id,
                            genoma_anterior=genoma_antes,
                            genoma_actual=nuevo_genoma,
                            generacion=self._num_generacion,
                            posicion1=pos1,
                            posicion2=pos2,
                        )
                    )

            nuevos.extend([hijo1, hijo2])
            registros_parejas.append(
                Pareja(
                    padre1_id=padre1.id,
                    padre2_id=padre2.id,
                    hijos=[hijo1, hijo2],
                    generacion=self._num_generacion,
                )
            )

        return nuevos, registros_parejas, registros_mutacion

    def _evaluar_poblacion(self, poblacion: list[Individuo]) -> None:
        """Calcula métricas brutas y normaliza para una población completa."""
        for ind in poblacion:
            self.aptitud.calcular_metricas_brutas(
                ind, self.pedidos, self.repartidores, self.matriz_distancias, self.config
            )
        self.aptitud.normalizar_y_asignar_fitness(poblacion, self.config)

    def _registrar_generacion(self) -> None:
        """Calcula estadísticas de la generación actual y las persiste."""
        individuos = self._generacion_actual.individuos
        con_fitness = [i for i in individuos if i.fitness is not None]

        if not con_fitness:
            return

        fitnesses = [i.fitness for i in con_fitness]
        mejor = max(con_fitness, key=lambda x: x.fitness)
        peor = min(con_fitness, key=lambda x: x.fitness)
        promedio = sum(fitnesses) / len(fitnesses)
        varianza = sum((f - promedio) ** 2 for f in fitnesses) / len(fitnesses)

        self._historial_varianzas.append(varianza)

        validos = [i for i in con_fitness if i.es_valido]

        def promedio_metrica(attr: str) -> float | None:
            vals = [getattr(i, attr) for i in validos if getattr(i, attr) is not None]
            return sum(vals) / len(vals) if vals else None

        stats = EstadisticasGeneracion(
            numero=self._num_generacion,
            mejor_fitness=mejor.fitness,
            peor_fitness=peor.fitness,
            promedio_fitness=promedio,
            varianza_fitness=varianza,
            mejor_individuo_id=mejor.id,
            mejor_distancia=mejor.distancia_total,
            mejor_retraso=mejor.retraso_total,
            mejor_equilibrio=mejor.equilibrio_carga,
            promedio_distancia=promedio_metrica("distancia_total"),
            promedio_retraso=promedio_metrica("retraso_total"),
            promedio_equilibrio=promedio_metrica("equilibrio_carga"),
        )
        self._generacion_actual.estadisticas = stats
        self.db.guardar_generacion(stats)

    def _varianza_convergida(self) -> bool:
        n = self.config.generaciones_sin_mejora_varianza
        if len(self._historial_varianzas) < n:
            return False
        return all(
            v <= self.config.varianza_minima for v in self._historial_varianzas[-n:]
        )
