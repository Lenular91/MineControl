/** The top of a chart: the first multiple of ``step`` that holds ``value``. */
export function niceMax(value: number, step: number): number {
  return Math.max(step, Math.ceil(value / step) * step);
}
