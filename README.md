# ETL Zammad API

Este repositorio contiene un **ETL (Extract, Transform, Load)** para extraer información de Zammad, transformar los datos y cargarlos en bases de datos **SQLite** (entorno de pruebas) o **PostgreSQL** (entorno productivo).

## Tabla de Contenidos

- [Descripción](#descripción)  
- [Requisitos](#requisitos)  
- [Instalación](#instalación)  
- [Configuración](#configuración)  
- [Uso](#uso)  
- [Estructura del ETL](#estructura-del-etl)  
- [Conexión con Bases de Datos](#conexión-con-bases-de-datos)  
- [Notas](#notas)  

## Descripción

Este ETL permite:

1. **Extracción** de tickets, usuarios, organizaciones, estados, artículos y entradas de tiempo desde la API de Zammad.  
2. **Transformación** de datos:  
   - Conversión de unidades de tiempo (1 unidad = 15 minutos).  
   - Mapeo de IDs de usuarios y organizaciones a nombres legibles.  
   - Generación de resúmenes de actividad por ticket (pivot dinámico).  
3. **Carga** en SQLite (para pruebas) o PostgreSQL (producción).  

## Requisitos

- **Python >= 3.10**  
- Paquetes Python:


pandas
requests
psycopg2-binary # solo para PostgreSQL


- Acceso a la API de Zammad con **Token API**.  
- Entorno de pruebas con SQLite o entorno productivo con PostgreSQL.  

## Instalación

1. Clonar el repositorio:


```git clone https://github.com/ChampCTE/ETL-Zammad-API.git```

```cd ETL-Azmmad-API```


2. Crear un entorno virtual (opcional):


```python -m venv venv```

```source venv/bin/activate``` # Linux/macOS

```venv\Scripts\activate``` # Windows


3. Instalar dependencias:


```pip install -r requirements.txt```


## Configuración

1. Definir la URL de Zammad y el token de API como variable de entorno:


```export ZAMMAD_TOKEN="tu_token_api"``` # Linux/macOS

```set ZAMMAD_TOKEN="tu_token_api"``` # Windows


2. Editar `main.py` si deseas cambiar la ruta de la base de datos SQLite o los parámetros de PostgreSQL.

## Uso

Ejecutar el ETL completo:


```python src/main.py```


Esto realizará:

- Extracción de datos desde la API de Zammad  
- Transformación y limpieza de datos  
- Carga en la base de datos local (`data/etl_dromos_zammad.db`) o PostgreSQL si se configura  

## Estructura del ETL

- **main.py**: Orquestador del flujo ETL  
- **extract.py**: Funciones para extraer datos paginados desde Zammad  
- **transform.py**: Transformaciones de datos, principalmente entradas de tiempo  
- **load_sqlite.py**: Funciones para crear tablas y cargar datos en SQLite  
- **load_postgres.py**: Funciones para cargar datos en PostgreSQL (sin testeo completo)  

## Conexión con Bases de Datos

### SQLite (Pruebas)

- Base de datos en `data/etl_dromos_zammad.db`  
- Tablas: `tickets`, `time_entries`, `ticket_summary`  
- Compatible con cargas incrementales (upsert)  

### PostgreSQL (Producción)

- Se requiere `conn_params` con host, puerto, usuario, contraseña y nombre de base de datos  
- Tablas: `tickets`, `time_entries`, `ticket_activity_summary`, `ticket_summary`  
- Maneja pivot dinámico por tipo de actividad y cargas incrementales  

## Notas

- Todas las fechas se convierten a formato `YYYY-MM-DD HH:MM:SS`  
- La columna `time_unit` se transforma a `time_h_m` para lectura fácil (ej.: `1h 15m`)  
- La carga a PostgreSQL aún **no ha sido testeada** en producción  
- Repositorio preparado para entornos de pruebas; datos sensibles eliminados
