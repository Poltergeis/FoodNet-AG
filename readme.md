# FoodNet — Optimización de Rutas con Algoritmo Genético

Sistema que optimiza la asignación de pedidos y la secuencia de entrega de repartidores de comida a domicilio mediante un Algoritmo Genético (AG) implementado desde cero (sin librerías de machine learning).

Dado un conjunto de pedidos con horarios prometidos y un conjunto de repartidores con distinta capacidad y velocidad, el AG busca la asignación y el orden de entrega que minimice simultáneamente:

- La **distancia total** recorrida.
- El **retraso acumulado** frente a los horarios prometidos.
- El **desequilibrio de carga** de trabajo entre repartidores.

## Características

- Núcleo del AG (`ag/`) desacoplado del frontend: sin dependencias externas, solo librería estándar.
- Operadores intercambiables vía clases abstractas: emparejamiento, cruza (Order Crossover), mutación y aptitud.
- Frontend interactivo en Streamlit (`app.py`) con mapa de rutas, gráficas de evolución y podio de generaciones.
- Persistencia del historial de generaciones/individuos/parejas/mutaciones en SQLite.

## Requisitos

- Python 3.12+

## Instalación

```bash
pip install -r requirements.txt
```

## Uso

### Con interfaz (Streamlit)

```bash
streamlit run app.py
```

Sube un archivo JSON con el formato de `data/example.json` (o usa el formulario manual) y ajusta los parámetros del AG en el panel lateral.

### Programático (sin frontend)

```python
import json
from ag import ConfigAG
from ag.helpers import cargar_desde_dict, construir_orquestador

with open("data/example.json", encoding="utf-8") as f:
    data = json.load(f)

pedidos, repartidores, matriz, meta = cargar_desde_dict(data)

config = ConfigAG(tam_poblacion=50, max_generaciones=200, ignorar_criterio_varianza=True)

orq = construir_orquestador(pedidos, repartidores, matriz, config)
orq.ejecutar()

print(orq.get_latest_metrics())
```

## Estructura del proyecto

```
.
├── app.py                  # Frontend Streamlit
├── data/                   # Datasets de prueba (JSON)
├── ag/
│   ├── config.py           # ConfigAG (hiperparámetros)
│   ├── models.py           # Individuo, Pedido, Repartidor, Pareja, etc.
│   ├── population.py       # Inicialización de población
│   ├── orchestrator.py     # Bucle central del AG
│   ├── database.py         # Persistencia SQLite
│   ├── helpers.py          # API de integración para el frontend
│   └── operators/          # Emparejamiento, cruza, mutación, aptitud
└── DOCUMENTACION.md         # Documentación técnica completa
```

## Documentación completa

Para el modelo matemático del AG, referencia de módulos, formato de datos de entrada y esquema de base de datos, ver [DOCUMENTACION.md](DOCUMENTACION.md).

## Autor

Julio Meza González
