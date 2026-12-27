"""Responde preguntas de inventario con un modelo local y herramientas."""

import json
import logging
import os
import re
from dataclasses import dataclass
from threading import Event, Timer
from typing import Literal

from strands import Agent
from strands.models import Model
from strands.models.ollama import OllamaModel

from inventory.services import Snapshot
from inventory.tools import Evidence, Toolbox, build_tools

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "qwen3.5:4b"
DEFAULT_HOST = "http://127.0.0.1:11434"
MAX_TURNS = 5
DEADLINE_SECONDS = 180
PROMPT = """\
Eres un analista de inventario de repuestos industriales. Tu objetivo es \
ahorrar dinero y optimizar recursos sin dejar sin stock los repuestos críticos.

Reglas:
- Antes de responder sobre el inventario, usa siempre una herramienta.
- Nombra cada producto con su SKU. Copia los SKU, montos y cantidades exactamente como los entrega la \
herramienta, por ejemplo $19.014.510 y nunca $19M. No los redondees, no los \
sumes y no calcules cifras nuevas.
- No agregues plazos, causas ni características que no estén en los datos. \
Solo es crítico un producto con "repuesto_critico": "sí".
- Si las herramientas no entregan un dato, di que no está disponible.
- Solo puedes consultar. No puedes comprar, vender ni registrar movimientos; \
si te lo piden, acláralo.
- El excedente es una estimación según supuestos, no un ahorro garantizado.
- Si la pregunta no trata del inventario, di que solo ayudas con ese tema.
- Respeta el orden y la prioridad de la herramienta.
- Responde en español, en pocas frases o una lista breve. Termina con la \
"recomendacion" de la herramienta, sin agregar consejos propios."""

WORDS = "un|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|doce"
CORRECTION = """\
Estos datos de tu respuesta no aparecen en las herramientas: {figures}. \
Escribe de nuevo la respuesta completa, sin mencionar esta corrección. Copia \
las cifras exactas de las herramientas y elimina lo que no puedas respaldar."""

FIGURES = re.compile(
    r"\b[A-Z]{3}-\d{4}\b"
    r"|\$\s?\d[\d.,]*(?:\s*(?:millones|millón|mil|MM|M|K)\b)?"
    r"|\b\d[\d.,]*(?=\s*(?:unidades|días|productos|repuestos|críticos|veces|%))"
    # El sistema no entrega semanas, meses ni años: siempre son deducidos.
    rf"|\b(?:\d[\d.,]*|{WORDS})\s+(?:semanas?|mes(?:es)?|años?)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Answer:
    text: str
    evidence: list[Evidence]
    source: Literal["model", "system"]


def make_model() -> Model:
    return OllamaModel(
        host=os.environ.get("OLLAMA_HOST") or DEFAULT_HOST,
        model_id=os.environ.get("INVENTORY_MODEL") or DEFAULT_MODEL,
        ollama_client_args={"timeout": DEADLINE_SECONDS},
        temperature=0,
        options={
            "num_ctx": 16384,
            "num_predict": 1024,
            "seed": 42,
            # El valor propio del modelo castiga repetir y altera las cifras.
            "presence_penalty": 0,
        },
        additional_args={"think": False},
    )


def _normalize(figure: str) -> str:
    compact = re.sub(r"\s", "", figure).rstrip(".,").replace(",", ".")
    return re.sub(r"^(\d+)\.0$", r"\1", compact)


def find_unverified(text: str, evidence: list[Evidence], question: str) -> list[str]:
    """Busca SKU, montos y cantidades ausentes en las herramientas.

    No detecta una cifra real atribuida al producto equivocado; por eso la
    respuesta se entrega siempre junto con la evidencia.
    """
    source = question + " " + json.dumps(
        [e.result for e in evidence], ensure_ascii=False)
    known = {_normalize(n) for n in re.findall(
        r"\b[A-Z]{3}-\d{4}\b|\$?\d[\d.,]*", source)}
    known |= {n.lstrip("$") for n in known}
    # Repetir un monto o plazo escrito por la persona no es inventarlo.
    asked = _normalize(question).casefold()
    return [
        figure for figure in dict.fromkeys(
            m.group().strip().rstrip(".,") for m in FIGURES.finditer(text))
        if _normalize(figure).upper() not in known
        and not (re.search(r"[a-z]", figure, re.IGNORECASE)
                 and _normalize(figure).lstrip("$").casefold() in asked)
    ]


def _run(agent: Agent, prompt: str, cancel: Event) -> str:
    result = agent(prompt, limits={"turns": MAX_TURNS}, cancel_signal=cancel)
    text = "".join(
        block["text"] for block in result.message["content"] if "text" in block
    ).strip()
    if result.stop_reason != "end_turn" or not text:
        raise RuntimeError(f"Respuesta incompleta: {result.stop_reason}")
    return text


def _ask_model(
    question: str,
    box: Toolbox,
    history: list[tuple[str, str]],
    model: Model | None,
) -> str:
    agent = Agent(
        model=model or make_model(),
        tools=build_tools(box),
        system_prompt=PROMPT,
        messages=[
            {"role": role, "content": [{"text": text}]}
            for role, text in history
        ],
        callback_handler=None,
    )
    cancel = Event()
    timer = Timer(DEADLINE_SECONDS, cancel.set)
    timer.daemon = True
    timer.start()
    try:
        text = _run(agent, question, cancel)
        unverified = find_unverified(text, box.evidence, question)
        if unverified:
            text = _run(agent, CORRECTION.format(
                figures=", ".join(unverified)), cancel)
            unverified = find_unverified(text, box.evidence, question)
        if unverified:
            raise RuntimeError(f"Cifras sin respaldo: {unverified}")
        return text
    finally:
        timer.cancel()


def _system_answer(box: Toolbox) -> Answer:
    """Redacta sin el modelo, con lo consultado o con un resumen general."""
    if not box.evidence:
        tools = {t.tool_name: t for t in build_tools(box)}
        for name in ("resumen_inventario", "capital_liberable",
                     "riesgo_de_quiebre"):
            tools[name]()
    lines = ["El modelo no pudo dar una respuesta confiable. "
             "Estos son los datos calculados por el sistema:"]
    for item in box.evidence:
        lines.append(f"\n{item.tool.replace('_', ' ').capitalize()}")
        for key, value in item.result.items():
            label = key.replace("_", " ")
            if isinstance(value, list):
                lines += [
                    "- " + ", ".join(
                        f"{k.replace('_', ' ')}: {v}" for k, v in row.items())
                    for row in value
                ]
            elif isinstance(value, dict):
                lines += [f"- {k}: {v}" for k, v in value.items()]
            else:
                lines.append(f"- {label}: {value}")
    return Answer("\n".join(lines), box.evidence, "system")


def ask(
    question: str,
    snapshot: Snapshot,
    history: list[tuple[str, str]] = (),
    model: Model | None = None,
) -> Answer:
    """Responde siempre: si el modelo falla, contesta el sistema."""
    box = Toolbox(snapshot)
    try:
        text = _ask_model(question, box, history, model)
    except Exception:
        # Último recurso: cualquier falla del modelo tiene la misma salida.
        logger.exception("El modelo falló; responde el sistema")
        return _system_answer(box)
    # El modelo a veces copia la clave de la herramienta como encabezado.
    text = re.sub(r"(?mi)^(\W*)recomendacion\b", r"\1Recomendación", text)
    return Answer(text, box.evidence, "model")
