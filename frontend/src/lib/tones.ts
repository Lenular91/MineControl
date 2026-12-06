import { CheckCircle2, Info, OctagonAlert, TriangleAlert, type LucideIcon } from "lucide-react";

/**
 * Status tones, from the theme's status colors only (index.css): never a
 * palette color such as amber-500 in a component. Status colors are never
 * chart series colors.
 */
export type Tone = "info" | "success" | "warning" | "danger";

/** A tinted panel: border and background. */
export const TONE_SURFACE: Record<Tone, string> = {
  info: "border-border text-muted-foreground",
  success: "border-success/40 bg-success/10",
  warning: "border-warning/40 bg-warning/10",
  danger: "border-destructive/50 bg-destructive/10",
};

/** Text or icon in the tone's color. */
export const TONE_TEXT: Record<Tone, string> = {
  info: "text-muted-foreground",
  success: "text-success",
  warning: "text-warning",
  danger: "text-destructive",
};

/** The icon beside a message in this tone: the color is never alone. */
export const TONE_ICON: Record<Tone, LucideIcon> = {
  info: Info,
  success: CheckCircle2,
  warning: TriangleAlert,
  danger: OctagonAlert,
};
