import { Ban as BanIcon, Globe, ListChecks, ShieldCheck, Users } from "lucide-react";
import { useState, type ReactNode } from "react";

import { errorMessage } from "@/api/client";
import {
  usePlayerAction,
  useServerPlayers,
  type PlayerActionName,
  type PlayerActionRequest,
  type ServerItem,
  type ServerPlayers as Players,
} from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { banDetail, ipError, playerNameError, resultMessage } from "@/features/servers/players/playerActions";
import { AddForm, ConfirmPanel, EntryList, Section } from "@/features/servers/players/PlayerParts";

type Act = (request: PlayerActionRequest) => void;

/** A ban or a kick waiting for the user's confirmation. */
interface Pending {
  action: Extract<PlayerActionName, "ban" | "ban_ip" | "kick">;
  target: string;
}

const CONFIRM_TITLES: Record<Pending["action"], (target: string) => string> = {
  kick: (target) => `Expulser « ${target} » ?`,
  ban: (target) => `Bannir « ${target} » ? Il ne pourra plus se connecter.`,
  ban_ip: (target) => `Bannir l'adresse ${target} ? Plus personne ne pourra se connecter depuis celle-ci.`,
};
const CONFIRM_LABELS: Record<Pending["action"], string> = {
  kick: "Expulser",
  ban: "Bannir",
  ban_ip: "Bannir l'adresse",
};

function Online({ players, locked, onKick }: { players: Players; locked: boolean; onKick: (name: string) => void }) {
  const online = players.online;
  let empty = "Personne n'est connecté.";
  if (!players.running) empty = "Serveur arrêté.";
  else if (!online) empty = "Pas encore compté : première mesure dans quelques secondes.";
  return (
    <Section
      title="Connectés"
      icon={Users}
      {...(online ? { count: online.online } : {})}
      aside={
        online?.source === "console" && (
          <Badge variant="outline" title="Compté d'après les messages de connexion de la console">
            estimé
          </Badge>
        )
      }
    >
      <EntryList
        entries={(online?.names ?? []).map((name) => ({ key: name, label: name }))}
        empty={empty}
        actionLabel="Expulser"
        disabled={locked}
        onAction={(entry) => {
          onKick(entry.label);
        }}
      />
    </Section>
  );
}

function Whitelist({ players, locked, act }: { players: Players; locked: boolean; act: Act }) {
  const enabled = players.whitelist_enabled;
  return (
    <Section
      title="Whitelist"
      icon={ListChecks}
      count={players.whitelist.length}
      aside={
        <div className="flex items-center gap-2">
          <Badge variant={enabled ? "default" : "outline"}>{enabled ? "Activée" : "Désactivée"}</Badge>
          <Button
            variant="outline"
            size="sm"
            disabled={locked}
            onClick={() => {
              act({ action: enabled ? "whitelist_off" : "whitelist_on" });
            }}
          >
            {enabled ? "Désactiver" : "Activer"}
          </Button>
        </div>
      }
    >
      {!enabled && players.whitelist.length > 0 && (
        <p className="text-xs text-muted-foreground">Désactivée : tout le monde peut se connecter.</p>
      )}
      <EntryList
        entries={players.whitelist.map((player) => ({ key: player.name, label: player.name }))}
        empty="Aucun joueur."
        actionLabel="Retirer"
        disabled={locked}
        onAction={(entry) => {
          act({ action: "whitelist_remove", target: entry.label });
        }}
      />
      <AddForm
        label="Ajouter un joueur à la whitelist"
        placeholder="Nom du joueur"
        submitLabel="Ajouter"
        disabled={locked}
        validate={playerNameError}
        onSubmit={(name) => {
          act({ action: "whitelist_add", target: name });
        }}
      />
    </Section>
  );
}

function Operators({ players, locked, act }: { players: Players; locked: boolean; act: Act }) {
  return (
    <Section title="Opérateurs" icon={ShieldCheck} count={players.operators.length}>
      <EntryList
        entries={players.operators.map((operator) => ({
          key: operator.name,
          label: operator.name,
          detail: operator.level != null ? `Niveau ${String(operator.level)}` : undefined,
        }))}
        empty="Aucun opérateur."
        actionLabel="Retirer"
        disabled={locked}
        onAction={(entry) => {
          act({ action: "deop", target: entry.label });
        }}
      />
      <AddForm
        label="Nommer un opérateur"
        placeholder="Nom du joueur"
        submitLabel="Nommer"
        disabled={locked}
        validate={playerNameError}
        onSubmit={(name) => {
          act({ action: "op", target: name });
        }}
      />
    </Section>
  );
}

function Bans({
  players,
  locked,
  act,
  onBan,
  ip,
}: {
  players: Players;
  locked: boolean;
  act: Act;
  onBan: (target: string) => void;
  ip: boolean;
}) {
  const bans = ip ? players.banned_ips : players.banned_players;
  return (
    <Section title={ip ? "Adresses IP bannies" : "Joueurs bannis"} icon={ip ? Globe : BanIcon} count={bans.length}>
      <EntryList
        entries={bans.map((ban) => ({ key: ban.target, label: ban.target, detail: banDetail(ban) }))}
        empty={ip ? "Aucune adresse." : "Aucun joueur."}
        actionLabel="Débannir"
        disabled={locked}
        onAction={(entry) => {
          act({ action: ip ? "pardon_ip" : "pardon", target: entry.label });
        }}
      />
      <AddForm
        label={ip ? "Bannir une adresse IP" : "Bannir un joueur"}
        placeholder={ip ? "Adresse IPv4" : "Nom du joueur"}
        submitLabel="Bannir…"
        disabled={locked}
        validate={ip ? ipError : playerNameError}
        onSubmit={onBan}
      />
    </Section>
  );
}

/** A server's players: who is online, and the lists Minecraft keeps, changed while it runs. */
export function ServerPlayers({ server }: { server: ServerItem }) {
  const players = useServerPlayers(server.id);
  const action = usePlayerAction(server.id);
  const [pending, setPending] = useState<Pending | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);

  const act: Act = (request) => {
    setFeedback(null);
    action.mutate(request, {
      onSuccess: (result) => {
        setFeedback(resultMessage(request.action, result));
        setPending(null);
      },
    });
  };

  let content: ReactNode;
  if (players.isPending) {
    content = (
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3" aria-busy="true" aria-label="Chargement">
        <Skeleton className="h-40" />
        <Skeleton className="h-40" />
        <Skeleton className="h-40" />
      </div>
    );
  } else if (!players.data) {
    content = (
      <ErrorState
        title="Impossible de charger les joueurs"
        error={players.error}
        onRetry={() => void players.refetch()}
      />
    );
  } else {
    const data = players.data;
    const locked = !data.running || action.isPending || pending !== null;
    const ask = (kind: Pending["action"]) => (target: string) => {
      setFeedback(null);
      action.reset();
      setPending({ action: kind, target });
    };
    content = (
      <div className="space-y-4">
        {!data.running && (
          <p className="text-sm text-muted-foreground">
            Démarrez le serveur pour modifier ces listes : c'est lui qui les vérifie et les enregistre.
          </p>
        )}
        {data.unreadable.length > 0 && (
          <Alert variant="destructive">
            <AlertDescription>Fichiers illisibles : {data.unreadable.join(", ")}.</AlertDescription>
          </Alert>
        )}
        {pending && (
          <ConfirmPanel
            key={`${pending.action}-${pending.target}`}
            title={CONFIRM_TITLES[pending.action](pending.target)}
            confirmLabel={CONFIRM_LABELS[pending.action]}
            pending={action.isPending}
            failure={action.error ? { title: "Action impossible", error: action.error } : null}
            onConfirm={(reason) => {
              act({ action: pending.action, target: pending.target, reason: reason.trim() || null });
            }}
            onCancel={() => {
              setPending(null);
            }}
          />
        )}
        {action.error && (
          <p className="text-sm text-destructive" role="alert">
            {errorMessage(action.error)}
          </p>
        )}
        {feedback && (
          <p className="text-sm text-muted-foreground" role="status">
            {feedback}
          </p>
        )}
        <div className="grid items-start gap-4 md:grid-cols-2 xl:grid-cols-3">
          <Online players={data} locked={locked} onKick={ask("kick")} />
          <Whitelist players={data} locked={locked} act={act} />
          <Operators players={data} locked={locked} act={act} />
          <Bans players={data} locked={locked} act={act} onBan={ask("ban")} ip={false} />
          <Bans players={data} locked={locked} act={act} onBan={ask("ban_ip")} ip />
        </div>
      </div>
    );
  }

  return (
    <Card className="min-w-0">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Users className="size-4 text-primary" aria-hidden />
          Joueurs
        </CardTitle>
      </CardHeader>
      <CardContent>{content}</CardContent>
    </Card>
  );
}
