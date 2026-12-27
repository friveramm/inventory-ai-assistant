import { Fragment } from "react";

/* Interpreta solo negritas y listas; el resto se muestra como texto. */
export function RichText({ text }: { text: string }) {
  return (
    <div className="max-w-[70ch] space-y-1.5 text-lg leading-relaxed break-words">
      {text
        .split("\n")
        .filter((line) => line.trim())
        .map((line, index) => {
          const [, number, item] = /^\s*(?:[-*•]|(\d+)\.)\s+(.*)$/.exec(line) ?? [];
          const content = (item ?? line)
            .split(/\*\*(.+?)\*\*/g)
            .map((part, n) =>
              n % 2 ? <strong key={n} className="font-semibold">{part}</strong> : <Fragment key={n}>{part}</Fragment>,
            );
          return item === undefined ? (
            <p key={index}>{content}</p>
          ) : (
            <p key={index} className="flex gap-3">
              <span className="text-muted-foreground">{number ? `${number}.` : "–"}</span>
              <span className="min-w-0">{content}</span>
            </p>
          );
        })}
    </div>
  );
}
