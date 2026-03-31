# ETL Zammad → PostgreSQL
 
**Pipeline ETL** desenvolupat en **Python** per extreure dades des de la API de **Zammad**, transformar-les i carregar-les en una base de dades **PostgreSQL** per a anàlisi i reporting.
 
---
 
## Descripció
 
Aquest projecte implementa un flux ETL complet:
 
1. **Extracció**: Obtenció de dades des de la API de Zammad (tickets, usuaris, organitzacions, estats, time entries i historial real de canvis per ticket)
2. **Transformació**: Neteja, normalització i enriquiment de dades, incloent la reconstrucció de línies de temps reals per ticket
3. **Càrrega**: Càrrega incremental a PostgreSQL amb estructura relacional optimitzada per a anàlisi BI
 
---
 
## Arquitectura
 
```
Zammad API → extract.py → transform.py → load_postgre.py → PostgreSQL
                                ↑
                          main.py (orquestrador)
```
 
### Components
 
| Fitxer | Descripció |
|---|---|
| `main.py` | Orquestrador del ETL |
| `extract.py` | Extracció de dades des de l'API (amb paginació i historial per ticket) |
| `transform.py` | Neteja i transformació de dades |
| `load_postgre.py` | Càrrega a PostgreSQL (creació de taules i upserts) |
| `load_sqlite.py` | Càrrega a SQLite (creació de taules i upserts) | (Desactivat en Default)
 
> El mòdul `load_sqlite.py` i `db.py` es van utilitzar durant la fase de desenvolupament i han estat substituïts per la implementació definitiva en PostgreSQL.
 
---
 
## Model de dades
 
El model s'estructura en tres capes:
 
**Taules dimensionals** — catàlegs de referència:
`users`, `organizations`, `ticket_states`, `time_entry_types`
 
**Taula central**:
`tickets` — connecta amb totes les dimensions
 
**Taules de fets i historial** — capturen l'activitat al llarg del temps:
`time_entries`, `ticket_state_history`, `ticket_event_history`, `fact_ticket_time`, `fact_ticket_time_enriched`
 
**Taula agregada per BI**:
`ticket_summary` — desnormalitzada i optimitzada per a consum directe en eines de visualització
 
---
 
## Historial real de canvis
 
Un dels punts clau del projecte és la integració de l'endpoint `/api/v1/ticket_history/{id}` de Zammad, que retorna tots els canvis individuals d'un ticket amb el seu timestamp exacte. Això permet reconstruir la línia de temps real de cada ticket, incloent transicions entre estats com ara obert, pendent, resolt o facturable.
 
Cada canvi s'emmagatzema amb `start_time`, `end_time` i `duration_h_m`, permetent anàlisis avançades com temps per estat, colls d'ampolla o cicles de vida complets.
 
> Nota: l'accés a aquest endpoint requereix un token amb permisos `admin` i `ticket.agent` explícitament activats.
 
---
 
## Configuració
 
Crear un fitxer `.env` basat en `.env.example`:
 
```env
ZAMMAD_TOKEN=your_token
ZAMMAD_URL=https://your-zammad-instance/api/v1
 
DB_HOST=your_host
DB_PORT=5432
DB_NAME=your_db
DB_USER=your_user
DB_PASSWORD=your_password
```
 
---
 
## Instal·lació
 
```bash
pip install -r requirements.txt
```
 
Dependències principals:
 
```
pandas
requests
psycopg2
python-dotenv
```
 
---
 
## Execució
 
```bash
python src/main.py
```
 
El procés realitza:
 
1. Extracció de tickets, usuaris, organitzacions, estats i tipus de temps
2. Extracció de l'historial real de canvis per a cada ticket
3. Transformació i neteja de dades
4. Creació de taules si no existeixen
5. Inserció o actualització de dades (upsert amb `ON CONFLICT`)
6. Generació de la taula agregada `ticket_summary`
 
---
 
## Característiques clau
 
- Paginació automàtica a l'API de Zammad
- Historial real de canvis d'estat per ticket (una crida per ticket)
- Transformació d'unitats de temps (1 unitat = 15 minuts)
- Upserts amb `ON CONFLICT` per evitar duplicats
- Normalització relacional completa
- Taula `ticket_summary` desnormalitzada per a consum directe en BI
- Preparat per a connexió amb Metabase, Apache Superset o Grafana
 
---
 
## Notes
 
- El fitxer `.env` no s'inclou al repositori per seguretat
- Cal tenir accés a la API de Zammad amb un token amb permisos `admin` i `ticket.agent`
- PostgreSQL ha d'estar disponible abans d'executar el script
- En cada execució, les taules de fets (`fact_ticket_time`, `fact_ticket_time_enriched`, `ticket_state_history`) es reconstrueixen completament via `TRUNCATE` previ a la càrrega
 
---
 
## Autora
 
**Cèlia Trullà**
 
Aquest projecte es va originar en el context de pràctiques professionals en entorn empresarial, com a part d'un procés d'integració i tractament de dades.
 
- GitHub: [https://github.com/ChampCTE](https://github.com/ChampCTE)
- Contacte: celia.trulla@gmail.com
 
---
 
## Llicència
 
Aquest projecte està destinat exclusivament a ús intern o educatiu. No es permet el seu ús amb fins comercials.
 
Per a qualsevol dubte o sol·licitud d'ús, contactar amb: celia.trulla@gmail.com
 
---
 
## Millores futures
 
- Programació periòdica de l'execució via Windows Task Scheduler (entorn actual)
- Preparar per a orquestració amb Airflow o contenidors Docker
- Connexió i configuració de Metabase per a visualització dels dashboards finals