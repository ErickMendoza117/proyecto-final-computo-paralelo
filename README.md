# Sistema Bancario Distribuido 🏦

Este proyecto implementa un sistema bancario distribuido utilizando **Oracle Database** y **Python**. Simula un entorno con múltiples sucursales y préstamos distribuidos en diferentes nodos geográficos, manteniendo la integridad y consistencia de los datos mediante replicación y fragmentación.

## 🚀 Características

*   **Arquitectura Distribuida**: 3 nodos de base de datos Oracle (Región A, Región B, Réplica Global).
*   **Transparencia de Ubicación**: El usuario interactúa con el sistema sin saber dónde están físicamente los datos.
*   **Fragmentación Horizontal**: Los datos se distribuyen automáticamente según la región de la sucursal.
*   **Replicación Automática**: Todos los datos se replican en un nodo central de respaldo.
*   **Integridad Referencial Distribuida**: Eliminación en cascada que abarca múltiples nodos.
*   **Interfaz Gráfica**: Panel de control web construido con Streamlit.

## 📋 Prerrequisitos

*   [Docker Desktop](https://www.docker.com/products/docker-desktop/) instalado y corriendo.
*   [Python 3.9+](https://www.python.org/downloads/) instalado.

## 🛠️ Instalación y Configuración

1.  **Clonar el repositorio**
    ```bash
    git clone https://github.com/ErickMendoza117/proyecto-final-computo-paralelo.git
    cd proyecto-final-computo-paralelo
    ```

2.  **Crear entorno virtual (Opcional pero recomendado)**
    ```bash
    python -m venv venv
    # En Windows:
    .\venv\Scripts\activate
    # En Mac/Linux:
    source venv/bin/activate
    ```

3.  **Instalar dependencias**
    ```bash
    pip install -r requirements.txt
    ```

4.  **Iniciar los contenedores de Base de Datos**
    Esto descargará e iniciará 3 contenedores de Oracle XE. La primera vez puede tardar varios minutos.
    ```bash
    docker-compose up -d
    ```

5.  **Configurar la Base de Datos**
    Ejecuta el script de configuración para crear tablas, links, triggers y datos de prueba.
    ```bash
    python setup_db.py
    ```
    *Espera a que el script termine y muestre "✅ DB Actualizada".*

## ▶️ Ejecución

Para iniciar la aplicación web:

```bash
streamlit run app_banco.py
```

La aplicación se abrirá automáticamente en tu navegador (usualmente en `http://localhost:8501`).

## 📂 Estructura del Proyecto

*   `app_banco.py`: Aplicación principal (Frontend Streamlit).
*   `setup_db.py`: Script de inicialización de BD (DDL, Triggers, Datos semilla).
*   `docker-compose.yml`: Definición de los 3 nodos Oracle.
*   `REPORTE_PROYECTO.md`: Documentación detallada de la arquitectura y lógica del sistema.

## 🔍 Detalles Técnicos

*   **Nodo 1 (Puerto 1521)**: Master Región A.
*   **Nodo 2 (Puerto 1522)**: Región B.
*   **Nodo 3 (Puerto 1523)**: Réplica completa (Solo lectura/Auditoría).
