from dataclasses import dataclass


@dataclass
class ConfigAG:
    # Operadores
    probabilidad_cruza: float = 0.8
    probabilidad_mutacion: float = 0.15

    # Pesos de aptitud (deben sumar 1.0)
    peso_distancia: float = 0.34
    peso_retraso: float = 0.33
    peso_equilibrio: float = 0.33

    # Control de ejecución
    max_generaciones: int = 100
    tam_poblacion: int = 50

    # Criterio de parada por varianza
    varianza_minima: float = 0.0001
    generaciones_sin_mejora_varianza: int = 10
    ignorar_criterio_varianza: bool = False

    # Parámetros de dominio
    factor_trafico: float = 1.0
    tiempo_servicio_min: float = 5.0  # minutos por pedido

    # Programación de despacho
    despacho_paso_min: int = 5   # granularidad del tiempo de salida (minutos)
    despacho_maximo_min: int = 60  # máximo offset de salida permitido (minutos)

    def __post_init__(self):
        total = self.peso_distancia + self.peso_retraso + self.peso_equilibrio
        if abs(total - 1.0) > 1e-6:
            raise ValueError(f"Los pesos deben sumar 1.0, suman {total:.6f}")
        if not (0.0 <= self.probabilidad_cruza <= 1.0):
            raise ValueError("probabilidad_cruza debe estar en [0, 1]")
        if not (0.0 <= self.probabilidad_mutacion <= 1.0):
            raise ValueError("probabilidad_mutacion debe estar en [0, 1]")
        if self.tam_poblacion < 2:
            raise ValueError("tam_poblacion debe ser al menos 2")
        if self.max_generaciones < 1:
            raise ValueError("max_generaciones debe ser al menos 1")
        if self.despacho_paso_min < 1:
            raise ValueError("despacho_paso_min debe ser al menos 1")
        if self.despacho_maximo_min < 0:
            raise ValueError("despacho_maximo_min no puede ser negativo")
        if self.despacho_maximo_min % self.despacho_paso_min != 0:
            raise ValueError("despacho_maximo_min debe ser múltiplo de despacho_paso_min")
