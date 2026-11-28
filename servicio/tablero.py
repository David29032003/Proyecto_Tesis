# tablero del piloto (fase 4). streamlit sobre la API local.
#
#   uvicorn servicio.api:app --port 8000      (en una terminal)
#   streamlit run servicio/tablero.py          (en otra)
#
# el proveedor entra su RUC, pide un token, elige un lunes y ve sus recomendaciones. es el mismo M2 de la
# evaluacion: lo que se ve aqui es lo que se midio. no se expone fuera de la maquina.

import os

import requests
import streamlit as st

API = os.environ.get("SERVICIO_API", "http://127.0.0.1:8000")

st.set_page_config(page_title="Recomendador de contrataciones MYPE", layout="wide")
st.title("Recomendador de contrataciones para MYPE")
st.caption("Servicio de referencia local — Fase 4. El modelo servido es M2 (LightGBM LambdaRank), "
           "el mismo de la evaluación offline.")


def salud():
    try:
        return requests.get(f"{API}/salud", timeout=5).json()
    except requests.RequestException:
        return None


info = salud()
if not info:
    st.error(f"No llego respuesta de la API en {API}. Levántela con "
             "`uvicorn servicio.api:app --port 8000`.")
    st.stop()

with st.sidebar:
    st.subheader("Sesión")
    ruc = st.text_input("RUC del proveedor", help="El RUC con el que postula a las convocatorias.")
    if st.button("Obtener token") and ruc:
        r = requests.post(f"{API}/sesion", json={"ruc": ruc.strip()}, timeout=5)
        if r.ok:
            st.session_state["token"] = r.json()["token"]
            st.success("Token emitido.")
        else:
            st.error(r.json().get("detail", "no se pudo emitir el token"))
    token = st.session_state.get("token")
    st.write("Autenticado" if token else "Sin sesión")

if not token:
    st.info("Entre su RUC y obtenga un token para ver sus recomendaciones.")
    st.stop()

cab = {"Authorization": f"Bearer {token}"}
lunes = st.selectbox("Semana de decisión (lunes)", info["lunes_disponibles"],
                     index=len(info["lunes_disponibles"]) - 1)
n = st.slider("Cuántas recomendaciones", 5, 30, 10)

if st.button("Ver recomendaciones", type="primary"):
    r = requests.get(f"{API}/recomendaciones", params={"lunes": lunes, "n": n}, headers=cab, timeout=60)
    if not r.ok:
        st.error(r.json().get("detail", "error"))
    else:
        d = r.json()
        if not d["con_candidatos"]:
            st.warning("Este proveedor no tiene candidatos abiertos ese lunes. "
                       "Pruebe otra semana o declare su región abajo (arranque en frío).")
        else:
            st.write(f"**{d['n_candidatos']}** convocatorias abiertas ese lunes. "
                     f"Top-{len(d['recomendaciones'])} por relevancia:")
            filas = [{"#": x["posicion"], "Puntaje": x["puntaje"],
                      "Objeto": x.get("descripcion_item") or x.get("descripcion_proceso"),
                      "Rubro": x.get("cubso_descripcion"), "Entidad": x.get("entidad_ruc"),
                      "Depto.": x.get("departamento"),
                      "Monto (S/)": x.get("monto_referencial_soles"),
                      "Cierra": x.get("abierto_hasta")} for x in d["recomendaciones"]]
            st.dataframe(filas, use_container_width=True, hide_index=True)
            st.caption(f"Registrado en el log de exposición con id {d.get('exposicion_id')}.")

st.divider()
with st.expander("Arranque en frío: declarar mi región"):
    st.write("Si recién se registra y no tiene historial, declarar su región ayuda a la recomendación. "
             "Esto alimenta el piloto; el modelo servido sigue siendo M2.")
    region = st.text_input("Departamento", placeholder="p. ej. AREQUIPA")
    if st.button("Declarar región") and region:
        r = requests.post(f"{API}/onboarding", json={"region": region}, headers=cab, timeout=5)
        st.success("Región registrada.") if r.ok else st.error(r.json().get("detail", "error"))
