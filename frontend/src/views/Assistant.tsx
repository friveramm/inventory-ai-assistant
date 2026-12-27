import { ArrowUp } from "lucide-react";
import { type FormEvent, useEffect, useRef, useState } from "react";
import { type Answer, send } from "@/api";
import { Evidence } from "@/components/Evidence";
import { RichText } from "@/components/RichText";
import { Button } from "@/components/ui/button";

export type Exchange = { question: string; answer?: Answer; error?: string };
type Props = {
  exchanges: Exchange[];
  onChange: (update: (all: Exchange[]) => Exchange[]) => void;
};

const SUGGESTIONS = [
  "¿Dónde puedo ahorrar?",
  "Tengo 2 millones de pesos, ¿qué compro primero?",
  "¿Qué repuestos críticos corren riesgo de agotarse?",
  "¿Qué productos llevan más de 90 días sin salidas?",
];
/* La API acepta hasta seis turnos de 2.000 caracteres. */
const REMEMBERED_EXCHANGES = 3;
const MAX_TURN = 2000;

export function Assistant({ exchanges, onChange }: Props) {
  const [text, setText] = useState("");
  const last = useRef<HTMLElement>(null);
  const waiting = exchanges.some((item) => !item.answer && !item.error);

  useEffect(() => {
    last.current?.scrollIntoView({ block: "start" });
  }, [exchanges]);

  async function ask(question: string) {
    if (waiting || question.length < 2) return;
    const history = exchanges
      .flatMap(({ question: asked, answer }) => (answer ? [{ asked, answer }] : []))
      .slice(-REMEMBERED_EXCHANGES)
      .flatMap(({ asked, answer }) => [
        { role: "user", text: asked },
        { role: "assistant", text: answer.text.slice(0, MAX_TURN) },
      ]);
    setText("");
    onChange((all) => [...all, { question }]);
    const finish = (result: Partial<Exchange>) =>
      onChange((all) => [...all.slice(0, -1), { question, ...result }]);
    try {
      finish({ answer: await send<Answer>("POST", "/assistant", { question, history }) });
    } catch (failure) {
      finish({ error: (failure as Error).message });
    }
  }

  return (
    <div className="mx-auto flex min-h-[calc(100dvh-13rem)] max-w-3xl flex-col md:min-h-[calc(100dvh-5rem)]">
      <h1 className="text-3xl">Asistente</h1>
      <p className="mt-2 mb-6 max-w-[65ch] text-muted-foreground">
        Usa un modelo local y cifras calculadas por el sistema. Solo consulta: no compra ni registra
        movimientos. Puede equivocarse, así que revisa los datos de cada respuesta.
      </p>
      <div className="flex-1 space-y-8 pb-6" aria-live="polite">
        {exchanges.length === 0 && (
          <ul className="space-y-2">
            {SUGGESTIONS.map((question) => (
              <li key={question}>
                <Button
                  variant="outline"
                  className="h-auto min-h-11 w-full justify-start py-2 text-left whitespace-normal"
                  onClick={() => ask(question)}
                >
                  {question}
                </Button>
              </li>
            ))}
          </ul>
        )}
        {exchanges.map((item, index) => (
          <article
            key={index}
            ref={index === exchanges.length - 1 ? last : undefined}
            className="scroll-mt-32 space-y-4 md:scroll-mt-10"
          >
            <p className="ml-auto w-fit max-w-[85%] rounded-xl bg-primary px-4 py-2 font-medium break-words text-primary-foreground">
              {item.question}
            </p>
            {item.error ? (
              <p className="text-destructive">{item.error}</p>
            ) : item.answer ? (
              <Reply answer={item.answer} />
            ) : (
              <p className="text-muted-foreground">
                Consultando… La primera respuesta puede tardar más de un minuto.
              </p>
            )}
          </article>
        ))}
      </div>
      <form
        className="sticky bottom-0 -mx-1 flex gap-2 bg-background px-1 pt-3 pb-[max(1rem,env(safe-area-inset-bottom))]"
        onSubmit={(event: FormEvent) => {
          event.preventDefault();
          ask(text.trim());
        }}
      >
        <input
          name="pregunta"
          aria-label="Pregunta"
          className="field h-12"
          placeholder="Escribe tu pregunta…"
          autoComplete="off"
          maxLength={500}
          value={text}
          onChange={(event) => setText(event.target.value)}
        />
        <Button type="submit" size="icon" aria-label="Enviar pregunta" className="size-12" disabled={waiting}>
          <ArrowUp aria-hidden="true" className="size-5" />
        </Button>
      </form>
    </div>
  );
}

function Reply({ answer }: { answer: Answer }) {
  /* Sin el modelo, el texto trae un aviso y repite los datos que ya se muestran abajo. */
  const bySystem = answer.source === "system";
  return (
    <div>
      <RichText text={bySystem ? answer.text.split("\n")[0] : answer.text} />
      {answer.evidence.length > 0 && (
        <details className="disclosure mt-3" open={bySystem}>
          <summary>Ver los datos usados</summary>
          <Evidence items={answer.evidence} />
        </details>
      )}
    </div>
  );
}
