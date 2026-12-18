import { ArrowDown, FileText, LoaderCircle, Maximize2, Minimize2, Search, TerminalSquare, WifiOff } from "lucide-react";
import { useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from "react";

import type { ServerItem } from "@/api/queries";
import { cn } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { CommandInput } from "@/features/servers/console/CommandInput";
import type { LineLevel, ShownLine } from "@/features/servers/console/consoleState";
import { useServerConsole, type Connection } from "@/features/servers/console/useServerConsole";
import { usePreferences } from "@/features/preferences/preferences";

/** Closer than this to the bottom counts as "at the bottom": the view follows new lines. */
const BOTTOM_SLACK_PX = 24;

const LEVEL_CLASSES: Record<LineLevel, string> = {
  info: "text-foreground/90",
  warn: "text-warning",
  error: "text-destructive",
  command: "text-primary",
};

function ConnectionBadge({ connection, live }: { connection: Connection; live: boolean }) {
  switch (connection) {
    case "connecting":
      return (
        <Badge variant="secondary">
          <LoaderCircle className="animate-spin" aria-hidden />
          Connexion…
        </Badge>
      );
    case "reconnecting":
      return (
        <Badge variant="outline" className="border-warning/60 text-warning">
          <WifiOff aria-hidden />
          Reconnexion…
        </Badge>
      );
    case "not_found":
      return <Badge variant="destructive">Indisponible</Badge>;
    case "open":
      return live ? (
        <Badge className="shadow-[0_0_10px] shadow-primary/40">
          <span className="size-1.5 rounded-full bg-success" aria-hidden />
          En direct
        </Badge>
      ) : (
        <Badge variant="outline">Serveur arrêté</Badge>
      );
  }
}

function Highlighted({ text, query }: { text: string; query: string }) {
  if (!query) return text;
  const parts: ReactNode[] = [];
  const lower = text.toLowerCase();
  let from = 0;
  for (let at = lower.indexOf(query); at !== -1; at = lower.indexOf(query, from)) {
    parts.push(text.slice(from, at), <mark key={at} className="rounded-sm bg-primary/40 text-inherit">{text.slice(at, at + query.length)}</mark>);
    from = at + query.length;
  }
  parts.push(text.slice(from));
  return parts;
}

function SourceNote({ source, live, empty }: { source: string; live: boolean; empty: boolean }) {
  if (source === "log_file") {
    return (
      <p className="flex items-center gap-2 text-xs text-muted-foreground">
        <FileText className="size-3.5" aria-hidden />
        <span>Dernière exécution, lue dans <code>logs/latest.log</code>.</span>
      </p>
    );
  }
  if (source === "memory" && !live && !empty) {
    return <p className="text-xs text-muted-foreground">Sortie de la dernière exécution.</p>;
  }
  return null;
}

/** The live output of a server: follows new lines unless the user scrolled up. */
export function ServerConsole({ server }: { server: ServerItem }) {
  const { prefs } = usePreferences();
  const { console, connection } = useServerConsole(server.id);
  const [search, setSearch] = useState("");
  const [follow, setFollow] = useState(true);
  const [pausedAt, setPausedAt] = useState(0); // last line key seen when the user scrolled up
  const view = useRef<HTMLDivElement>(null);
  const panel = useRef<HTMLElement>(null);
  const [expanded, setExpanded] = useState(false);
  const [expandError, setExpandError] = useState(false);

  useEffect(() => {
    const sync = () => { setExpanded(document.fullscreenElement === panel.current); };
    document.addEventListener("fullscreenchange", sync);
    return () => { document.removeEventListener("fullscreenchange", sync); };
  }, []);

  const toggleScreen = async () => {
    setExpandError(false);
    try {
      if (expanded) await document.exitFullscreen();
      else await panel.current?.requestFullscreen();
    } catch {
      setExpandError(true);
    }
  };

  const query = search.trim().toLowerCase();
  const lines = useMemo<ShownLine[]>(
    () => (query ? console.lines.filter((line) => line.text.toLowerCase().includes(query)) : console.lines),
    [console.lines, query],
  );
  const lastKey = console.lines.at(-1)?.key ?? 0;
  const unseen = follow ? 0 : console.lines.filter((line) => line.key > pausedAt).length;

  useLayoutEffect(() => {
    const element = view.current;
    if (element && follow) element.scrollTop = element.scrollHeight;
  }, [lines, follow, prefs, expanded]);

  // Resizing or returning from another tab can change the number of wrapped lines.
  useLayoutEffect(() => {
    const element = view.current;
    if (!element || !follow) return;
    const observer = new ResizeObserver(() => {
      if (element.clientHeight > 0) element.scrollTop = element.scrollHeight;
    });
    observer.observe(element);
    return () => { observer.disconnect(); };
  }, [follow]);

  const onScroll = () => {
    const element = view.current;
    if (!element) return;
    const atBottom = element.scrollHeight - element.scrollTop - element.clientHeight < BOTTOM_SLACK_PX;
    if (atBottom !== follow) {
      setFollow(atBottom);
      if (!atBottom) setPausedAt(lastKey);
    }
  };

  const empty = console.lines.length === 0;
  let placeholder: ReactNode = null;
  if (connection === "not_found") {
    placeholder = "Cette console n'est plus disponible : le serveur a été supprimé.";
  } else if (!console.received) {
    placeholder = (
      <span className="inline-flex items-center gap-2">
        <LoaderCircle className="size-4 animate-spin" aria-hidden />
        Chargement de la console…
      </span>
    );
  } else if (empty) {
    placeholder = "Aucune sortie pour l'instant : démarrez le serveur pour voir sa console.";
  } else if (lines.length === 0) {
    placeholder = "Aucune ligne ne correspond à la recherche.";
  }

  return (
    <section
      ref={panel}
      aria-label="Console"
      className={cn(
        "flex min-w-0 flex-col border bg-card shadow-sm",
        expanded ? "overflow-y-auto" : "overflow-hidden rounded-xl",
      )}
    >
      <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-3">
        <div className="flex flex-wrap items-center gap-2">
          <TerminalSquare className="size-4 text-primary" aria-hidden />
          <h2 className="font-semibold">Console</h2>
          <ConnectionBadge connection={connection} live={console.live} />
        </div>
        <div className="flex min-w-0 flex-1 items-center justify-end gap-2 basis-56">
          <div className="relative min-w-0 flex-1 @min-[42rem]/server:max-w-64">
            <Search className="pointer-events-none absolute top-2.5 left-2.5 size-4 text-muted-foreground" aria-hidden />
            <Input
              type="search"
              aria-label="Rechercher dans la console"
              placeholder="Rechercher…"
              className="pl-8"
              value={search}
              onChange={(event) => {
                setSearch(event.target.value);
              }}
            />
          </div>
          {document.fullscreenEnabled && (
            <Button
              variant="outline"
              size="icon"
              title={expanded ? "Quitter le plein écran" : "Console en plein écran"}
              aria-label={expanded ? "Quitter le plein écran" : "Console en plein écran"}
              onClick={() => { void toggleScreen(); }}
            >
              {expanded ? <Minimize2 /> : <Maximize2 />}
            </Button>
          )}
        </div>
      </div>
      {expandError && <p role="alert" className="px-4 pb-3 text-sm text-destructive">Plein écran indisponible.</p>}
      <div className="px-4 pb-3 empty:hidden">
        <SourceNote source={console.source} live={console.live} empty={empty} />
      </div>
      {query && !empty && (
        <p className="px-4 pb-3 text-xs text-muted-foreground" role="status">
          {lines.length} ligne{lines.length > 1 ? "s" : ""} sur {console.lines.length}
        </p>
      )}
      <div className={cn("relative", expanded && "flex min-h-32 flex-1")}>
        <div
          ref={view}
          onScroll={onScroll}
          role="log"
          aria-live="off"
          aria-label="Sortie du serveur"
          tabIndex={0}
          className={cn(
            "mc-log w-full overflow-auto overscroll-contain border-y bg-console p-4 font-mono focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-inset focus-visible:outline-none",
            !expanded && "h-[clamp(17rem,100dvh-32rem,60rem)]",
            !expanded && server.running && "@min-[54rem]/server:h-[clamp(11.5rem,100dvh-39rem,60rem)]",
          )}
        >
          {placeholder ? (
            <p className="text-muted-foreground">{placeholder}</p>
          ) : (
            lines.map((line) => (
              <div
                key={line.key}
                data-level={line.level}
                className={LEVEL_CLASSES[line.level]}
              >
                <Highlighted text={line.text} query={query} />
              </div>
            ))
          )}
        </div>
        {!follow && (
          <Button
            size="sm"
            className="absolute right-4 bottom-4 shadow-lg"
            onClick={() => {
              setFollow(true);
            }}
          >
            <ArrowDown />
            {unseen > 0 ? `${String(unseen)} nouvelle${unseen > 1 ? "s" : ""} ligne${unseen > 1 ? "s" : ""}` : "Reprendre le défilement"}
          </Button>
        )}
      </div>
      <CommandInput
        server={server}
        onSent={() => {
          setSearch(""); // show the answer
          setFollow(true);
        }}
      />
    </section>
  );
}
