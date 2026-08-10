import json

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from ag import ConfigAG
from ag.helpers import (
    calcular_detalle_rutas,
    cargar_desde_dict,
    construir_matriz_desde_coordenadas,
    construir_orquestador,
)

# ---------------------------------------------------------------------------
# Configuración de página
# ---------------------------------------------------------------------------
st.set_page_config(page_title="FoodNet", layout="wide")

# ---------------------------------------------------------------------------
# Session state
# ---------------------------------------------------------------------------
for key, default in [
    ("resultado", None),
    ("historico", None),
    ("pedidos", None),
    ("repartidores", None),
    ("matriz", None),
    ("metadatos", None),
    ("config", None),
]:
    if key not in st.session_state:
        st.session_state[key] = default

# ---------------------------------------------------------------------------
# Colores por repartidor
# ---------------------------------------------------------------------------
COLORES = ["#EF553B", "#00CC96", "#636EFA", "#AB63FA", "#FFA15A", "#19D3F3"]


def color_rep(idx: int) -> str:
    return COLORES[idx % len(COLORES)]


# ---------------------------------------------------------------------------
# Sidebar — datos de entrada
# ---------------------------------------------------------------------------
with st.sidebar:
    st.title("FoodNet")
    st.caption("Sistema de optimización de rutas")

    st.header("1. Datos")
    modo = st.radio("Fuente", ["Subir archivo JSON", "Formulario manual"], label_visibility="collapsed")

    # ── Modo archivo ────────────────────────────────────────────────────────
    if modo == "Subir archivo JSON":
        archivo = st.file_uploader("Archivo JSON", type=["json"])
        if archivo:
            try:
                data = json.load(archivo)
                pedidos, repartidores, matriz, meta = cargar_desde_dict(data)
                st.session_state.pedidos = pedidos
                st.session_state.repartidores = repartidores
                st.session_state.matriz = matriz
                st.session_state.metadatos = meta
                st.success(f"{len(pedidos)} pedidos · {len(repartidores)} repartidores")
            except Exception as e:
                st.error(f"Error al parsear el archivo: {e}")

    # ── Modo manual ─────────────────────────────────────────────────────────
    else:
        st.subheader("Depósito")
        dep_lat = st.number_input("Latitud depósito", value=4.7110, format="%.4f")
        dep_lon = st.number_input("Longitud depósito", value=-74.0721, format="%.4f")

        st.subheader("Repartidores")
        n_reps = st.number_input("Cantidad", min_value=1, max_value=10, value=2, key="n_reps")
        df_reps_default = pd.DataFrame(
            [
                {"id": f"R{i+1}", "velocidad_kmh": 30.0, "capacidad_max": 5, "tipo_vehiculo": "moto"}
                for i in range(int(n_reps))
            ]
        )
        df_reps = st.data_editor(
            df_reps_default,
            num_rows="fixed",
            use_container_width=True,
            column_config={
                "tipo_vehiculo": st.column_config.SelectboxColumn(
                    options=["moto", "bicicleta", "auto"], required=True
                ),
                "velocidad_kmh": st.column_config.NumberColumn(min_value=1.0, max_value=120.0),
                "capacidad_max": st.column_config.NumberColumn(min_value=1, max_value=50),
            },
            key="df_reps",
        )

        st.subheader("Pedidos")
        n_peds = st.number_input("Cantidad", min_value=1, max_value=50, value=4, key="n_peds")
        df_peds_default = pd.DataFrame(
            [
                {
                    "id": f"P{i+1:02d}",
                    "horario_prometido": 30.0,
                    "latitud": 4.7110 + (i % 4) * 0.003,
                    "longitud": -74.0721 + (i // 4) * 0.004,
                }
                for i in range(int(n_peds))
            ]
        )
        df_peds = st.data_editor(
            df_peds_default,
            num_rows="fixed",
            use_container_width=True,
            column_config={
                "horario_prometido": st.column_config.NumberColumn(
                    min_value=1.0, help="Minutos desde t=0"
                ),
                "latitud": st.column_config.NumberColumn(format="%.4f"),
                "longitud": st.column_config.NumberColumn(format="%.4f"),
            },
            key="df_peds",
        )

        if st.button("Confirmar datos manuales"):
            try:
                # Construir objetos AG desde los dataframes
                coords = [(dep_lat, dep_lon)] + [
                    (row["latitud"], row["longitud"]) for _, row in df_peds.iterrows()
                ]
                matriz = construir_matriz_desde_coordenadas(coords)

                data_manual = {
                    "deposito": {"latitud": dep_lat, "longitud": dep_lon},
                    "repartidores": df_reps.to_dict("records"),
                    "pedidos": [
                        {
                            "id": row["id"],
                            "idx_ubicacion": i + 1,
                            "horario_prometido": row["horario_prometido"],
                            "latitud": row["latitud"],
                            "longitud": row["longitud"],
                        }
                        for i, (_, row) in enumerate(df_peds.iterrows())
                    ],
                    "matriz_distancias": {"filas": matriz},
                }
                pedidos, repartidores, matriz, meta = cargar_desde_dict(data_manual)
                # Inyectar lat/lon al metadata para el mapa
                meta["pedidos_raw"] = data_manual["pedidos"]
                meta["deposito"] = data_manual["deposito"]

                st.session_state.pedidos = pedidos
                st.session_state.repartidores = repartidores
                st.session_state.matriz = matriz
                st.session_state.metadatos = meta
                st.success(f"{len(pedidos)} pedidos · {len(repartidores)} repartidores confirmados")
            except Exception as e:
                st.error(f"Error al procesar datos: {e}")

    # ── Parámetros del AG ───────────────────────────────────────────────────
    st.header("2. Parámetros AG")

    tam_pob = st.number_input("Tamaño de población", min_value=4, max_value=500, value=50)
    max_gen = st.number_input("Máx. generaciones", min_value=1, max_value=5000, value=100)
    p_cruza = st.slider("Probabilidad de cruza", 0.0, 1.0, 0.80, 0.05)
    p_mut = st.slider("Probabilidad de mutación", 0.0, 1.0, 0.15, 0.05)
    factor_trafico = st.slider("Factor de tráfico", 1.0, 3.0, 1.0, 0.1)

    st.markdown("**Pesos de aptitud** (deben sumar 1.0)")
    col_a, col_b = st.columns(2)
    with col_a:
        w_dist = st.number_input("Distancia", 0.0, 1.0, 0.34, 0.01, key="wd")
        w_ret = st.number_input("Retraso", 0.0, 1.0, 0.33, 0.01, key="wr")
    with col_b:
        w_eq = st.number_input("Equilibrio", 0.0, 1.0, 0.33, 0.01, key="we")
        total_w = round(w_dist + w_ret + w_eq, 6)
        st.metric("Suma", f"{total_w:.2f}", delta=None)
    pesos_ok = abs(total_w - 1.0) < 1e-4

    st.markdown("**Programación de despacho**")
    despacho_paso = st.number_input(
        "Paso de despacho (min)", min_value=1, max_value=60, value=5,
        help="Granularidad del tiempo de salida de cada repartidor."
    )
    despacho_maximo = st.number_input(
        "Despacho máximo (min)", min_value=0, max_value=300, value=60,
        help="Máximo tiempo que puede esperar un repartidor antes de salir."
    )
    if despacho_maximo % despacho_paso != 0:
        st.warning("El despacho máximo debe ser múltiplo del paso. Se ajustará automáticamente.")
        despacho_maximo = (despacho_maximo // despacho_paso) * despacho_paso

    st.markdown("**Criterio de parada por varianza**")
    ignorar_var = st.checkbox("Ignorar (ejecutar siempre hasta máx. generaciones)", value=False)
    if not ignorar_var:
        var_min = st.number_input("Varianza mínima", value=0.0001, format="%.6f")
        gens_sin_mejora = st.number_input("Generaciones sin mejora", min_value=1, value=10)
    else:
        var_min = 0.0001
        gens_sin_mejora = 10

    # ── Botón de ejecución ──────────────────────────────────────────────────
    st.header("3. Ejecutar")
    datos_listos = st.session_state.pedidos is not None
    boton_disabled = not datos_listos or not pesos_ok

    if not pesos_ok:
        st.warning(f"Los pesos suman {total_w:.4f}. Deben sumar exactamente 1.0.")

    if st.button("▶ Ejecutar AG", disabled=boton_disabled, use_container_width=True, type="primary"):
        config = ConfigAG(
            probabilidad_cruza=p_cruza,
            probabilidad_mutacion=p_mut,
            peso_distancia=w_dist,
            peso_retraso=w_ret,
            peso_equilibrio=w_eq,
            max_generaciones=int(max_gen),
            tam_poblacion=int(tam_pob),
            varianza_minima=var_min,
            generaciones_sin_mejora_varianza=int(gens_sin_mejora),
            ignorar_criterio_varianza=ignorar_var,
            factor_trafico=factor_trafico,
            despacho_paso_min=int(despacho_paso),
            despacho_maximo_min=int(despacho_maximo),
        )
        st.session_state.config = config
        st.session_state.resultado = None
        st.session_state.historico = None

        with st.spinner("Ejecutando algoritmo genético…"):
            orq = construir_orquestador(
                st.session_state.pedidos,
                st.session_state.repartidores,
                st.session_state.matriz,
                config,
            )
            gen_final = orq.ejecutar()
            st.session_state.resultado = orq.get_latest_metrics()
            st.session_state.historico = orq.get_historico()

        st.success("¡Ejecución completada!")

# ---------------------------------------------------------------------------
# Área principal
# ---------------------------------------------------------------------------
st.title("FoodNet — Optimización de Rutas")

if st.session_state.resultado is None:
    # Estado inicial
    st.info("Configura los datos y parámetros en el panel izquierdo y presiona **Ejecutar AG**.")
    with st.expander("¿Cómo usar?"):
        st.markdown(
            """
1. **Datos**: sube un JSON con el formato de `data/example.json`, o usa el formulario manual.
2. **Parámetros**: ajusta pesos, tamaño de población, generaciones y probabilidades.
3. **Ejecutar**: el algoritmo optimiza las rutas y muestra los resultados aquí.

**Estructura del JSON esperado:**
```json
{
  "deposito":    { "latitud": ..., "longitud": ... },
  "repartidores": [ { "id", "velocidad_kmh", "capacidad_max", "tipo_vehiculo" } ],
  "pedidos":      [ { "id", "idx_ubicacion", "horario_prometido", "latitud", "longitud" } ],
  "matriz_distancias": { "filas": [[...]] }
}
```
            """
        )
    st.stop()

# ---------------------------------------------------------------------------
# KPIs
# ---------------------------------------------------------------------------
res = st.session_state.resultado
hist = st.session_state.historico

col1, col2, col3, col4 = st.columns(4)
col1.metric("Generaciones", res["generacion"])
col2.metric("Mejor fitness", f"{res['mejor_fitness']:.4f}" if res["mejor_fitness"] else "—")
col3.metric(
    "Distancia total",
    f"{res['mejor_distancia_total']:.2f} km" if res["mejor_distancia_total"] else "—",
)
col4.metric(
    "Retraso total",
    f"{res['mejor_retraso_total']:.1f} min" if res["mejor_retraso_total"] else "—",
)

st.divider()

# ---------------------------------------------------------------------------
# Tabs de resultados
# ---------------------------------------------------------------------------
tab_evol, tab_sol, tab_podio = st.tabs(["📈 Evolución", "🗺️ Mejor Solución", "🏆 Podio"])

# ── Tab 1: Evolución ─────────────────────────────────────────────────────────
with tab_evol:
    if not hist:
        st.warning("Sin datos históricos.")
    else:
        df_hist = pd.DataFrame(hist)

        fig = make_subplots(
            rows=2,
            cols=2,
            subplot_titles=(
                "Aptitud (mejor y promedio)",
                "Distancia total recorrida",
                "Retraso acumulado",
                "Equilibrio de carga",
            ),
            shared_xaxes=False,
        )

        # Aptitud
        fig.add_trace(
            go.Scatter(x=df_hist["numero"], y=df_hist["mejor_fitness"],
                       name="Mejor fitness", line=dict(color="#00CC96")),
            row=1, col=1,
        )
        fig.add_trace(
            go.Scatter(x=df_hist["numero"], y=df_hist["promedio_fitness"],
                       name="Promedio fitness", line=dict(color="#636EFA", dash="dash")),
            row=1, col=1,
        )

        # Distancia
        if "mejor_distancia" in df_hist.columns:
            fig.add_trace(
                go.Scatter(x=df_hist["numero"], y=df_hist["mejor_distancia"],
                           name="Mejor distancia (km)", line=dict(color="#EF553B")),
                row=1, col=2,
            )
            if "promedio_distancia" in df_hist.columns:
                fig.add_trace(
                    go.Scatter(x=df_hist["numero"], y=df_hist["promedio_distancia"],
                               name="Prom. distancia", line=dict(color="#EF553B", dash="dash")),
                    row=1, col=2,
                )

        # Retraso
        if "mejor_retraso" in df_hist.columns:
            fig.add_trace(
                go.Scatter(x=df_hist["numero"], y=df_hist["mejor_retraso"],
                           name="Mejor retraso (min)", line=dict(color="#AB63FA")),
                row=2, col=1,
            )
            if "promedio_retraso" in df_hist.columns:
                fig.add_trace(
                    go.Scatter(x=df_hist["numero"], y=df_hist["promedio_retraso"],
                               name="Prom. retraso", line=dict(color="#AB63FA", dash="dash")),
                    row=2, col=1,
                )

        # Equilibrio
        if "mejor_equilibrio" in df_hist.columns:
            fig.add_trace(
                go.Scatter(x=df_hist["numero"], y=df_hist["mejor_equilibrio"],
                           name="Mejor equilibrio (min)", line=dict(color="#FFA15A")),
                row=2, col=2,
            )
            if "promedio_equilibrio" in df_hist.columns:
                fig.add_trace(
                    go.Scatter(x=df_hist["numero"], y=df_hist["promedio_equilibrio"],
                               name="Prom. equilibrio", line=dict(color="#FFA15A", dash="dash")),
                    row=2, col=2,
                )

        fig.update_layout(height=560, showlegend=True, legend=dict(orientation="h", y=-0.12))
        fig.update_xaxes(title_text="Generación")
        st.plotly_chart(fig, use_container_width=True)

        # Varianza de fitness
        st.subheader("Varianza del fitness")
        fig_var = go.Figure(
            go.Scatter(
                x=df_hist["numero"], y=df_hist["varianza_fitness"],
                fill="tozeroy", line=dict(color="#19D3F3"),
            )
        )
        fig_var.update_layout(
            height=220, xaxis_title="Generación", yaxis_title="Varianza", margin=dict(t=10)
        )
        st.plotly_chart(fig_var, use_container_width=True)

# ── Tab 2: Mejor Solución ────────────────────────────────────────────────────
with tab_sol:
    mejor_genoma = res.get("mejor_genoma")
    if not mejor_genoma:
        st.warning("No hay solución disponible.")
    else:
        pedidos_list = st.session_state.pedidos
        repartidores_list = st.session_state.repartidores
        matriz = st.session_state.matriz
        config = st.session_state.config
        meta = st.session_state.metadatos or {}

        # Reconstruir el Individuo desde el genoma guardado
        from ag.models import Individuo
        mejor_ind = Individuo(genoma=mejor_genoma, generacion_nacimiento=0)

        detalle = calcular_detalle_rutas(
            mejor_ind, pedidos_list, repartidores_list, matriz, config
        )

        # ── Mapa esquemático ────────────────────────────────────────────────
        pedidos_raw = meta.get("pedidos_raw", [])
        deposito_raw = meta.get("deposito", {})
        tiene_coords = bool(deposito_raw.get("latitud")) and any(
            p.get("latitud") for p in pedidos_raw
        )

        if tiene_coords:
            # Mapa de coordenadas reales
            coord_map = {p["id"]: (p["latitud"], p["longitud"]) for p in pedidos_raw}
            dep_lat = deposito_raw["latitud"]
            dep_lon = deposito_raw["longitud"]

            fig_map = go.Figure()

            # Rutas por repartidor
            for i, ruta_det in enumerate(detalle):
                if not ruta_det["pedidos"]:
                    continue
                lats = [dep_lat]
                lons = [dep_lon]
                textos = ["Depósito"]
                for p in ruta_det["pedidos"]:
                    c = coord_map.get(p["id"])
                    if c:
                        lats.append(c[0])
                        lons.append(c[1])
                        textos.append(
                            f"{p['id']}<br>Llegada: {p['tiempo_llegada_min']:.1f} min"
                            f"<br>Retraso: {p['retraso_min']:.1f} min"
                        )
                fig_map.add_trace(
                    go.Scattermap(
                        lat=lats,
                        lon=lons,
                        mode="lines+markers",
                        name=f"{ruta_det['repartidor_id']} ({ruta_det['tipo_vehiculo']})",
                        line=dict(color=color_rep(i), width=2),
                        marker=dict(size=8, color=color_rep(i)),
                        text=textos,
                        hoverinfo="text",
                    )
                )

            # Depósito destacado
            fig_map.add_trace(
                go.Scattermap(
                    lat=[dep_lat], lon=[dep_lon],
                    mode="markers+text",
                    text=["Depósito"], textposition="top right",
                    marker=dict(size=14, color="black", symbol="square"),
                    name="Depósito",
                    showlegend=False,
                )
            )

            fig_map.update_layout(
                map=dict(style="open-street-map", center=dict(lat=dep_lat, lon=dep_lon), zoom=13),
                height=480,
                margin=dict(l=0, r=0, t=0, b=0),
                legend=dict(orientation="h", y=1.02),
            )
        else:
            # Grafo esquemático sin mapa base (sin lat/lon disponible)
            n_locs = len(pedidos_list) + 1
            import math as _math
            coords_circ = [
                (
                    _math.cos(2 * _math.pi * k / n_locs),
                    _math.sin(2 * _math.pi * k / n_locs),
                )
                for k in range(n_locs)
            ]
            # idx 0 = depot; idx k = ubicación pedido k
            idx_to_coord = {k: coords_circ[k] for k in range(n_locs)}
            pedido_id_to_idx = {p.id: p.idx_ubicacion for p in pedidos_list}

            fig_map = go.Figure()
            for i, ruta_det in enumerate(detalle):
                if not ruta_det["pedidos"]:
                    continue
                idxs = [0] + [pedido_id_to_idx[p["id"]] for p in ruta_det["pedidos"]]
                xs = [idx_to_coord[k][0] for k in idxs]
                ys = [idx_to_coord[k][1] for k in idxs]
                fig_map.add_trace(
                    go.Scatter(
                        x=xs, y=ys, mode="lines+markers",
                        name=f"{ruta_det['repartidor_id']} ({ruta_det['tipo_vehiculo']})",
                        line=dict(color=color_rep(i), width=2),
                        marker=dict(size=8),
                    )
                )
            fig_map.update_layout(height=420, showlegend=True)

        st.plotly_chart(fig_map, use_container_width=True)

        # ── Tabla de desglose ────────────────────────────────────────────────
        st.subheader("Desglose por repartidor")
        for i, ruta_det in enumerate(detalle):
            despacho = ruta_det.get("despacho_min", 0)
            label = (
                f"**{ruta_det['repartidor_id']}** — {ruta_det['tipo_vehiculo']} · "
                f"Despacho: {despacho} min · "
                f"{ruta_det['distancia_total_km']:.2f} km · {ruta_det['tiempo_total_min']:.1f} min"
            )
            with st.expander(label, expanded=True):
                st.caption(f"Sale del depósito a t = {despacho} min")
                if not ruta_det["pedidos"]:
                    st.caption("Sin pedidos asignados.")
                else:
                    df_ruta = pd.DataFrame(ruta_det["pedidos"])
                    df_ruta.columns = [
                        "Pedido", "Idx loc.", "Horario prometido (min)",
                        "Distancia segmento (km)", "Llegada (min)", "Retraso (min)"
                    ]
                    st.dataframe(
                        df_ruta.style.applymap(
                            lambda v: "background-color:#ffe0e0" if isinstance(v, float) and v > 0 else "",
                            subset=["Retraso (min)"],
                        ),
                        use_container_width=True,
                        hide_index=True,
                    )

# ── Tab 3: Podio ─────────────────────────────────────────────────────────────
with tab_podio:
    if not hist:
        st.warning("Sin datos históricos.")
    else:
        df_hist = pd.DataFrame(hist)

        # Ordenar por mejor fitness descendente
        df_podio = (
            df_hist[["numero", "mejor_fitness", "promedio_fitness", "varianza_fitness",
                      "mejor_distancia", "mejor_retraso", "mejor_equilibrio"]]
            .sort_values("mejor_fitness", ascending=False)
            .reset_index(drop=True)
        )
        df_podio.insert(0, "Posición", range(1, len(df_podio) + 1))
        df_podio.columns = [
            "Pos.", "Generación", "Mejor fitness", "Prom. fitness", "Varianza",
            "Distancia (km)", "Retraso (min)", "Equilibrio (min)"
        ]

        st.subheader("Ranking de generaciones por mejor fitness")

        def _highlight_top3(row):
            if row["Pos."] == 1:
                return ["background-color:#ffd700"] * len(row)
            if row["Pos."] == 2:
                return ["background-color:#c0c0c0"] * len(row)
            if row["Pos."] == 3:
                return ["background-color:#cd7f32"] * len(row)
            return [""] * len(row)

        st.dataframe(
            df_podio.style.apply(_highlight_top3, axis=1).format(
                {
                    "Mejor fitness": "{:.4f}",
                    "Prom. fitness": "{:.4f}",
                    "Varianza": "{:.6f}",
                    "Distancia (km)": "{:.2f}",
                    "Retraso (min)": "{:.1f}",
                    "Equilibrio (min)": "{:.2f}",
                },
                na_rep="—",
            ),
            use_container_width=True,
            hide_index=True,
            height=420,
        )

        # Evolución del fitness de la población completa (3 líneas)
        st.subheader("Evolución del fitness — población completa")
        st.caption(
            "Nota: los valores de fitness son relativos a cada generación (normalización dinámica). "
            "Fluctuaciones son esperadas; la mejora real se refleja en las métricas brutas del tab Evolución."
        )
        fig_comp = go.Figure()
        fig_comp.add_trace(
            go.Scatter(
                x=df_hist["numero"],
                y=df_hist["mejor_fitness"],
                name="Mejor individuo",
                line=dict(color="#00CC96", width=2),
            )
        )
        fig_comp.add_trace(
            go.Scatter(
                x=df_hist["numero"],
                y=df_hist["promedio_fitness"],
                name="Aptitud promedio",
                line=dict(color="#636EFA", width=2, dash="dash"),
            )
        )
        fig_comp.add_trace(
            go.Scatter(
                x=df_hist["numero"],
                y=df_hist["peor_fitness"],
                name="Peor individuo",
                line=dict(color="#EF553B", width=2, dash="dot"),
            )
        )
        fig_comp.update_layout(
            height=340,
            xaxis_title="Generación",
            yaxis_title="Fitness (normalizado)",
            legend=dict(orientation="h", y=1.12),
            margin=dict(t=30),
            hovermode="x unified",
        )
        st.plotly_chart(fig_comp, use_container_width=True)
