# inventory-ai-assistant

Asistente de inventario para repuestos industriales. Ayuda a responder una pregunta de negocio: **¿cómo reducir el capital inmovilizado sin comprometer la disponibilidad de repuestos críticos?**

Todo es gratuito y se ejecuta en tu equipo, incluido el modelo de lenguaje.

![Vista de decisiones: porcentaje de excedente y plan de compra con presupuesto](docs/img/decisiones.png)

## Qué muestra

Con los datos de ejemplo, que son **sintéticos**, al 30 de noviembre de 2026:

- El 57 % del valor del inventario ($181.958.582 de $320.094.409) supera el nivel objetivo. Es una estimación, no un ahorro garantizado.
- 2 repuestos críticos podrían agotarse antes de recibir un pedido hecho ese día.
- Reponer todo lo sugerido costaría $49.508.378. Con un presupuesto menor, el plan prioriza los críticos.

| Productos | Asistente |
|---|---|
| ![Lista de productos por reponer con su nivel de stock](docs/img/productos.png) | ![Respuesta del asistente con un plan de compra](docs/img/asistente.png) |

## Cómo funciona

```mermaid
flowchart LR
    ui["Interfaz (React)"] --> api["API (FastAPI)"]
    api --> reglas["Reglas e indicadores (Python)"]
    reglas --> bd[("PostgreSQL")]
    api --> agente["Agente (Strands)"]
    agente --> modelo["Modelo local (Ollama)"]
    agente -->|solo lectura| copia["Copia fija de los indicadores"]
    reglas --> copia
```

| Decisión | Motivo |
|---|---|
| Los cálculos los hace Python, no el modelo | Un modelo de lenguaje puede inventar cifras |
| El agente solo consulta y sus cifras se contrastan con los datos | Una respuesta equivocada no altera el inventario |
| Si el modelo falla, responde el sistema | El asistente sigue siendo útil sin el modelo |
| El stock se calcula desde los movimientos, que no se editan ni se borran | Cada cantidad se puede rastrear |
| Una sola aplicación y una bodega | El problema no exige más infraestructura |

Las fórmulas están en [docs/indicadores.md](docs/indicadores.md) y el diseño del agente, su evaluación y sus límites, en [docs/agente.md](docs/agente.md).

## Requisitos

- Windows, macOS o Linux con Python 3.12 o superior.
- [Node.js](https://nodejs.org/) 22.12 o superior, para la interfaz web.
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

La carga no modifica una base que ya tenga productos. También aplica las migraciones pendientes (`src/inventory/migrations/`), sin borrar los datos existentes.

## Interfaz web

Con la base iniciada, compila la interfaz una vez y arranca el servidor:

```bash
cd frontend
npm ci
npm run build
cd ..
python -m uvicorn inventory.api:app --host 127.0.0.1 --port 8000
```

Abre <http://127.0.0.1:8000>. Debe indicar que el 57 % del valor del inventario supera el nivel objetivo.

| Vista | Uso |
|---|---|
| Decisiones | Qué comprar con un presupuesto, qué dejar de comprar y dónde está el dinero |
| Productos | Buscar, filtrar, crear y editar; nivel de stock frente al punto de reorden y al objetivo |
| Movimientos | Registrar entradas, salidas y ajustes con el stock resultante a la vista |
| Asistente | Preguntas en lenguaje natural, con los datos usados en cada respuesta |

Para modificarla, deja la API en ejecución y, en otra terminal, usa `npm run dev` dentro de `frontend/`: los cambios se ven al instante en <http://localhost:5173>. Las pruebas se ejecutan con `npm test`. `node_modules/` ocupa cerca de 260 MB y puede borrarse después de compilar.

## API

El mismo servidor entrega la API, aunque la interfaz no esté compilada. La documentación interactiva queda en <http://127.0.0.1:8000/docs>.

| Ruta | Uso |
|---|---|
| `/api/categories`, `/api/suppliers` | Listar y crear |
| `/api/products`, `/api/products/{id}` | Buscar, crear, consultar con stock y editar |
| `/api/movements` | Historial y registro de entradas, salidas y ajustes |
| `/api/indicators/summary` | Resumen de capital, excedente y compras |
| `/api/indicators/products` | Indicadores de cada producto |
| `/api/indicators/purchases` | Compras sugeridas por prioridad |
| `/api/indicators/plan` | Plan de compra, con `budget` opcional |
| `/api/indicators/risks` | Repuestos que se agotarían antes de recibir un pedido |
| `/api/assistant` | Preguntas en lenguaje natural, solo de consulta |

- Un movimiento que deje stock negativo se rechaza, incluso con peticiones simultáneas.
- Cada movimiento lleva un `request_id` (UUID): repetir la misma solicitud no lo duplica.
- Los movimientos no se editan ni se borran; los errores se corrigen con un ajuste.
- Registrar un movimiento le asigna la fecha actual y adelanta la fecha de corte de los indicadores. Con los datos de ejemplo, que terminan el 30 de noviembre de 2026, los días intermedios cuentan como días sin demanda.

`DATABASE_URL` permite usar otra base, con formato `postgresql+psycopg://usuario:clave@host:puerto/base`. Las pruebas crean y eliminan bases temporales `inventory_test_*`, por lo que ese usuario necesita permiso para crear bases.

## Asistente

Requiere [Ollama](https://ollama.com/download) y el modelo (3,3 GB). Una GPU lo acelera, pero no es obligatoria.

En Windows, macOS o Linux, con Ollama instalado y en ejecución:

```bash
ollama pull qwen3.5:4b
```

O dentro del proyecto, sin `sudo`, en Linux x86-64 (unos 6 GB en `.ollama/`; requiere `curl` y `zstd`):

```bash
./scripts/ollama.sh install   # solo la primera vez
./scripts/ollama.sh start
```

Luego, con la base iniciada:

```bash
python -m inventory.chat
```

Ejemplos: «¿Dónde puedo ahorrar?», «Tengo 2 millones, ¿qué compro primero?», «¿Qué repuestos críticos corren riesgo de agotarse?».

También responde en la interfaz web y en `POST /api/assistant` de la API. Variables opcionales: `INVENTORY_MODEL` (otro modelo con soporte de herramientas) y `OLLAMA_HOST` (por defecto `http://127.0.0.1:11434`). Para detenerlo: `./scripts/ollama.sh stop`.

## Seguridad

La aplicación **no tiene inicio de sesión**: úsala solo en `127.0.0.1` y no la publiques en una red. Para ese uso local:

- Solo atiende peticiones dirigidas a `localhost` o `127.0.0.1`, y rechaza escrituras iniciadas desde otros sitios web.
- Valida todas las entradas, limita cada solicitud a 256 KB y no muestra detalles internos en los errores.
- Las cabeceras impiden cargar código externo e incrustar la página en otro sitio. La excepción es `/docs`, que carga su visor desde internet.
- El agente no tiene acceso a la base ni herramientas de escritura.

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

Con Docker, `docker compose down -v` elimina la base y sus datos. Con `scripts/db.sh`, detén la base y borra `.pgdata/` y `.pgrun/`. En ambos casos, borra también `.venv/`, `frontend/node_modules/` y `frontend/dist/`. Si usaste `scripts/ollama.sh`, detén Ollama y borra `.ollama/`.
