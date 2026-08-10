import json
import sqlite3
from .models import EstadisticasGeneracion, Individuo, Pareja, RegistroMutacion

_SCHEMA = """
CREATE TABLE IF NOT EXISTS generaciones (
    numero              INTEGER PRIMARY KEY,
    mejor_fitness       REAL,
    peor_fitness        REAL,
    promedio_fitness    REAL,
    varianza_fitness    REAL,
    mejor_individuo_id  TEXT,
    mejor_distancia     REAL,
    mejor_retraso       REAL,
    mejor_equilibrio    REAL,
    promedio_distancia  REAL,
    promedio_retraso    REAL,
    promedio_equilibrio REAL
);

CREATE TABLE IF NOT EXISTS individuos (
    id                   TEXT PRIMARY KEY,
    generacion_nacimiento INTEGER,
    fitness              REAL,
    es_valido            INTEGER,
    id_padre1            TEXT,
    id_padre2            TEXT,
    fue_mutado           INTEGER,
    distancia_total      REAL,
    retraso_total        REAL,
    equilibrio_carga     REAL,
    genoma_resumen       TEXT,
    despachos            TEXT
);

CREATE TABLE IF NOT EXISTS parejas (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    generacion  INTEGER,
    padre1_id   TEXT,
    padre2_id   TEXT,
    hijo1_id    TEXT,
    hijo2_id    TEXT
);

CREATE TABLE IF NOT EXISTS mutaciones (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    individuo_id  TEXT,
    generacion    INTEGER,
    posicion1     INTEGER,
    posicion2     INTEGER
);
"""


class PersistenciaSQLite:
    def __init__(self, db_path: str = "ag_history.db"):
        self.db_path = db_path
        self._conn: sqlite3.Connection | None = None

    def inicializar(self) -> None:
        self._conn = sqlite3.connect(self.db_path)
        self._conn.executescript(_SCHEMA)
        self._conn.commit()

    # ------------------------------------------------------------------
    # Escritura
    # ------------------------------------------------------------------

    def guardar_generacion(self, stats: EstadisticasGeneracion) -> None:
        if stats is None:
            return
        self._conn.execute(
            "INSERT OR REPLACE INTO generaciones VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                stats.numero,
                stats.mejor_fitness,
                stats.peor_fitness,
                stats.promedio_fitness,
                stats.varianza_fitness,
                stats.mejor_individuo_id,
                stats.mejor_distancia,
                stats.mejor_retraso,
                stats.mejor_equilibrio,
                stats.promedio_distancia,
                stats.promedio_retraso,
                stats.promedio_equilibrio,
            ),
        )
        self._conn.commit()

    def guardar_individuo(self, ind: Individuo) -> None:
        resumen = json.dumps(ind.genoma)
        despachos_json = json.dumps(ind.despachos)
        self._conn.execute(
            "INSERT OR IGNORE INTO individuos VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                ind.id,
                ind.generacion_nacimiento,
                ind.fitness,
                int(ind.es_valido),
                ind.id_padre1,
                ind.id_padre2,
                int(ind.fue_mutado),
                ind.distancia_total,
                ind.retraso_total,
                ind.equilibrio_carga,
                resumen,
                despachos_json,
            ),
        )
        self._conn.commit()

    def guardar_pareja(self, pareja: Pareja) -> None:
        hijo1_id = pareja.hijos[0].id if len(pareja.hijos) > 0 else None
        hijo2_id = pareja.hijos[1].id if len(pareja.hijos) > 1 else None
        self._conn.execute(
            "INSERT INTO parejas (generacion, padre1_id, padre2_id, hijo1_id, hijo2_id)"
            " VALUES (?,?,?,?,?)",
            (pareja.generacion, pareja.padre1_id, pareja.padre2_id, hijo1_id, hijo2_id),
        )
        self._conn.commit()

    def guardar_mutacion(self, reg: RegistroMutacion) -> None:
        self._conn.execute(
            "INSERT INTO mutaciones (individuo_id, generacion, posicion1, posicion2)"
            " VALUES (?,?,?,?)",
            (reg.individuo_id, reg.generacion, reg.posicion1, reg.posicion2),
        )
        self._conn.commit()

    # ------------------------------------------------------------------
    # Lectura
    # ------------------------------------------------------------------

    def obtener_historial_generaciones(self) -> list[dict]:
        cur = self._conn.execute("SELECT * FROM generaciones ORDER BY numero")
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]

    def obtener_individuo(self, individuo_id: str) -> dict | None:
        cur = self._conn.execute(
            "SELECT * FROM individuos WHERE id = ?", (individuo_id,)
        )
        cols = [d[0] for d in cur.description]
        row = cur.fetchone()
        return dict(zip(cols, row)) if row else None

    # ------------------------------------------------------------------
    # Ciclo de vida
    # ------------------------------------------------------------------

    def cerrar(self) -> None:
        if self._conn:
            self._conn.close()
            self._conn = None
