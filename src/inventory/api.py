"""Expone el inventario mediante una API REST local."""

import logging
from collections.abc import Iterator
from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, Query, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session
from starlette.middleware.trustedhost import TrustedHostMiddleware

from inventory import agent, savings, schemas, services
from inventory.analytics import Metrics, purchase_priority
from inventory.db import PROJECT, make_engine
from inventory.models import Category, Supplier

logger = logging.getLogger(__name__)
app = FastAPI(title="Inventory AI Assistant", version="0.1.0")
# La API no tiene autenticación: solo atiende peticiones locales.
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"]
)
# La consulta más larga del asistente ocupa menos, incluso con escapes JSON.
MAX_BODY = 256 * 1024
HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
}
# Los gráficos aplican estilos en línea; los scripts solo se cargan del sitio.
CONTENT_POLICY = (
    "default-src 'self'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; font-src 'self' data:; object-src 'none'; "
    "base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
)
router = APIRouter(prefix="/api")
engine = make_engine()


def _rejection(request: Request) -> JSONResponse | None:
    if request.method in ("GET", "HEAD"):
        return None
    # El navegador informa si la petición nace en otro sitio o puerto.
    if request.headers.get("sec-fetch-site", "none") not in (
            "same-origin", "none"):
        return JSONResponse(
            {"detail": "Solicitud de otro sitio rechazada."}, status_code=403)
    if "transfer-encoding" in request.headers:
        return JSONResponse(
            {"detail": "Falta el tamaño de la solicitud."}, status_code=411)
    if int(request.headers.get("content-length", 0)) > MAX_BODY:
        return JSONResponse(
            {"detail": "La solicitud es demasiado grande."}, status_code=413)
    return None


@app.middleware("http")
async def protect(request: Request, call_next):
    response = _rejection(request) or await call_next(request)
    response.headers.update(HEADERS)
    # La documentación interactiva carga su código desde un CDN.
    if request.url.path != "/docs":
        response.headers["Content-Security-Policy"] = CONTENT_POLICY
    return response


def get_session() -> Iterator[Session]:
    with Session(engine) as session, session.begin():
        yield session


# El alcance "function" confirma la transacción antes de responder.
Db = Annotated[Session, Depends(get_session, scope="function")]
Limit = Annotated[int, Query(ge=1, le=200)]
Offset = Annotated[int, Query(ge=0, le=1_000_000)]


@app.exception_handler(services.NotFound)
def not_found(_: Request, error: services.NotFound) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, status_code=404)


@app.exception_handler(services.Conflict)
def conflict(_: Request, error: services.Conflict) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, status_code=409)


@app.exception_handler(OperationalError)
def unavailable(_: Request, error: OperationalError) -> JSONResponse:
    logger.error("Falló la conexión con la base", exc_info=error)
    return JSONResponse(
        {"detail": "La base de datos no está disponible."}, status_code=503
    )


def _product(item: services.ProductStock) -> schemas.ProductOut:
    fields = schemas.ProductIn.model_fields
    return schemas.ProductOut(
        id=item.product.id,
        stock=item.stock,
        **{name: getattr(item.product, name) for name in fields},
    )


def _indicator(metrics: Metrics) -> schemas.IndicatorOut:
    values = asdict(metrics)
    product = values.pop("product")
    return schemas.IndicatorOut(
        product_id=product["id"],
        **{key: product[key] for key in ("sku", "name", "category",
                                         "is_critical", "lead_time_days",
                                         "unit_cost")},
        **values,
    )


@router.get("/categories")
def list_categories(db: Db) -> list[schemas.CategoryOut]:
    return services.list_all(db, Category)


@router.post("/categories", status_code=201)
def create_category(data: schemas.CategoryIn, db: Db) -> schemas.CategoryOut:
    return services.create_named(db, Category(**data.model_dump()))


@router.get("/suppliers")
def list_suppliers(db: Db) -> list[schemas.SupplierOut]:
    return services.list_all(db, Supplier)


@router.post("/suppliers", status_code=201)
def create_supplier(data: schemas.SupplierIn, db: Db) -> schemas.SupplierOut:
    return services.create_named(db, Supplier(**data.model_dump()))


@router.get("/products")
def list_products(
    db: Db,
    search: Annotated[
        str | None, Query(max_length=120, pattern=r"^[^\x00]*$")
    ] = None,
    category_id: schemas.Id | None = None,
    limit: Limit = 50,
    offset: Offset = 0,
) -> list[schemas.ProductOut]:
    found = services.search_products(db, search, category_id, limit, offset)
    return [_product(item) for item in found]


@router.post("/products", status_code=201)
def create_product(data: schemas.ProductIn, db: Db) -> schemas.ProductOut:
    return _product(services.save_product(db, data.model_dump()))


@router.get("/products/{product_id}")
def get_product(product_id: schemas.Id, db: Db) -> schemas.ProductOut:
    return _product(services.get_product(db, product_id))


@router.patch("/products/{product_id}")
def update_product(
    product_id: schemas.Id, data: schemas.ProductPatch, db: Db
) -> schemas.ProductOut:
    values = data.model_dump(exclude_unset=True)
    return _product(services.save_product(db, values, product_id))


@router.get("/movements")
def list_movements(
    db: Db,
    product_id: schemas.Id | None = None,
    limit: Limit = 50,
    offset: Offset = 0,
) -> list[schemas.MovementOut]:
    return services.list_movements(db, product_id, limit, offset)


@router.post("/movements", status_code=201)
def create_movement(
    data: schemas.MovementIn, db: Db
) -> schemas.MovementCreated:
    movement, stock = services.register_movement(db, **data.model_dump())
    output = schemas.MovementOut.model_validate(movement)
    return schemas.MovementCreated(
        **output.model_dump(), resulting_stock=stock
    )


@router.get("/indicators/summary")
def indicator_summary(db: Db) -> schemas.Summary:
    current = services.snapshot(db)
    metrics = current.metrics
    inactive = [m for m in metrics if m.inactive]
    categories: dict[str, schemas.CategoryValue] = {}
    for m in metrics:
        name = m.product.category
        total = categories.setdefault(
            name, schemas.CategoryValue(name=name, value=0, excess_value=0))
        total.value += m.value
        total.excess_value += m.excess_value
    return schemas.Summary(
        as_of=current.as_of,
        products=len(metrics),
        inventory_value=sum(m.value for m in metrics),
        inactive_products=len(inactive),
        inactive_value=sum(m.value for m in inactive),
        excess_value=sum(m.excess_value for m in metrics),
        purchases_suggested=len(purchase_priority(metrics)),
        critical_at_risk=sum(
            m.product.is_critical for m in savings.stockout_risks(metrics)),
        categories=sorted(categories.values(), key=lambda c: -c.value),
    )


@router.get("/indicators/products")
def product_indicators(db: Db) -> schemas.Indicators:
    current = services.snapshot(db)
    return schemas.Indicators(
        as_of=current.as_of, items=[_indicator(m) for m in current.metrics]
    )


@router.get("/indicators/purchases")
def purchase_suggestions(db: Db) -> schemas.Indicators:
    """Compras sugeridas, de mayor a menor prioridad."""
    current = services.snapshot(db)
    return schemas.Indicators(
        as_of=current.as_of,
        items=[_indicator(m) for m in purchase_priority(current.metrics)],
    )


@router.get("/indicators/risks")
def stockout_risks(db: Db) -> schemas.Indicators:
    """Productos que se agotarían antes de recibir una compra hecha hoy."""
    current = services.snapshot(db)
    return schemas.Indicators(
        as_of=current.as_of,
        items=[_indicator(m) for m in savings.stockout_risks(current.metrics)],
    )


@router.get("/indicators/plan")
def purchase_plan(
    db: Db,
    budget: Annotated[int | None, Query(ge=0, le=10**12)] = None,
) -> schemas.PlanOut:
    """Reparte un presupuesto entre las compras sugeridas."""
    current = services.snapshot(db)
    plan = savings.purchase_plan(current.metrics, budget)
    return schemas.PlanOut(
        as_of=current.as_of,
        items=[
            schemas.PlanItemOut(
                product=_indicator(item.metrics),
                quantity=item.quantity,
                cost=item.cost,
            ) for item in plan.items
        ],
        cost=plan.cost,
        full_cost=plan.full_cost,
        unfunded=len(plan.unfunded),
    )


@router.post("/assistant")
def ask_assistant(data: schemas.Question) -> schemas.Answer:
    """Responde en lenguaje natural, sin modificar el inventario."""
    # La sesión se cierra antes de llamar al modelo, que puede tardar.
    with Session(engine) as session:
        snapshot = services.snapshot(session)
    history = [(turn.role, turn.text) for turn in data.history]
    answer = agent.ask(data.question, snapshot, history)
    return schemas.Answer.model_validate(answer)


app.include_router(router)
# La interfaz compilada es opcional: la API funciona sin ella.
INTERFACE = PROJECT / "frontend" / "dist"
if INTERFACE.is_dir():
    app.mount("/", StaticFiles(directory=INTERFACE, html=True))
