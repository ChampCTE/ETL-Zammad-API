# ETL Zammad → PostgreSQL

**Pipeline ETL** desarrollado en **Python** para extraer datos desde la API de **Zammad**, transformarlos y cargarlos en una base de datos **PostgreSQL** para análisis y reporting.

## Descripción

Este proyecto implementa un flujo ETL completo:

1. **Extracción**: Obtención de datos desde la API de Zammad (tickets, usuarios, organizaciones, estados, time entries)
2. **Transformación**: Limpieza, normalización y enriquecimiento de datos.
3. **Load**: Carga incremental en PostgreSQL con estructura relacional optimizada para análisis

## Arquitectura

Zammad API → Extract → Transform → PostgreSQL

Componentes:
- main.py → Orquestador del ETL
- extract.py → Extracción de datos desde API (con paginación)
- transform.py → Limpieza y transformación de datos
- load_sqlite.py → Carga para SQLite (creación de tablas y upserts)
- db.py → Conexión de la Base de Datos
- load_postgres.py → Carga en PostgreSQL (creación de tablas y upserts)

## Configuración

# Variables de entorno

Crear un archivo .env basado en .env.example:

ZAMMAD_TOKEN=your_token

ZAMMAD_URL=your_url

DB_TYPE=postgres

DB_HOST=your_host

DB_PORT=5432

DB_NAME=your_db

DB_USER=your_user

DB_PASSWORD=your_password

## Instalación de dependencias

``` pip install -r requirements.txt ```

Dependencias principales:

pandas
requests
psycopg2
python-dotenv

## Ejecución
 
``` python main.py ```

El proceso realiza:

1. Extracción de datos desde Zammad
2. Transformación y limpieza
3. Creación de tablas si no existen
4. Inserción o actualización de datos (upsert)
5. Generación de tabla agregada (ticket_summary)

## Características clave

- Paginación automática en API
- Transformación de unidades de tiempo (15 minutos a horas)
- Upserts con ON CONFLICT
- Normalización relacional
- Preparado para análisis BI

## Notas

- El archivo .env no se incluye en el repositorio por seguridad
- Es necesario tener acceso a la API de Zammad
- PostgreSQL debe estar disponible antes de ejecutar el script

## Autor

Cèlia Trullà

Este proyecto se originó en el contexto de prácticas profesionales en entorno empresarial, como parte de un proceso de integración y tratamiento de datos.

GitHub: https://github.com/ChampCTE

Contacto: celia.trulla@gmail.com

### Licencia

Este proyecto está destinado exclusivamente a uso interno o educativo. No se permite su uso con fines comerciales.

Para cualquier duda o solicitud de uso, contactar con:
celia.trulla@gmail.com

## Mejoras futuras
- Actualmente ejecutado mediante scheduler local (Windows Task Scheduler).
- Preparado para futura orquestación con Airflow o Docker.