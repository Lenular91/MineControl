import { MessageSquareShare, Send, Unplug } from "lucide-react";
import { useId, useState } from "react";

import {
  useConnectDiscord,
  useDisconnectDiscord,
  useDiscord,
  usePublishResults,
  useSetDiscord,
  type Discord,
  type ServerItem,
} from "@/api/queries";
import { ConfirmDialog } from "@/components/feedback/ConfirmDialog";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";

/** What keeps the messages from reaching Discord (ADR 0075). */
const PROBLEMS: Record<string, string> = {
  discord_webhook_gone: "Discord ne connaît plus ce webhook. Créez-en un autre, puis collez son lien ici.",
  discord_refused:
    "Discord refuse les messages. Vérifiez que le webhook écrit dans un salon textuel ou d’annonces, pas dans un forum.",
  discord_unreachable: "Discord ne répond pas pour l’instant. MineControl réessaie tout seul.",
};

/** The server's state and the evening's results in a Discord channel (ADR 0075). */
export function DiscordCard({ server }: { server: ServerItem }) {
  const discord = useDiscord(server.id);
  return (
    <Card className="gap-4 py-5">
      <CardHeader className="px-5">
        <CardTitle className="flex items-center gap-2 text-base">
          <MessageSquareShare className="size-4 text-primary" aria-hidden />
          Discord
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-3 px-5 text-sm text-muted-foreground">
        {discord.isPending && <Skeleton className="h-16" />}
        {discord.isError && (
          <ErrorState title="Discord indisponible" error={discord.error} onRetry={() => void discord.refetch()} />
        )}
        {discord.data && (discord.data.connected
          ? <Connected server={server} discord={discord.data} />
          : <Connect server={server} />)}
      </CardContent>
    </Card>
  );
}

function LinkForm({ server }: { server: ServerItem }) {
  const id = useId();
  const connect = useConnectDiscord(server.id);
  const [url, setUrl] = useState("");
  return (
    <form
      className="space-y-3"
      onSubmit={(event) => {
        event.preventDefault();
        connect.mutate(url.trim());
      }}
    >
      <ol className="list-decimal space-y-1 pl-4">
        <li>
          Sur Discord, ouvrez les paramètres du salon, puis <strong>Intégrations</strong> et <strong>Webhooks</strong>.
        </li>
        <li>Créez un webhook, puis copiez son lien.</li>
      </ol>
      <div className="space-y-1.5">
        <Label htmlFor={id} className="text-foreground">Lien du webhook</Label>
        <Input
          id={id}
          type="password"
          autoComplete="off"
          spellCheck={false}
          maxLength={300}
          value={url}
          placeholder="https://discord.com/api/webhooks/…"
          aria-describedby={`${id}-help`}
          onChange={(event) => { connect.reset(); setUrl(event.target.value); }}
        />
        <p id={`${id}-help`} className="text-xs">
          Gardez ce lien secret : il permet d’écrire dans le salon. MineControl ne l’affichera plus.
        </p>
      </div>
      {connect.isError && <ErrorState title="Salon non relié" error={connect.error} />}
      <Button type="submit" size="sm" disabled={url.trim() === "" || connect.isPending}>
        {connect.isPending ? "Vérification…" : "Relier le salon"}
      </Button>
    </form>
  );
}

function Connect({ server }: { server: ServerItem }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <p>
        {server.minigames
          ? "Un message montre si le serveur est ouvert, et les résultats de la soirée sont publiés tout seuls."
          : "Un message montre si le serveur est ouvert, et combien de joueurs y sont."}
      </p>
      {open
        ? <LinkForm server={server} />
        : <Button type="button" variant="outline" size="sm" onClick={() => { setOpen(true); }}>Relier un salon</Button>}
    </>
  );
}

function Option({ label, help, checked, disabled, onChange }: {
  label: string;
  help: string;
  checked: boolean;
  disabled: boolean;
  onChange: (checked: boolean) => void;
}) {
  return (
    <label className="flex cursor-pointer flex-row-reverse items-start justify-between gap-3 rounded-lg border bg-background/50 p-3 text-foreground">
      <input
        type="checkbox"
        className="mt-0.5 size-4 shrink-0 cursor-pointer"
        checked={checked}
        disabled={disabled}
        onChange={(event) => { onChange(event.target.checked); }}
      />
      <span>
        <span className="font-medium">{label}</span>
        <span className="block text-xs text-muted-foreground">{help}</span>
      </span>
    </label>
  );
}

function Connected({ server, discord }: { server: ServerItem; discord: Discord }) {
  const save = useSetDiscord(server.id);
  const publish = usePublishResults(server.id);
  const disconnect = useDisconnectDiscord(server.id);
  const [asked, setAsked] = useState(false);
  // What the user just ticked, shown at once.
  const shown = save.isPending ? save.variables : discord;
  const change = (options: Partial<Pick<Discord, "state" | "results">>) => {
    publish.reset();
    save.mutate({ state: discord.state, results: discord.results, ...options });
  };
  const waiting = discord.waiting_rounds;

  return (
    <>
      <p>
        Salon relié par le webhook <strong className="text-foreground">{discord.name}</strong>.
      </p>
      {discord.problem !== null && (
        <p role="alert" className="text-warning">{PROBLEMS[discord.problem] ?? PROBLEMS.discord_unreachable}</p>
      )}
      {discord.problem === "discord_webhook_gone" && <LinkForm server={server} />}
      <Option
        label="État du serveur"
        help="Un seul message, tenu à jour : ouvert ou fermé, nombre de joueurs, parties en cours."
        checked={shown.state}
        disabled={save.isPending}
        onChange={(state) => { change({ state }); }}
      />
      {server.minigames && (
        <Option
          label="Résultats de la soirée"
          help="Le classement, publié quand tout le monde est parti depuis cinq minutes, ou à « Nouvelle soirée »."
          checked={shown.results}
          disabled={save.isPending}
          onChange={(results) => { change({ results }); }}
        />
      )}
      {save.isError && <ErrorState title="Réglage non enregistré" error={save.error} />}
      {publish.isError && <ErrorState title="Résultats non publiés" error={publish.error} />}
      {publish.isSuccess && waiting === 0 && <p role="status">Résultats publiés sur Discord.</p>}
      <div className="flex flex-wrap gap-2">
        {server.minigames && (
          <Button type="button" variant="outline" size="sm" disabled={waiting === 0 || publish.isPending} onClick={() => { publish.mutate(); }}>
            <Send aria-hidden />
            {publish.isPending ? "Envoi…" : "Publier les résultats"}
          </Button>
        )}
        <Button type="button" variant="ghost" size="sm" onClick={() => { disconnect.reset(); setAsked(true); }}>
          <Unplug aria-hidden />
          Délier
        </Button>
      </div>
      {asked && (
        <ConfirmDialog
          title="Délier ce salon ?"
          confirmLabel="Délier"
          pending={disconnect.isPending}
          failure={disconnect.isError ? { title: "Salon toujours relié", error: disconnect.error } : null}
          onCancel={() => { setAsked(false); }}
          onConfirm={() => { disconnect.mutate(undefined, { onSuccess: () => { setAsked(false); } }); }}
        >
          MineControl oublie le lien et retire le message d’état. Les résultats déjà publiés restent sur Discord.
        </ConfirmDialog>
      )}
    </>
  );
}
