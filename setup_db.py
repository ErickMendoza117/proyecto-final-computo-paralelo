import oracledb
import time
import sys

# Configuración
PASSWORD = "oracle"
USER = "system"
SERVICE = "xepdb1"

# Nodos (Docker)
NODES = {
    "N1": {"host": "localhost", "port": 1521, "dns_name": "oracle_n1"},
    "N2": {"host": "localhost", "port": 1522, "dns_name": "oracle_n2"},
    "N3": {"host": "localhost", "port": 1523, "dns_name": "oracle_n3"}
}

# DDL Tablas
DDL_SUCURSAL = """
    CREATE TABLE sucursal (
        idsucursal VARCHAR2(5),
        nombresucursal VARCHAR2(15),
        ciudadsucursal VARCHAR2(15),
        activos NUMBER,
        region VARCHAR2(2),
        CONSTRAINT pk_sucursal PRIMARY KEY (idsucursal)
    )
"""

DDL_PRESTAMO = """
    CREATE TABLE prestamo (
        noprestamo VARCHAR2(15),
        idsucursal VARCHAR2(5),
        cantidad NUMBER,
        CONSTRAINT pk_prestamo PRIMARY KEY (noprestamo)
    )
"""

# Datos Semilla
DATA_SUCURSAL = [
    ('S0001', 'Downtown',   'Brooklyn',   900000, 'A'),
    ('S0002', 'Redwood',    'Palo Alto',  2100000, 'A'),
    ('S0003', 'Perryridge', 'Horseneck',  1700000, 'A'),
    ('S0004', 'Mianus',     'Horseneck',  400200, 'A'),
    ('S0005', 'Round Hill', 'Horseneck',  8000000, 'B'),
    ('S0006', 'Pownal',     'Bennington', 400000, 'B'),
    ('S0007', 'North Town', 'Rye',        3700000, 'B'),
    ('S0008', 'Brighton',   'Brooklyn',   7000000, 'B'),
    ('S0009', 'Central',    'Rye',        400280, 'B')
]

DATA_PRESTAMO = [
    ('L-17', 'S0001', 1000),
    ('L-23', 'S0002', 2000),
    ('L-15', 'S0003', 1500),
    ('L-14', 'S0001', 1500),
    ('L-93', 'S0004', 500),
    ('L-11', 'S0005', 900),
    ('L-16', 'S0003', 1300),
    ('L-20', 'S0007', 7500),
    ('L-21', 'S0009', 570)
]

SUCURSAL_REGION_MAP = {row[0]: row[4] for row in DATA_SUCURSAL}

def get_conn(node_key):
    dsn = f"{NODES[node_key]['host']}:{NODES[node_key]['port']}/{SERVICE}"
    return oracledb.connect(user=USER, password=PASSWORD, dsn=dsn)

def safe_drop(cursor, object_type, object_name):
    try: cursor.execute(f"DROP {object_type} {object_name}")
    except: pass

def wait_for_db():
    print("⏳ Verificando disponibilidad real de los nodos...")
    for key in NODES:
        retries = 10
        while retries > 0:
            try:
                with get_conn(key) as conn:
                    cursor = conn.cursor()
                    cursor.execute("SELECT 1 FROM DUAL")
                    print(f"   ✅ {key} está listo.")
                    break
            except Exception:
                time.sleep(3); retries -= 1
        if retries == 0:
            print(f"   ❌ Error: {key} no responde."); sys.exit(1)

def clean_and_setup():
    print("\n🔧 Iniciando Setup (Con Integridad en Cascada)...")
    
    # 1. Tablas
    for key in NODES:
        print(f"   🧹 Preparando tablas en {key}...")
        try:
            with get_conn(key) as conn:
                cur = conn.cursor()
                # Drops de limpieza
                for t in ["trig_insert_sucursal", "trig_update_sucursal", "trig_delete_sucursal", 
                          "trig_insert_prestamo", "trig_update_prestamo", "trig_delete_prestamo"]:
                    safe_drop(cur, "TRIGGER", t)
                safe_drop(cur, "VIEW", "v_global_sucursal")
                safe_drop(cur, "VIEW", "v_global_prestamo")
                safe_drop(cur, "TABLE", "prestamo CASCADE CONSTRAINTS")
                safe_drop(cur, "TABLE", "sucursal CASCADE CONSTRAINTS")
                safe_drop(cur, "DATABASE LINK", "link_n1")
                safe_drop(cur, "DATABASE LINK", "link_n2")
                safe_drop(cur, "DATABASE LINK", "link_n3")
                
                cur.execute(DDL_SUCURSAL)
                cur.execute(DDL_PRESTAMO)
                conn.commit()
        except Exception as e:
            print(f"❌ Error en {key}: {e}"); sys.exit(1)

    # 2. Links
    print("   🔗 Creando Database Links...")
    try:
        with get_conn("N1") as conn:
            cur = conn.cursor()
            cur.execute(f"CREATE DATABASE LINK link_n2 CONNECT TO {USER} IDENTIFIED BY {PASSWORD} USING '{NODES['N2']['dns_name']}:1521/{SERVICE}'")
            cur.execute(f"CREATE DATABASE LINK link_n3 CONNECT TO {USER} IDENTIFIED BY {PASSWORD} USING '{NODES['N3']['dns_name']}:1521/{SERVICE}'")
        with get_conn("N2") as conn:
            cur = conn.cursor()
            cur.execute(f"CREATE DATABASE LINK link_n1 CONNECT TO {USER} IDENTIFIED BY {PASSWORD} USING '{NODES['N1']['dns_name']}:1521/{SERVICE}'")
    except Exception as e: print(f"❌ Error links: {e}")

    # 3. Datos
    print("   📦 Distribuyendo datos iniciales...")
    try:
        c1 = get_conn("N1"); c2 = get_conn("N2")
        cur1 = c1.cursor(); cur2 = c2.cursor()
        
        for row in DATA_SUCURSAL:
            sql = "INSERT INTO sucursal VALUES (:1, :2, :3, :4, :5)"
            if row[4] == 'A': cur1.execute(sql, row)
            else: cur2.execute(sql, row)
            
        for row in DATA_PRESTAMO:
            region = SUCURSAL_REGION_MAP.get(row[1], 'A')
            sql = "INSERT INTO prestamo VALUES (:1, :2, :3)"
            if region == 'A': cur1.execute(sql, row)
            else: cur2.execute(sql, row)

        c1.commit(); c2.commit(); c1.close(); c2.close()
    except Exception as e: print(f"❌ Error Datos: {e}"); sys.exit(1)

    # 4. Replica N3
    print("   📸 Configurando Réplica en Nodo 3...")
    try:
        with get_conn("N3") as conn:
            cur = conn.cursor()
            for row in DATA_SUCURSAL: cur.execute("INSERT INTO sucursal VALUES (:1, :2, :3, :4, :5)", row)
            for row in DATA_PRESTAMO: cur.execute("INSERT INTO prestamo VALUES (:1, :2, :3)", row)
            conn.commit()
    except: pass

    # 5. Triggers
    print("   ✨ Configurando Triggers de Integridad...")
    with get_conn("N1") as conn:
        cursor = conn.cursor()
        
        # SUCURSAL
        cursor.execute("CREATE OR REPLACE VIEW v_global_sucursal AS SELECT * FROM sucursal UNION ALL SELECT * FROM sucursal@link_n2")
        
        cursor.execute("""
            CREATE OR REPLACE TRIGGER trig_insert_sucursal
            INSTEAD OF INSERT ON v_global_sucursal FOR EACH ROW
            BEGIN
                IF :new.region = 'A' THEN INSERT INTO sucursal VALUES (:new.idsucursal, :new.nombresucursal, :new.ciudadsucursal, :new.activos, :new.region);
                ELSIF :new.region = 'B' THEN INSERT INTO sucursal@link_n2 VALUES (:new.idsucursal, :new.nombresucursal, :new.ciudadsucursal, :new.activos, :new.region);
                END IF;
                INSERT INTO sucursal@link_n3 VALUES (:new.idsucursal, :new.nombresucursal, :new.ciudadsucursal, :new.activos, :new.region);
            END;
        """)

        # UPDATE SUCURSAL (NUEVO)
        cursor.execute("""
            CREATE OR REPLACE TRIGGER trig_update_sucursal
            INSTEAD OF UPDATE ON v_global_sucursal FOR EACH ROW
            BEGIN
                -- Intenta actualizar en local, remoto y replica
                UPDATE sucursal SET nombresucursal=:new.nombresucursal, ciudadsucursal=:new.ciudadsucursal, activos=:new.activos, region=:new.region WHERE idsucursal=:old.idsucursal;
                UPDATE sucursal@link_n2 SET nombresucursal=:new.nombresucursal, ciudadsucursal=:new.ciudadsucursal, activos=:new.activos, region=:new.region WHERE idsucursal=:old.idsucursal;
                UPDATE sucursal@link_n3 SET nombresucursal=:new.nombresucursal, ciudadsucursal=:new.ciudadsucursal, activos=:new.activos, region=:new.region WHERE idsucursal=:old.idsucursal;
            END;
        """)
        
        # DELETE SUCURSAL (Con Integridad en Cascada Explícita)
        # Esto soluciona el problema de que en el NODO 3 no se borraban los préstamos
        cursor.execute("""
            CREATE OR REPLACE TRIGGER trig_delete_sucursal
            INSTEAD OF DELETE ON v_global_sucursal FOR EACH ROW
            BEGIN
                -- 1. Borrar Préstamos Hijos primero (Cascada Manual) en TODOS los nodos
                DELETE FROM prestamo WHERE idsucursal = :old.idsucursal;
                DELETE FROM prestamo@link_n2 WHERE idsucursal = :old.idsucursal;
                DELETE FROM prestamo@link_n3 WHERE idsucursal = :old.idsucursal;

                -- 2. Borrar la Sucursal Padre
                DELETE FROM sucursal WHERE idsucursal = :old.idsucursal;
                DELETE FROM sucursal@link_n2 WHERE idsucursal = :old.idsucursal;
                DELETE FROM sucursal@link_n3 WHERE idsucursal = :old.idsucursal;
            END;
        """)
        
        # PRESTAMO
        cursor.execute("CREATE OR REPLACE VIEW v_global_prestamo AS SELECT * FROM prestamo UNION ALL SELECT * FROM prestamo@link_n2")

        cursor.execute("""
            CREATE OR REPLACE TRIGGER trig_insert_prestamo
            INSTEAD OF INSERT ON v_global_prestamo FOR EACH ROW
            DECLARE v_region VARCHAR2(2);
            BEGIN
                BEGIN SELECT region INTO v_region FROM v_global_sucursal WHERE idsucursal = :new.idsucursal;
                EXCEPTION WHEN NO_DATA_FOUND THEN v_region := 'A'; END;

                IF v_region = 'A' THEN INSERT INTO prestamo VALUES (:new.noprestamo, :new.idsucursal, :new.cantidad);
                ELSIF v_region = 'B' THEN INSERT INTO prestamo@link_n2 VALUES (:new.noprestamo, :new.idsucursal, :new.cantidad);
                END IF;
                INSERT INTO prestamo@link_n3 VALUES (:new.noprestamo, :new.idsucursal, :new.cantidad);
            END;
        """)

        cursor.execute("""
            CREATE OR REPLACE TRIGGER trig_delete_prestamo
            INSTEAD OF DELETE ON v_global_prestamo FOR EACH ROW
            BEGIN
                DELETE FROM prestamo WHERE noprestamo = :old.noprestamo;
                DELETE FROM prestamo@link_n2 WHERE noprestamo = :old.noprestamo;
                DELETE FROM prestamo@link_n3 WHERE noprestamo = :old.noprestamo;
            END;
        """)

        cursor.execute("""
            CREATE OR REPLACE TRIGGER trig_update_prestamo
            INSTEAD OF UPDATE ON v_global_prestamo FOR EACH ROW
            BEGIN
                UPDATE prestamo SET cantidad=:new.cantidad WHERE noprestamo=:old.noprestamo;
                UPDATE prestamo@link_n2 SET cantidad=:new.cantidad WHERE noprestamo=:old.noprestamo;
                UPDATE prestamo@link_n3 SET cantidad=:new.cantidad WHERE noprestamo=:old.noprestamo;
            END;
        """)

        conn.commit()
    
    print("\n✅ DB Actualizada: Trigger de Integridad en Cascada aplicado.")

if __name__ == "__main__":
    wait_for_db()
    clean_and_setup()