# Agente de ahorro

Responde en lenguaje natural con un modelo local. Está pensado para ahorrar y optimizar recursos: dónde hay dinero detenido, qué no puede agotarse y cómo repartir un presupuesto. Toma como base [este artículo](https://dev.to/aws/como-crear-un-agente-de-ia-desde-cero-open-source-local-y-gratis-k6d) sobre Strands Agents y Ollama.

## Cómo funciona

1. El sistema calcula los indicadores y entrega al agente una copia fija.
2. El modelo elige una o más herramientas de `src/inventory/tools.py`.
3. Las herramientas devuelven montos ya calculados y una recomendación definida por reglas.
4. El modelo redacta la respuesta.
5. `src/inventory/agent.py` busca en el texto SKU, montos y cantidades que no estén en los resultados. Si los hay, pide una corrección.
6. Si la respuesta sigue sin respaldo, el modelo falla o supera 3 minutos, contesta el sistema con los datos calculados. La API lo indica con `source: "system"`.

| Herramienta | Responde |
|---|---|
| `resumen_inventario` | Totales y valor por categoría |
| `buscar_producto` | Detalle de un producto |
| `capital_liberable` | Dónde hay excedente |
| `riesgo_de_quiebre` | Qué se agotaría antes de recibir una compra hecha hoy |
| `plan_de_compra` | Qué comprar primero, con o sin presupuesto |
| `productos_sin_salidas` | Qué lleva cierto número de días detenido |
| `mayor_rotacion` | Qué se renueva más |

El plan con presupuesto primero lleva cada producto a su punto de reorden, por prioridad, y luego usa el saldo para llegar al nivel objetivo.

## Fallas y escala

Ningún modelo de lenguaje garantiza respuestas correctas. Lo que se busca es que una falla del modelo no impida responder ni entregue cifras sin respaldo. Las pruebas cubren modelo caído, lento, vacío, en bucle, con herramientas inexistentes y con cifras inventadas. Si la base de datos está detenida, no hay datos y la API responde 503.

La notación O describe cómo crece el tiempo, no si la respuesta es correcta. Con `n` movimientos diarios y un período fijo, calcular los indicadores crece de forma prácticamente lineal, O(n):

| Productos | Movimientos por día y producto | Indicadores |
|---|---|---|
| 150 | 8.346 | 0,07 s |
| 600 | 33.384 | 0,29 s |
| 2.400 | 133.536 | 1,17 s |
| 9.600 | 534.144 | 4,71 s |

Se midió replicando los datos sintéticos en memoria, sin contar la consulta a la base. Cada herramienta entrega como máximo 10 filas, por lo que el texto que lee el modelo no crece con el inventario.

## Seguridad

- El agente no recibe conexión a la base ni herramientas de escritura: solo puede consultar.
- El modelo se ejecuta en el equipo. Si se cambia `OLLAMA_HOST` por un servidor remoto, las preguntas y los datos del inventario viajarán a ese servidor.
- `scripts/ollama.sh` desactiva las funciones de nube con `OLLAMA_NO_CLOUD=1`. Con el instalador normal, conviene definir esa variable y no usar modelos con el sufijo `cloud`.

## Costos y licencias

Todo es gratuito y no requiere cuentas ni claves: Strands Agents y `qwen3.5:4b` usan Apache 2.0, y el cliente de Python de Ollama, MIT.

## Evaluación

```bash
python -m inventory.evaluation
```

Hace 26 preguntas al modelo real y comprueba la herramienta usada, los datos esperados y que haya respondido el modelo y no el sistema. Resultados del 27 de diciembre de 2026 con `qwen3.5:4b`, Ollama 0.40.26 y una RTX 4050 de 6 GB:

| Versión | Aprobadas |
|---|---|
| Inicial | 9 de 12 |
| Control más estricto y preguntas nuevas | 12 de 20 |
| Sin penalización por repetición y con autocorrección | 20 de 20 |
| Recomendaciones calculadas y preguntas nuevas | 26 de 26 |

Las respuestas tardaron entre 0,5 y 7 segundos con el modelo ya cargado; la primera carga tomó más de un minuto.

Limitaciones:

- Es una muestra pequeña y parte de ella se usó para ajustar el agente: no equivale a una precisión del 100 %.
- El control no detecta una cifra real atribuida a otro producto ni un razonamiento equivocado. Por eso la API entrega también la evidencia (`evidence`).
- Sin GPU funciona, pero más lento; no se ha medido.
