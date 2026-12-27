# inventory-ai-assistant

Asistente de inventario de repuestos industriales con PostgreSQL, Python y agentes de IA locales. Pregunta de negocio: ¿cómo reducir el capital inmovilizado sin comprometer la disponibilidad de repuestos críticos?

Estado: base de datos, datos sintéticos e indicadores de inventario. La API, el agente y la interfaz están pendientes.

## Requisitos

- Linux con Python 3.12 o superior y el módulo `venv`.
- Binarios de PostgreSQL 18 en `/usr/lib/postgresql/18/bin` (otra ruta: variable `PG_BIN`).

## Puesta en marcha

```bash
python3 -m venv .venv
.venv/bin/pip install --no-cache-dir -e '.[dev]'
./scripts/db.sh init     # crea el clúster en .pgdata/ (no usa sudo)
./scripts/db.sh start
.venv/bin/python -m inventory.load
.venv/bin/python -m inventory.report   # resumen de indicadores
.venv/bin/pytest
./scripts/db.sh stop
```

La carga no modifica una base que ya tenga productos. Las fórmulas y sus limitaciones están en [docs/indicadores.md](docs/indicadores.md).

## Conexión desde DBeaver

PostgreSQL, host `127.0.0.1`, puerto `54329`, base `inventory`, usuario `inventory`. La clave se genera al crear el clúster y queda en `.pgdata/password`.

## Datos

Todos los datos son **sintéticos**, generados con semilla fija por `src/inventory/synthetic.py`: 8 categorías, 15 proveedores, 150 productos, una bodega y cerca de 10.000 movimientos entre el 1 de diciembre de 2025 y el 30 de noviembre de 2026. No representan ninguna empresa y las conclusiones que se obtengan solo sirven como demostración.

Supuestos y limitaciones:

- El stock se calcula desde los movimientos (vista `product_stock`); la carga inicial es una entrada.
- El costo unitario es único por producto, en CLP; no hay historial de costos.
- Las ventas sin stock se recortan o se omiten y la demanda perdida no se registra.
- La base no impide por sí sola un stock negativo; la validación corresponderá a la capa de servicios.

## Desinstalación

Todo queda dentro de la carpeta del proyecto: detén la base y borra `.venv/` y `.pgdata/`.
