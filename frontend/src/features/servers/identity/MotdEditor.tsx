import { AlignCenter } from "lucide-react";
import { useLayoutEffect, useRef } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { MotdPreview } from "@/features/servers/identity/MotdPreview";
import { MOTD_COLORS, MOTD_STYLES, applyCode, centerMotd, toSection, tooWideLines } from "@/lib/motd";
import { cn } from "@/lib/utils";

const STYLE_LOOK: Record<(typeof MOTD_STYLES)[number]["code"], { label: string; className: string }> = {
  l: { label: "G", className: "font-bold" },
  o: { label: "I", className: "italic" },
  n: { label: "S", className: "underline" },
  m: { label: "B", className: "line-through" },
  k: { label: "?", className: "" },
  r: { label: "R", className: "" },
};

interface MotdEditorProps {
  /** Typed with « & » codes; two lines separated by « \n ». */
  value: string;
  onChange: (value: string) => void;
  onBlur: () => void;
  serverName: string;
  maxPlayers: number;
  iconUrl?: string | null | undefined;
  /** Given to the first line, so the field's label and note belong to it. */
  inputProps: { id: string; "aria-invalid": boolean; "aria-describedby": string | undefined };
}

/** The server's message in the multiplayer list: colour buttons, two lines, a live preview (ADR 0040). */
export function MotdEditor({ value, onChange, onBlur, serverName, maxPlayers, iconUrl, inputProps }: MotdEditorProps) {
  const [first = "", second = ""] = value.split("\n");
  const lines = [first, second];
  const inputs = [useRef<HTMLInputElement>(null), useRef<HTMLInputElement>(null)];
  const focused = useRef(0);
  const pending = useRef<{ input: HTMLInputElement; start: number; end: number } | null>(null);

  // Restore the selection as soon as React commits the new line. Waiting for
  // the next animation frame could put the caret behind newly typed letters.
  useLayoutEffect(() => {
    const selection = pending.current;
    if (!selection) return;
    pending.current = null;
    selection.input.focus();
    selection.input.setSelectionRange(selection.start, selection.end);
  }, [value]);

  const join = (next: string[]) => (next[1] ? `${next[0] ?? ""}\n${next[1]}` : (next[0] ?? ""));
  const setLine = (index: number, text: string) => {
    const next = [...lines];
    next[index] = text.replace(/[\r\n]/g, "");
    onChange(join(next));
  };

  /** Applies a code to the selected text, or puts it at the cursor; the focus goes back to the line. */
  const insert = (code: string) => {
    const index = focused.current;
    const input = inputs[index]?.current;
    const line = lines[index] ?? "";
    const result = applyCode(line, input?.selectionStart ?? line.length, input?.selectionEnd ?? line.length, code);
    if (input) pending.current = { input, start: result.start, end: result.end };
    setLine(index, result.line);
  };

  const wide = tooWideLines(toSection(value));
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-1" role="toolbar" aria-label="Mise en forme du message">
        {MOTD_COLORS.map((color) => (
          <button
            key={color.code}
            type="button"
            title={color.name}
            aria-label={color.name}
            className="size-6 rounded-sm border border-white/20 outline-none focus-visible:ring-2 focus-visible:ring-ring"
            style={{ backgroundColor: color.hex }}
            onMouseDown={(event) => {
              event.preventDefault(); // keep the cursor in the line
            }}
            onClick={() => {
              insert(color.code);
            }}
          />
        ))}
        <span className="mx-1 h-5 w-px bg-border" aria-hidden />
        {MOTD_STYLES.map((style) => (
          <Button
            key={style.code}
            type="button"
            variant="outline"
            size="sm"
            title={style.name}
            aria-label={style.name}
            className={cn("h-7 w-7 px-0", STYLE_LOOK[style.code].className)}
            onMouseDown={(event) => {
              event.preventDefault();
            }}
            onClick={() => {
              insert(style.code);
            }}
          >
            {STYLE_LOOK[style.code].label}
          </Button>
        ))}
        <span className="mx-1 h-5 w-px bg-border" aria-hidden />
        <Button
          type="button"
          variant="outline"
          size="sm"
          className="h-7"
          onClick={() => {
            onChange(centerMotd(value));
          }}
        >
          <AlignCenter />
          Centrer
        </Button>
      </div>
      {lines.map((line, index) => (
        <Input
          key={index}
          ref={inputs[index]}
          {...(index === 0 ? inputProps : {})}
          aria-label={`Ligne ${String(index + 1)} du message`}
          className="font-mono"
          value={line}
          onFocus={() => {
            focused.current = index;
          }}
          onChange={(event) => {
            setLine(index, event.target.value);
          }}
          onBlur={onBlur}
        />
      ))}
      <MotdPreview motd={toSection(value)} serverName={serverName} maxPlayers={maxPlayers} iconUrl={iconUrl} />
      {wide.length > 0 && (
        <p className="text-xs text-warning">
          {wide.length > 1
            ? "Les deux lignes sont trop longues : elles seront coupées dans Minecraft."
            : `La ligne ${String(wide[0])} est trop longue : elle sera coupée dans Minecraft.`}
        </p>
      )}
      <p className="text-xs text-muted-foreground">
        Sélectionnez du texte puis choisissez une couleur ou un style ; sans sélection, ils s'appliquent à ce que vous
        tapez ensuite. Codes « &amp; » de Minecraft : « R » revient au texte gris.
      </p>
    </div>
  );
}
