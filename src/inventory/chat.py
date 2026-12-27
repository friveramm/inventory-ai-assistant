"""Permite conversar con el asistente desde la consola."""

import logging

from sqlalchemy.orm import Session

from inventory import services
from inventory.agent import ask
from inventory.db import make_engine


def main() -> None:
    logging.disable()
    with Session(make_engine()) as session:
        snapshot = services.snapshot(session)
    print(f"Asistente de inventario al {snapshot.as_of} (datos sintéticos). "
          "Escribe «salir» para terminar.")
    history: list[tuple[str, str]] = []
    while True:
        try:
            question = input("\n> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if question.lower() == "salir":
            break
        if not question:
            continue
        answer = ask(question, snapshot, history[-6:])
        print(answer.text)
        print(f"[fuentes: {', '.join(e.tool for e in answer.evidence) or '-'}]")
        history += [("user", question), ("assistant", answer.text[:2000])]


if __name__ == "__main__":
    main()
