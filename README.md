# inventory-ai-assistant

Asistente de inventario de repuestos industriales con PostgreSQL, Python y agentes de IA locales. Pregunta de negocio: ¿cómo reducir el capital inmovilizado sin comprometer la disponibilidad de repuestos críticos?

Estado: base de datos, datos sintéticos, indicadores y API. El agente y la interfaz están pendientes.

El agente estará orientado al ahorro y la optimización de recursos: detectar capital inmovilizado, evitar quiebres de repuestos críticos y priorizar compras, siempre con cifras calculadas por el sistema.

## Requisitos

- Windows, macOS o Linux con Python 3.12 o superior.
- PostgreSQL 18, por una de estas vías:
  - **Docker** con Compose: la más simple y válida en los tres sistemas.
  - **Sin Docker, solo Linux**: binarios de PostgreSQL 18 instalados; `scripts/db.sh` crea un clúster propio dentro del proyecto, sin `sudo`.
  - **Un servidor propio**: indica su dirección en `DATABASE_URL`.

## Puesta en marcha

1. Crea y activa el entorno virtual.

   Linux y macOS:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

   Windows (PowerShell):

   ```powershell
   py -m venv .venv
   .venv\Scripts\Activate.ps1
   ```

2. Instala las dependencias con las versiones probadas.

   ```bash
   python -m pip install -c constraints.txt -e ".[dev]"
   ```

3. Inicia la base con Docker:

   ```bash
   docker compose up -d --wait
   ```

   O sin Docker, en Linux (otra ruta de binarios: variable `PG_BIN`):

   ```bash
   ./scripts/db.sh init
   ./scripts/db.sh start
   ```

4. Carga los datos y comprueba la instalación.

   ```bash
   python -m inventory.load
   python -m inventory.report
   python -m pytest
   ```

   El informe debe mostrar un inventario a costo de $320.094.409 al 30 de noviembre de 2026. Si la base no responde, las pruebas de integración aparecen como omitidas (`skipped`).

Para detener la base: `docker compose stop` o `./scripts/db.sh stop`. Si existe la carpeta `.pgdata/`, el proyecto usa ese clúster en lugar del de Docker.

La carga no modifica una base que ya tenga productos. Las fórmulas y sus limitaciones están en [docs/indicadores.md](docs/indicadores.md).

La carga también aplica las migraciones pendientes (`src/inventory/migrations/`), sin borrar los datos existentes.

## API

Con la base iniciada:

```bash
python -m uvicorn inventory.api:app --host 127.0.0.1 --port 8000
```

La documentación interactiva queda en <http://127.0.0.1:8000/docs>.

| Ruta | Uso |
|---|---|
| `/categories`, `/suppliers` | Listar y crear |
| `/products`, `/products/{id}` | Buscar, crear, consultar con stock y editar |
| `/movements` | Historial y registro de entradas, salidas y ajustes |
| `/indicators/summary` | Resumen de capital, excedente y compras |
| `/indicators/products` | Indicadores de cada producto |
| `/indicators/purchases` | Compras sugeridas por prioridad |

- Un movimiento que deje stock negativo se rechaza, incluso con peticiones simultáneas.
- Cada movimiento lleva un `request_id` (UUID): repetir la misma solicitud no lo duplica.
- Los movimientos no se editan ni se borran; los errores se corrigen con un ajuste.
- La API no tiene autenticación. Úsala solo en `127.0.0.1` y no la publiques en una red.
- Registrar un movimiento le asigna la fecha actual y adelanta la fecha de corte de los indicadores. Con los datos de ejemplo, que terminan el 30 de noviembre de 2026, los días intermedios cuentan como días sin demanda.

`DATABASE_URL` permite usar otra base, con formato `postgresql+psycopg://usuario:clave@host:puerto/base`. Las pruebas crean y eliminan bases temporales `inventory_test_*`, por lo que ese usuario necesita permiso para crear bases.

## Conexión desde DBeaver

PostgreSQL, host `127.0.0.1`, puerto `54329`, base `inventory`, usuario `inventory`. Con Docker la clave es `inventory`, solo para desarrollo. Con `scripts/db.sh` se genera al crear el clúster y queda en `.pgdata/password`.

## Datos

Todos los datos son **sintéticos**, generados con semilla fija por `src/inventory/synthetic.py`: 8 categorías, 15 proveedores, 150 productos, una bodega y cerca de 10.000 movimientos entre el 1 de diciembre de 2025 y el 30 de noviembre de 2026. No representan ninguna empresa y las conclusiones que se obtengan solo sirven como demostración.

Supuestos y limitaciones:

- El stock se calcula desde los movimientos (vista `product_stock`); la carga inicial es una entrada.
- El costo unitario es único por producto, en CLP; no hay historial de costos.
- Las ventas sin stock se recortan o se omiten y la demanda perdida no se registra.
- El stock negativo se impide en la capa de servicios (`services.py`); una escritura directa por SQL evita esa validación.

## Desinstalación

Con Docker, `docker compose down -v` elimina la base y sus datos. Con `scripts/db.sh`, detén la base y borra `.pgdata/` y `.pgrun/`. En ambos casos, borra también `.venv/`.
