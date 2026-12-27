const integer = new Intl.NumberFormat("es-CL", { maximumFractionDigits: 0, useGrouping: "always" });
const day = new Intl.DateTimeFormat("es-CL", { dateStyle: "long", timeZone: "UTC" });
const moment = new Intl.DateTimeFormat("es-CL", {
  dateStyle: "medium",
  timeStyle: "short",
  hourCycle: "h23",
  timeZone: "UTC",
});

export const units = (value: number) => integer.format(value);
export const clp = (value: number) => `$${integer.format(value)}`;
export const millions = (value: number) => integer.format(value / 1e6);
export const percent = (part: number, whole: number) =>
  `${Math.round(whole ? (part / whole) * 100 : 0)}\u00a0%`;
/* Las fechas llegan sin zona horaria: se muestran tal como se guardaron. */
export const formatDay = (iso: string) => day.format(new Date(`${iso}T00:00:00Z`));
export const formatMoment = (iso: string) => moment.format(new Date(`${iso}Z`));
/* Se redondea hacia abajo para no exagerar la cobertura. */
export const coverage = (days: number | null) =>
  days === null ? "Sin demanda" : `${units(Math.floor(days))} días`;
