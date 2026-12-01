// Number formatting for display. Missing values (null / undefined / NaN) show as an em dash.
export const EMPTY = "—";

export function fmt(value: number | null | undefined, digits = 2, unit = ""): string {
  if (value === null || value === undefined || Number.isNaN(value)) return EMPTY;
  return `${value.toFixed(digits)}${unit ? ` ${unit}` : ""}`;
}
