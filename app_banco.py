import streamlit as st
import oracledb
import pandas as pd
import time

# Configuración Streamlit
st.set_page_config(page_title="Sistema Bancario CRUD", layout="wide", page_icon="🏦")

# CSS
st.markdown("""
    <style>
    .stApp { background-color: #ffffff; color: #000000; }
    h1, h2, h3, p, div, span, label, li { color: #000000 !important; }
    .stTextInput input, .stNumberInput input, .stSelectbox div, .stSelectbox button { 
        color: #000000 !important; background-color: #f0f2f6 !important; 
    }
    .main-header { color: #1E3A8A !important; font-size: 2.5em; font-weight: bold; margin-bottom: 10px; }
    div[data-testid="stDataFrame"] { border: 1px solid #ccc; }
    </style>
""", unsafe_allow_html=True)

# Conexión DB
DB_CONFIG = {"user": "system", "password": "oracle", "dsn": "localhost:1521/xepdb1"}

@st.cache_resource
def get_db_connection():
    try: return oracledb.connect(**DB_CONFIG)
    except Exception as e: st.error(f"Error Conexión: {e}"); return None

def run_query(query, params=None):
    conn = get_db_connection()
    if conn:
        try: return pd.read_sql(query, conn, params=params)
        except Exception as e: st.error(f"Error SQL: {e}"); return pd.DataFrame()

def execute_dml(query, params):
    conn = get_db_connection()
    if conn:
        try:
            cursor = conn.cursor()
            cursor.execute(query, params)
            conn.commit()
            return True
        except Exception as e:
            st.error(f"Error BD: {e}")
            return False

# --- UI PRINCIPAL ---
st.markdown('<div class="main-header">🏦 Sistema Bancario Distribuido</div>', unsafe_allow_html=True)

menu_principal = st.sidebar.selectbox("Módulo", ["🏢 Gestionar Sucursales", "💰 Gestionar Préstamos", "🕵️ Auditoría Global"])

if menu_principal == "🏢 Gestionar Sucursales":
    st.subheader("🏢 Gestión de Sucursales (Fragmentación por Región)")
    
    # Agregada opción "Editar"
    opcion = st.radio("Acción", ["Listar", "Nueva Sucursal", "Editar", "Eliminar"], horizontal=True)
    
    if opcion == "Listar":
        df = run_query("SELECT * FROM v_global_sucursal ORDER BY idsucursal")
        if not df.empty:
            def color_region(val):
                return 'background-color: #d1fae5; color: black' if val == 'A' else 'background-color: #fee2e2; color: black'
            st.dataframe(df.style.applymap(color_region, subset=['REGION']), use_container_width=True)
        else: st.info("Sin registros.")

    elif opcion == "Nueva Sucursal":
        with st.form("frm_sucursal"):
            df_max = run_query("SELECT MAX(idsucursal) as m FROM v_global_sucursal")
            new_id = "S0001"
            if not df_max.empty and df_max.iloc[0]['M']:
                last_val = int(df_max.iloc[0]['M'][1:])
                new_id = f"S{last_val+1:04d}"
            
            st.write(f"ID Asignado: **{new_id}**")
            name = st.text_input("Nombre")
            city = st.text_input("Ciudad")
            assets = st.number_input("Activos", min_value=0)
            region = st.selectbox("Región", ["A", "B"])
            
            if st.form_submit_button("Guardar"):
                sql = "INSERT INTO v_global_sucursal VALUES (:1, :2, :3, :4, :5)"
                if execute_dml(sql, [new_id, name, city, assets, region]):
                    st.success("Guardado!"); time.sleep(1); st.rerun()

    # --- NUEVA SECCIÓN: EDITAR SUCURSAL ---
    elif opcion == "Editar":
        st.info("Edita los detalles de una sucursal. La región solo es informativa en esta vista simple.")
        df_ids = run_query("SELECT idsucursal, nombresucursal FROM v_global_sucursal ORDER BY idsucursal")
        if not df_ids.empty:
            opts = {f"{r['IDSUCURSAL']} - {r['NOMBRESUCURSAL']}": r['IDSUCURSAL'] for i,r in df_ids.iterrows()}
            sel = st.selectbox("Seleccione Sucursal a Editar", list(opts.keys()))
            id_sel = opts[sel]
            
            # Cargar datos actuales
            curr = run_query("SELECT * FROM v_global_sucursal WHERE idsucursal=:1", [id_sel])
            if not curr.empty:
                reg = curr.iloc[0]
                with st.form("edit_sucursal"):
                    new_name = st.text_input("Nombre", value=reg['NOMBRESUCURSAL'])
                    new_city = st.text_input("Ciudad", value=reg['CIUDADSUCURSAL'])
                    new_assets = st.number_input("Activos", value=float(reg['ACTIVOS']))
                    # Nota: Editar Región es complejo en sist. distribuidos, lo dejamos bloqueado o simple
                    new_region = st.selectbox("Región", ["A", "B"], index=0 if reg['REGION']=='A' else 1)
                    
                    if st.form_submit_button("Actualizar"):
                        sql = """
                            UPDATE v_global_sucursal 
                            SET nombresucursal=:1, ciudadsucursal=:2, activos=:3, region=:4 
                            WHERE idsucursal=:5
                        """
                        if execute_dml(sql, [new_name, new_city, new_assets, new_region, id_sel]):
                            st.success("Actualizado!"); time.sleep(1); st.rerun()
        else:
            st.warning("No hay sucursales para editar.")

    elif opcion == "Eliminar":
        st.warning("⚠️ Al eliminar una sucursal, se eliminarán automáticamente todos sus préstamos asociados en todos los nodos.")
        df = run_query("SELECT idsucursal, nombresucursal FROM v_global_sucursal")
        if not df.empty:
            opts = {f"{r['IDSUCURSAL']} - {r['NOMBRESUCURSAL']}": r['IDSUCURSAL'] for i,r in df.iterrows()}
            sel = st.selectbox("Sucursal a eliminar", list(opts.keys()))
            if st.button("Eliminar"):
                if execute_dml("DELETE FROM v_global_sucursal WHERE idsucursal=:1", [opts[sel]]):
                    st.success("Eliminado"); time.sleep(1); st.rerun()

elif menu_principal == "💰 Gestionar Préstamos":
    st.subheader("💰 Gestión de Préstamos")
    opcion = st.radio("Acción", ["Listar Préstamos", "Nuevo Préstamo", "Abonar/Editar", "Eliminar"], horizontal=True)

    if opcion == "Listar Préstamos":
        sql = """
            SELECT p.noprestamo, p.cantidad, s.nombresucursal, s.region 
            FROM v_global_prestamo p
            JOIN v_global_sucursal s ON p.idsucursal = s.idsucursal
            ORDER BY p.noprestamo
        """
        df = run_query(sql)
        if not df.empty: st.dataframe(df, use_container_width=True)
        else: st.info("No hay préstamos registrados.")

    elif opcion == "Nuevo Préstamo":
        df_sucursales = run_query("SELECT idsucursal, nombresucursal, region FROM v_global_sucursal ORDER BY idsucursal")
        if df_sucursales.empty: st.error("¡Crea primero una sucursal!")
        else:
            with st.form("frm_prestamo"):
                df_max = run_query("SELECT MAX(noprestamo) as m FROM v_global_prestamo")
                new_pid = "L-01"
                if not df_max.empty and df_max.iloc[0]['M']:
                    try: new_pid = f"L-{int(df_max.iloc[0]['M'].split('-')[1])+1:02d}"
                    except: pass
                
                st.write(f"ID Préstamo: **{new_pid}**")
                opts = {f"{r['IDSUCURSAL']} - {r['NOMBRESUCURSAL']} ({r['REGION']})": r['IDSUCURSAL'] for i,r in df_sucursales.iterrows()}
                sel_suc = st.selectbox("Asignar a Sucursal", list(opts.keys()))
                monto = st.number_input("Cantidad", min_value=100)
                
                if st.form_submit_button("Crear"):
                    if execute_dml("INSERT INTO v_global_prestamo VALUES (:1, :2, :3)", [new_pid, opts[sel_suc], monto]):
                        st.success("Creado!"); time.sleep(1); st.rerun()

    elif opcion == "Abonar/Editar":
        df_p = run_query("SELECT noprestamo, cantidad FROM v_global_prestamo")
        if not df_p.empty:
            opts = {f"{r['NOPRESTAMO']} (${r['CANTIDAD']})": r['NOPRESTAMO'] for i,r in df_p.iterrows()}
            sel = st.selectbox("Préstamo", list(opts.keys()))
            curr = df_p[df_p['NOPRESTAMO'] == opts[sel]]['CANTIDAD'].values[0]
            new_monto = st.number_input("Nuevo Saldo", value=float(curr))
            if st.button("Actualizar"):
                if execute_dml("UPDATE v_global_prestamo SET cantidad=:1 WHERE noprestamo=:2", [new_monto, opts[sel]]):
                    st.success("Actualizado"); time.sleep(1); st.rerun()

    elif opcion == "Eliminar":
        df_p = run_query("SELECT noprestamo FROM v_global_prestamo")
        if not df_p.empty:
            sel = st.selectbox("Préstamo", df_p['NOPRESTAMO'].tolist())
            if st.button("Eliminar"):
                if execute_dml("DELETE FROM v_global_prestamo WHERE noprestamo=:1", [sel]):
                    st.success("Eliminado"); time.sleep(1); st.rerun()

elif menu_principal == "🕵️ Auditoría Global":
    st.subheader("Auditoría Física de Nodos")
    tab1, tab2, tab3 = st.tabs(["N1 (Región A)", "N2 (Región B)", "N3 (Réplica)"])
    
    def show(link):
        c1, c2 = st.columns(2)
        with c1: st.caption("Sucursales"); st.dataframe(run_query(f"SELECT * FROM sucursal{link}"), use_container_width=True)
        with c2: st.caption("Préstamos"); st.dataframe(run_query(f"SELECT * FROM prestamo{link}"), use_container_width=True)

    with tab1: show("")
    with tab2: show("@link_n2")
    with tab3: show("@link_n3")