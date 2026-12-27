# Indicadores de inventario

Se calculan en `src/inventory/analytics.py`. La fecha de corte es la del último movimiento, no la fecha actual. Los montos son a costo, en CLP.

| Indicador | Definición |
|---|---|
| Valorización | `stock × costo unitario` |
| Sin movimiento | Con stock y sin salidas en los últimos 180 días |
| Rotación anual | Unidades salidas / stock promedio de cierre diario, en los últimos 365 días (o el historial disponible, anualizado) |
| Cobertura (días) | `stock / demanda diaria media` de los últimos 90 días; sin dato si no hubo demanda |
| ABC | Por costo consumido: A hasta completar el 80 %, B hasta el 95 %, C el resto y los productos sin consumo |
| XYZ | Coeficiente de variación de la demanda en 12 tramos de 30 días: X ≤ 0,5; Y ≤ 1,0; Z el resto y sin demanda |
| Punto de reorden | `⌈d × L + z × σ × √L⌉`: `d` y `σ` diarias de 90 días, `L` plazo del proveedor en días, `z` 2,05 si es crítico y 1,28 si no. Un crítico nunca baja de su stock mínimo |
| Nivel objetivo | `punto de reorden + ⌈d × 30⌉` |
| Compra sugerida | Si `stock ≤ punto de reorden`, `objetivo − stock` |
| Excedente | `máx(0, stock − objetivo) × costo` |
| Prioridad de compra | Críticos primero, luego menor cobertura y clase ABC |

## Por qué estos métodos

- **ABC/XYZ** cruza cuánto pesa un repuesto en el gasto con cuán predecible es su demanda. Un AX admite reposición ajustada; un AZ crítico necesita más resguardo.
- **Punto de reorden** cubre la demanda esperada durante el plazo de entrega y agrega un margen proporcional a su variabilidad.
- **Excedente** aproxima cuánto capital podría liberarse sin bajar del nivel objetivo.

## Limitaciones

- Los datos son sintéticos: los resultados demuestran el método, no describen un negocio.
- No se registran órdenes en tránsito, por lo que se puede sugerir algo ya pedido.
- La demanda perdida por quiebres no se observa, así que la demanda puede estar subestimada.
- El stock de seguridad supone demanda diaria independiente y aproximadamente normal. En repuestos de demanda intermitente es solo una referencia; `z` no equivale a un nivel de servicio medido.
- El plazo de cada proveedor se supone fijo y el costo unitario constante.
- Los umbrales (80/95, 0,5/1,0, 90, 180 y 30 días, `z`) son supuestos ajustables.

El excedente depende mucho de los días de demanda que se suman al punto de reorden. Conviene informarlo con su supuesto y no como un ahorro garantizado.
