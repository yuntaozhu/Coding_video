/**
 * Stickman / animeStudio-style layer evaluation order.
 * Apply transforms in this sequence so blink never fights expression, etc.
 */
export const EVAL_ORDER = [
  'base',
  'breath',
  'expression',
  'look',
  'action',
  'blink',
] as const;

export type EvalStage = (typeof EVAL_ORDER)[number];

export function evalOrderIndex(stage: EvalStage): number {
  return EVAL_ORDER.indexOf(stage);
}
