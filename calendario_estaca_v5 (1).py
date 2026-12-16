import os
import io
import base64
import requests
import html
import hashlib
import datetime
import pandas as pd
import streamlit as st
from streamlit_calendar import calendar

st.set_page_config(page_title="Calendario Estaca 2027", layout="wide")

st.markdown("""
<style>
.block-container {padding-top: 3.5rem;}
.portada {background:#14304F; color:#fff; padding:26px 30px; border-radius:16px;
          border-bottom:6px solid #D4A537; margin-bottom:18px;}
.portada h1 {color:#fff; margin:0; padding:0; font-family:Georgia,serif; font-size:2.2rem;}
.portada p {margin:6px 0 0; color:#DCE6F2; font-size:1.05rem;}
.tarjeta {background:#fff; color:#1F2937; border-left:6px solid; border-radius:10px;
          padding:12px 16px; margin-bottom:10px; border-top:1px solid #E5E7EB;
          border-right:1px solid #E5E7EB; border-bottom:1px solid #E5E7EB;}
.tarjeta b {display:block; font-size:1.05rem;}
.tarjeta span {display:block; font-size:.9rem; color:#4B5563;}
.leyenda span {display:inline-block; margin:0 16px 10px 0; font-size:.9rem;}
.leyenda i {display:inline-block; width:12px; height:12px; border-radius:3px; margin-right:6px;}
</style>
<div class="portada">
  <h1>Calendario de Estaca 2027</h1>
  <p>Actividades para reunirnos, servir y fortalecernos juntos.</p>
</div>
""", unsafe_allow_html=True)


def secreto(nombre, defecto=None):
    try:
        val = st.secrets[nombre]
        return str(val).strip() if val is not None else defecto
    except Exception:
        return defecto


GITHUB_TOKEN = secreto("GITHUB_TOKEN")
GITHUB_REPO = secreto("GITHUB_REPO")  # ejemplo: "lobitox007/Calendario-2027-Estaca"
if GITHUB_REPO and "github.com/" in GITHUB_REPO:
    GITHUB_REPO = GITHUB_REPO.split("github.com/")[-1].replace(".git", "").strip("/")

EN_LINEA = bool(GITHUB_TOKEN and GITHUB_REPO)

CARPETA = r"C:\Users\User\Downloads"
if not os.path.exists(CARPETA):
    CARPETA = "."

ARCHIVO_DB = "eventos_guardados_2026.csv"
ARCHIVO_BANDEJA = "bandeja_lideres_2026.csv"

CLAVE_PRESIDENCIA = secreto("CLAVE_PRESIDENCIA", None if EN_LINEA else "presidencia2026")
CLAVE_LIDERES = secreto("CLAVE_LIDERES", None if EN_LINEA else "lideres2026")


def url_github(nombre):
    return f"https://api.github.com/repos/{GITHUB_REPO}/contents/{nombre}"


def cabeceras(sin_cache=False):
    h = {
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Accept": "application/vnd.github+json"
    }
    if sin_cache:
        h["Cache-Control"] = "no-cache, no-store, must-revalidate"
        h["Pragma"] = "no-cache"
    return h


@st.cache_data(ttl=5, show_spinner=False)
def bajar(nombre):
    r = requests.get(url_github(nombre), headers=cabeceras(sin_cache=True), timeout=20)
    if r.status_code == 404:
        return None, None
    if not r.ok:
        detalle = ""
        try:
            detalle = r.json().get("message", "")
        except Exception:
            pass
        st.error(
            f"❌ Error de conexión con GitHub (código {r.status_code}: {detalle}).\n\n"
            f"Verifica en **Settings > Secrets**:\n"
            f"- Que `GITHUB_REPO` sea exactamente `usuario/repositorio` (actual: `{GITHUB_REPO}`).\n"
            f"- Que `GITHUB_TOKEN` sea válido y tenga el permiso **`repo`** (o *Contents: Read & write*)."
        )
        st.stop()
    j = r.json()
    return base64.b64decode(j["content"]).decode("utf-8-sig"), j["sha"]


def consultar_sha_remoto(nombre):
    """Consulta únicamente el SHA actual en GitHub evitando caché CDN."""
    try:
        r = requests.get(url_github(nombre), headers=cabeceras(sin_cache=True), timeout=10)
        if r.ok:
            return r.json().get("sha")
    except Exception:
        pass
    return None


VERSIONES = {}


def leer_csv(nombre):
    if EN_LINEA:
        texto, VERSIONES[nombre] = bajar(nombre)
        return None if texto is None else pd.read_csv(io.StringIO(texto))
    ruta = os.path.join(CARPETA, nombre)
    return pd.read_csv(ruta) if os.path.exists(ruta) else None


def escribir_csv(nombre, d):
    if not EN_LINEA:
        d.to_csv(os.path.join(CARPETA, nombre), index=False, encoding="utf-8-sig")
        return
    datos = {
        "message": f"Actualizar {nombre}",
        "content": base64.b64encode(d.to_csv(index=False).encode("utf-8-sig")).decode()
    }
    if VERSIONES.get(nombre):
        datos["sha"] = VERSIONES[nombre]
    r = requests.put(url_github(nombre), headers=cabeceras(), json=datos, timeout=20)
    bajar.clear()
    if r.status_code == 409:
        st.error("Otra persona guardó cambios al mismo tiempo. Recarga la página y repite el tuyo.")
        st.stop()
    if not r.ok:
        detalle = ""
        try:
            detalle = r.json().get("message", "")
        except Exception:
            pass
        st.error(f"No se pudo guardar en GitHub (error {r.status_code}: {detalle}). Revisa permisos de escritura del token.")
        st.stop()
    VERSIONES[nombre] = r.json()["content"]["sha"]


COLS = [
    "Fecha", "Hora", "Actividad", "Asisten",
    "Obra de Salvacion y Exaltacion", "Color", "Negrita", "Organizador"
]

COLORES = {
    "rojo": "#DC2626", "azul": "#2563EB", "verde": "#059669",
    "naranja": "#B45309", "morado": "#7C3AED", "rosa": "#DB2777", "gris": "#374151"
}

MESES_ES = {
    "ene": "01", "feb": "02", "mar": "03", "abr": "04", "may": "05", "jun": "06",
    "jul": "07", "ago": "08", "sep": "09", "set": "09", "oct": "10", "nov": "11", "dic": "12"
}


def normalizar_fecha(val):
    s = str(val).strip().lower()
    for esp, num in MESES_ES.items():
        s = s.replace(f"-{esp}-", f"-{num}-").replace(f"/{esp}/", f"/{num}/")
    dt = pd.to_datetime(s, dayfirst=True, errors="coerce")
    return dt.strftime("%Y-%m-%d") if pd.notna(dt) else ""


def get_color(r):
    c = str(r.get("Color", "")).strip().lower()
    if c in COLORES:
        return COLORES[c]
    t = str(r.get("Asisten", "")).upper()
    if "JAS" in t:
        return "#2563EB"
    if "HH" in t or "MM" in t:
        return "#059669"
    if "PRIMARIA" in t:
        return "#B45309"
    if "SOC" in t:
        return "#DB2777"
    if "OFICIALES" in t or "SUMO" in t or "OBISPO" in t:
        return "#7C3AED"
    return "#374151"


def cargar():
    d = leer_csv(ARCHIVO_DB)
    if d is not None:
        if "Fecha_ISO" in d.columns and "Fecha" not in d.columns:
            d["Fecha"] = d["Fecha_ISO"]
        if "Obra" in d.columns and "Obra de Salvacion y Exaltacion" not in d.columns:
            d["Obra de Salvacion y Exaltacion"] = d["Obra"]
        for col in COLS:
            if col not in d.columns:
                d[col] = ""
        d["Fecha"] = d["Fecha"].apply(normalizar_fecha)
        return d[COLS].fillna("")
    return pd.DataFrame(columns=COLS)


def guardar(d):
    d["Fecha"] = d["Fecha"].apply(normalizar_fecha)
    d_limpio = d[COLS].dropna(subset=["Fecha", "Actividad"]).reset_index(drop=True)
    escribir_csv(ARCHIVO_DB, d_limpio)


def cargar_b():
    cb = ["Tipo", "Fecha_Envio", "Fecha_Actividad", "Hora", "Actividad",
          "Asisten", "Obra", "Organizador", "Comentario"]
    b = leer_csv(ARCHIVO_BANDEJA)
    return pd.DataFrame(columns=cb) if b is None else b.fillna("")


def guardar_b(b):
    escribir_csv(ARCHIVO_BANDEJA, b)


df = cargar()
df_b = cargar_b()

# ---------------- Barra lateral ----------------
st.sidebar.header("👤 Perfil de Acceso")
modo = st.sidebar.radio("Selecciona:", ["3. Visualizacion", "2. Lideres", "1. Presidencia"])
rol = "publico"
if not EN_LINEA:
    st.sidebar.warning("Modo local: los cambios solo se guardan en esta computadora.")

if modo == "1. Presidencia":
    if st.sidebar.text_input("Clave Presidencia:", type="password") == CLAVE_PRESIDENCIA:
        rol = "presidencia"
elif modo == "2. Lideres":
    if st.sidebar.text_input("Clave Lideres:", type="password") == CLAVE_LIDERES:
        rol = "lideres"

st.sidebar.divider()
auto_refresco = st.sidebar.checkbox(
    "🔄 Sincronización automática (cada 8s)",
    value=True,
    help="Detecta cambios realizados desde otras computadoras sin interrumpir lo que estás haciendo."
)

f_asist = st.sidebar.multiselect(
    "Asisten:", sorted([x for x in df["Asisten"].unique() if str(x).strip()]))
f_obra = st.sidebar.multiselect(
    "Obra:", sorted([x for x in df["Obra de Salvacion y Exaltacion"].unique() if str(x).strip()]))

df_f = df.copy()
if f_asist:
    df_f = df_f[df_f["Asisten"].isin(f_asist)]
if f_obra:
    df_f = df_f[df_f["Obra de Salvacion y Exaltacion"].isin(f_obra)]

# ---------------- Eventos aprobados del calendario ----------------
evs = []
for i, r in df_f.iterrows():
    fs = str(r["Fecha"]).strip()[:10]
    if len(fs) == 10:
        es_neg = str(r["Negrita"]).lower() in ["si", "negrita", "1"]
        tit = ("★ " + str(r["Actividad"])) if es_neg else str(r["Actividad"])
        if str(r["Asisten"]).strip():
            tit += "\n👥 " + str(r["Asisten"]).strip()
        evs.append({
            "id": str(i), "title": tit, "start": fs, "end": fs,
            "backgroundColor": get_color(r), "borderColor": get_color(r),
            "extendedProps": {
                "actividad": r["Actividad"], "hora": r["Hora"], "asisten": r["Asisten"],
                "obra": r["Obra de Salvacion y Exaltacion"], "org": r["Organizador"]
            }
        })

firma = hashlib.md5(
    (df_f.to_csv() + str(VERSIONES.get(ARCHIVO_DB, "")) + str(VERSIONES.get(ARCHIVO_BANDEJA, ""))).encode("utf-8")
).hexdigest()[:12]

OPC_BASE = {
    "initialDate": "2027-01-01",
    "initialView": "dayGridMonth",
    "locale": "es",
    "headerToolbar": {"left": "prev,next today", "center": "title", "right": "dayGridMonth,listMonth"},
    "buttonText": {"today": "Hoy", "month": "Mes", "list": "Lista"},
    "height": "auto",
    "eventDisplay": "block",
}

CSS_CAL = """
.fc {background:#fff; color:#1F2937; padding:16px; border-radius:14px;
     border:1px solid #E5E7EB; font-family:'Segoe UI',system-ui,sans-serif;}
.fc .fc-toolbar-title {font-family:Georgia,serif; color:#14304F; text-transform:capitalize;}
.fc .fc-button-primary {background:#14304F; border-color:#14304F; border-radius:8px;}
.fc .fc-button-primary:hover, .fc .fc-button-primary:not(:disabled).fc-button-active
     {background:#2A557F; border-color:#D4A537;}
.fc .fc-col-header-cell {background:#14304F; padding:6px 0;}
.fc .fc-col-header-cell-cushion {color:#fff; text-transform:capitalize;}
.fc .fc-day-today {background:#FFF6DA !important;}
.fc .fc-daygrid-event {white-space:normal; border-radius:6px; padding:3px 5px;
     margin-bottom:3px; cursor:pointer;}
.fc .fc-event-title, .fc .fc-list-event-title {white-space:pre-line;
     overflow-wrap:anywhere; line-height:1.3;}
.fc .fc-event-title {font-size:.78rem;}
.fc .fc-event-title::first-line {font-weight:700;}
"""
LISTA_COLORES = ["Auto", "Azul", "Verde", "Naranja", "Morado", "Rojo", "Rosa", "Gris"]

editando_evento = False

# ---------------- 1. PRESIDENCIA ----------------
if rol == "presidencia":
    t1, t2, t3, t4 = st.tabs(
        ["📅 Calendario", "📋 Lista e Importar", "➕ Agregar", f"📬 Bandeja ({len(df_b)})"])

    with t1:
        st1 = calendar(events=evs, options=OPC_BASE, custom_css=CSS_CAL, key=f"p1_{firma}")
        if st1 and st1.get("eventClick"):
            editando_evento = True
            idx = int(st1["eventClick"]["event"]["id"])
            if idx in df.index:
                fa = df.loc[idx]
                form_ed = st.form("ed")
                ef = form_ed.date_input("Fecha:", value=datetime.date.fromisoformat(str(fa["Fecha"])[:10]))
                eh = form_ed.text_input("Hora:", value=str(fa["Hora"]))
                ea = form_ed.text_input("Actividad:", value=str(fa["Actividad"]))
                eas = form_ed.text_input("Asisten:", value=str(fa["Asisten"]))
                eo = form_ed.text_input("Obra:", value=str(fa["Obra de Salvacion y Exaltacion"]))
                actual = str(fa["Color"]).strip().capitalize()
                ec = form_ed.selectbox("Color:", LISTA_COLORES,
                                       index=LISTA_COLORES.index(actual) if actual in LISTA_COLORES else 0)
                en = form_ed.selectbox("Negrita:", ["No", "Negrita"],
                                       index=1 if str(fa["Negrita"]).lower() in ["si", "negrita", "1"] else 0)
                eor = form_ed.text_input("Organizador:", value=str(fa["Organizador"]))
                if form_ed.form_submit_button("💾 Guardar"):
                    df.loc[idx] = [ef.strftime("%Y-%m-%d"), eh, ea, eas, eo,
                                   "" if ec == "Auto" else ec,
                                   "" if en == "No" else "Negrita", eor]
                    guardar(df)
                    st.rerun()
                if form_ed.form_submit_button("🗑️ Eliminar"):
                    df = df.drop(index=idx).reset_index(drop=True)
                    guardar(df)
                    st.rerun()

    with t2:
        up = st.file_uploader("Importar Excel (.xlsx / .csv):", type=["xlsx", "csv"])
        if up and st.button("📥 Importar"):
            imp = pd.read_csv(up) if up.name.endswith(".csv") else pd.read_excel(up)
            imp.columns = [str(c).strip() for c in imp.columns]
            for c in COLS:
                if c not in imp.columns:
                    imp[c] = ""
            imp = imp[COLS].copy()
            imp["Fecha"] = imp["Fecha"].apply(normalizar_fecha)
            imp = imp[imp["Fecha"] != ""].fillna("")
            df = pd.concat([df, imp], ignore_index=True)
            guardar(df)
            st.rerun()
        ed_df = st.data_editor(df, num_rows="dynamic", use_container_width=True)
        if st.button("💾 Guardar Tabla"):
            guardar(ed_df)
            st.rerun()

    with t3:
        form_add = st.form("add_p1", clear_on_submit=True)
        nf = form_add.date_input("Fecha:", value=datetime.date(2027, 1, 1))
        nh = form_add.text_input("Hora:", value="7:00 p. m.")
        na = form_add.text_input("Actividad:")
        nas = form_add.text_input("Asisten:", value="Todos")
        no = form_add.text_input("Obra:", value="Vivir el evangelio")
        nc = form_add.selectbox("Color:", LISTA_COLORES)
        nn = form_add.selectbox("Negrita:", ["No", "Negrita"])
        nor = form_add.text_input("Organizador:")
        if form_add.form_submit_button("💾 Agregar") and na.strip():
            fila = [{
                "Fecha": nf.strftime("%Y-%m-%d"), "Hora": nh, "Actividad": na,
                "Asisten": nas, "Obra de Salvacion y Exaltacion": no,
                "Color": "" if nc == "Auto" else nc,
                "Negrita": "" if nn == "No" else "Negrita", "Organizador": nor
            }]
            df = pd.concat([df, pd.DataFrame(fila)], ignore_index=True)
            guardar(df)
            st.rerun()

    with t4:
        st.subheader("📬 Solicitudes y Comentarios de Líderes")
        if df_b.empty:
            st.info("No hay solicitudes pendientes de aprobación ni comentarios nuevos.")
        for ib, rb in df_b.iterrows():
            with st.container(border=True):
                c_txt, c_btn = st.columns([3, 1])
                with c_txt:
                    if rb["Tipo"] == "Actividad":
                        st.markdown(f"🟡 **Pendiente de Aprobación:** {rb['Actividad']}")
                        st.write(
                            f"📅 **Fecha:** {rb['Fecha_Actividad']} | ⏰ **Hora:** {rb['Hora']} | "
                            f"👥 **Asisten:** {rb['Asisten']} | 👤 **Organizador:** {rb['Organizador']}")
                    else:
                        st.markdown(f"💬 **Comentario** *(enviado el {rb['Fecha_Envio']})*")
                        st.write(f"**De:** {rb['Organizador']} | **Mensaje:** {rb['Comentario']}")
                with c_btn:
                    if rb["Tipo"] == "Actividad":
                        if st.button("✅ Aprobar y Publicar", key=f"apr_{ib}", use_container_width=True):
                            nueva_aprobada = pd.DataFrame([{
                                "Fecha": rb["Fecha_Actividad"], "Hora": rb["Hora"],
                                "Actividad": rb["Actividad"], "Asisten": rb["Asisten"],
                                "Obra de Salvacion y Exaltacion": rb["Obra"],
                                "Color": "", "Negrita": "", "Organizador": rb["Organizador"]
                            }])
                            df = pd.concat([df, nueva_aprobada], ignore_index=True)
                            guardar(df)
                            df_b = df_b.drop(index=ib).reset_index(drop=True)
                            guardar_b(df_b)
                            st.rerun()
                    if st.button("🗑️ Rechazar / Quitar", key=f"d_{ib}", use_container_width=True):
                        df_b = df_b.drop(index=ib).reset_index(drop=True)
                        guardar_b(df_b)
                        st.rerun()

# ---------------- 2. LÍDERES ----------------
elif rol == "lideres":
    st.info("ℹ️ Las actividades que envíes quedarán pendientes de aprobación por la "
            "Presidencia antes de aparecer en el calendario público.")
    c1, c2 = st.columns([2, 1])
    with c1:
        st2 = calendar(events=evs, options=OPC_BASE, custom_css=CSS_CAL, key=f"p2_{firma}")
    with c2:
        form_a = st.form("l_act", clear_on_submit=True)
        lf = form_a.date_input("Fecha:", value=datetime.date(2027, 1, 1))
        la = form_a.text_input("Actividad:")
        lh = form_a.text_input("Hora:", value="7:00 p. m.")
        las = form_a.text_input("Asisten:")
        lo = form_a.text_input("Obra:", value="Vivir el evangelio")
        lor = form_a.text_input("Organizador:")
        if form_a.form_submit_button("📤 Enviar para Aprobación") and la.strip():
            f_ban = [{
                "Tipo": "Actividad", "Fecha_Envio": str(datetime.date.today()),
                "Fecha_Actividad": lf.strftime("%Y-%m-%d"), "Hora": lh,
                "Actividad": la.strip(), "Asisten": las, "Obra": lo,
                "Organizador": lor, "Comentario": ""
            }]
            df_b = pd.concat([df_b, pd.DataFrame(f_ban)], ignore_index=True)
            guardar_b(df_b)
            st.success("✅ Enviado a la Presidencia. Aparecerá en el calendario cuando sea aprobado.")

        form_c = st.form("l_com", clear_on_submit=True)
        ca = form_c.text_input("Tu Nombre:")
        ct = form_c.text_area("Comentario:")
        if form_c.form_submit_button("💬 Enviar Comentario") and ct.strip():
            f_com = [{
                "Tipo": "Comentario", "Fecha_Envio": str(datetime.date.today()),
                "Fecha_Actividad": "-", "Hora": "-", "Actividad": "-",
                "Asisten": "-", "Obra": "-", "Organizador": ca, "Comentario": ct
            }]
            df_b = pd.concat([df_b, pd.DataFrame(f_com)], ignore_index=True)
            guardar_b(df_b)
            st.success("✅ Comentario enviado.")

# ---------------- 3. VISUALIZACIÓN (público) ----------------
else:
    leyenda = [("#2563EB", "JAS"), ("#059669", "HH / MM"), ("#B45309", "Primaria"),
               ("#DB2777", "Sociedad de Socorro"), ("#7C3AED", "Líderes"), ("#374151", "General")]
    st.markdown('<div class="leyenda">' + "".join(
        f'<span><i style="background:{c}"></i>{n}</span>' for c, n in leyenda) + "</div>",
        unsafe_allow_html=True)

    st3 = calendar(events=evs, options=OPC_BASE, custom_css=CSS_CAL, key=f"p3_{firma}")
    if st3 and st3.get("eventClick"):
        e = st3["eventClick"]["event"]
        p = e.get("extendedProps", {})
        st.info(f"📌 {p.get('actividad')} | 📅 {e['start'][:10]} | ⏰ {p.get('hora')} | "
                f"👥 {p.get('asisten')} | 👤 {p.get('org')}")

    hoy = datetime.date.today().isoformat()
    proximas = df_f[df_f["Fecha"] >= hoy].sort_values("Fecha").head(3)
    if not proximas.empty:
        st.subheader("Próximas actividades")
        for col, (_, r) in zip(st.columns(3), proximas.iterrows()):
            dia = datetime.date.fromisoformat(r["Fecha"]).strftime("%d/%m/%Y")
            col.markdown(
                f'<div class="tarjeta" style="border-left-color:{get_color(r)}">'
                f'<b>{html.escape(str(r["Actividad"]))}</b>'
                f'<span>📅 {dia}  ⏰ {html.escape(str(r["Hora"]))}</span>'
                f'<span>👥 {html.escape(str(r["Asisten"]))}</span></div>',
                unsafe_allow_html=True)


# ---------------- Vigilante silencioso en segundo plano ----------------
@st.fragment(run_every="8s")
def vigilar_cambios_remotos():
    if not (auto_refresco and EN_LINEA):
        return
    if rol == "presidencia" and editando_evento:
        return

    sha_db_actual = consultar_sha_remoto(ARCHIVO_DB)
    sha_ban_actual = consultar_sha_remoto(ARCHIVO_BANDEJA) if rol == "presidencia" else None

    cambio_db = sha_db_actual and VERSIONES.get(ARCHIVO_DB) and (sha_db_actual != VERSIONES.get(ARCHIVO_DB))
    cambio_ban = sha_ban_actual and VERSIONES.get(ARCHIVO_BANDEJA) and (sha_ban_actual != VERSIONES.get(ARCHIVO_BANDEJA))

    if cambio_db or cambio_ban:
        bajar.clear()
        st.rerun()


vigilar_cambios_remotos()
