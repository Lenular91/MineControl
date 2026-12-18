import { ChevronRight, LoaderCircle, Send } from "lucide-react";
import { useMemo, useState } from "react";

import { errorMessage } from "@/api/client";
import { useConsoleHistory, useSendCommand, type ServerItem } from "@/api/queries";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { recallable, step, type Recall } from "@/features/servers/console/commandHistory";

/** Room for a leading slash and spaces: the backend checks the real length (1000). */
const MAX_TYPED_LENGTH = 1016;

function unavailableReason(server: ServerItem): string | null {
  switch (server.status) {
    case "running":
    case "starting":
      return null;
    case "stopping":
      return "Le serveur s'arrête.";
    case "orphaned":
      return "Console indisponible : ce serveur tourne depuis un arrêt inattendu de MineControl.";
    case "stopped":
      return "Démarrez le serveur pour lui envoyer des commandes.";
  }
}

/** Sends Minecraft commands to the server's console; ↑/↓ walk the history. */
export function CommandInput({ server, onSent }: { server: ServerItem; onSent?: () => void }) {
  const history = useConsoleHistory(server.id);
  const send = useSendCommand(server.id);
  const [value, setValue] = useState("");
  const [recall, setRecall] = useState<Recall>({ index: null, draft: "" });
  const commands = useMemo(
    () => recallable(history.data?.items.map((item) => item.command) ?? []),
    [history.data],
  );

  const reason = unavailableReason(server);
  const disabled = reason !== null;

  const submit = () => {
    if (disabled || send.isPending || value.trim() === "") return;
    send.mutate(value, {
      onSuccess: () => {
        setValue("");
        setRecall({ index: null, draft: "" });
        onSent?.();
      },
    });
  };

  return (
    <form
      aria-label="Envoyer une commande"
      className="space-y-2 px-4 py-3"
      onSubmit={(event) => {
        event.preventDefault();
        submit();
      }}
    >
      <div className="flex gap-2">
        <div className="relative min-w-0 flex-1">
          <ChevronRight className="pointer-events-none absolute top-2.5 left-2.5 size-4 text-primary" aria-hidden />
          <Input
            aria-label="Commande"
            aria-describedby={`command-help-${server.id}`}
            placeholder={disabled ? "Console en lecture seule" : "say Bonjour, time set day, list…"}
            className="pl-8 font-mono"
            autoComplete="off"
            spellCheck={false}
            maxLength={MAX_TYPED_LENGTH}
            disabled={disabled}
            value={value}
            onChange={(event) => {
              setValue(event.target.value);
              send.reset();
            }}
            onKeyDown={(event) => {
              const direction = event.key === "ArrowUp" ? "older" : event.key === "ArrowDown" ? "newer" : null;
              if (!direction) return;
              const next = step(commands, recall, value, direction);
              if (!next) return;
              event.preventDefault();
              setRecall(next.recall);
              setValue(next.value);
            }}
          />
        </div>
        <Button type="submit" disabled={disabled || send.isPending || value.trim() === ""}>
          {send.isPending ? <LoaderCircle className="animate-spin" aria-hidden /> : <Send aria-hidden />}
          Envoyer
        </Button>
      </div>
      {send.isError ? (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(send.error)}
        </p>
      ) : (
        <p id={`command-help-${server.id}`} className="text-xs text-muted-foreground">
          {reason ??
            "Commandes Minecraft (le « / » est facultatif). ↑ et ↓ rappellent les précédentes. « stop » arrête le serveur proprement."}
        </p>
      )}
    </form>
  );
}
