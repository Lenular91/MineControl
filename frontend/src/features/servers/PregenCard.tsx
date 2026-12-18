import { Map as MapIcon, Pause, Play } from "lucide-react";

import {
  usePausePregen,
  usePregen,
  useResumePregen,
  useSetPregen,
  type Pregen,
  type ServerItem,
} from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { NativeSelect } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
import { Skeleton } from "@/components/ui/skeleton";
import { PREGEN_STATE_LABELS } from "@/lib/labels";

const DEFAULT_RADIUS = 2000;
const LOCALE = "fr-FR";

function number(value: number, digits = 0): string {
  return value.toLocaleString(LOCALE, { maximumFractionDigits: digits });
}

/** « ≈ 0,7 Go »: the order of magnitude, not a promise. */
function gigabytes(bytes: number): string {
  return `≈ ${number(bytes / 2 ** 30, 1)} Go`;
}

/** Chunky missing: installed by the backend, the server stopped like any mod install. */
function TurnOn({ server, pregen }: { server: ServerItem; pregen: Pregen }) {
  const set = useSetPregen(server.id);
  const unreleased = !pregen.installed && pregen.released === false;
  const blocked = unreleased || (!pregen.installed && server.running);
  return (
    <div className="space-y-2">
      <p>
        Chunky génère le monde à l'avance, quand personne ne joue : vos amis se déplacent sans attendre le
        chargement des chunks.
      </p>
      <Button
        type="button"
        size="sm"
        className="h-auto min-h-8 max-w-full whitespace-normal"
        disabled={blocked || set.isPending}
        onClick={() => {
          set.mutate(DEFAULT_RADIUS);
        }}
      >
        <MapIcon />
        Activer la pré-génération
      </Button>
      {unreleased ? (
        <p className="text-xs">
          Chunky n'existe pas encore pour Minecraft {server.minecraft_version} : le bouton fonctionnera dès qu'une
          version sera publiée.
        </p>
      ) : (
        blocked && <p className="text-xs">Arrêtez le serveur pour installer Chunky.</p>
      )}
      {set.isError && <ErrorState title="Pré-génération non activée" error={set.error} />}
    </div>
  );
}

function Progressing({ server, pregen }: { server: ServerItem; pregen: Pregen }) {
  const set = useSetPregen(server.id);
  const pause = usePausePregen(server.id);
  const resume = useResumePregen(server.id);
  const busy = set.isPending || pause.isPending || resume.isPending;
  const error = set.error ?? pause.error ?? resume.error;
  const paused = pregen.state === "paused_user";
  return (
    <div className="space-y-3">
      <label className="block space-y-1 text-foreground">
        <span className="text-xs text-muted-foreground">Zone à pré-générer</span>
        <NativeSelect
          value={String(pregen.radius_blocks ?? DEFAULT_RADIUS)}
          disabled={busy}
          onChange={(event) => {
            set.mutate(Number(event.target.value));
          }}
        >
          {pregen.radii.map((radius) => (
            <option key={radius} value={radius}>
              {number(radius)} blocs autour du spawn
            </option>
          ))}
        </NativeSelect>
      </label>
      {pregen.estimated_bytes !== null && (
        <p className="text-xs">Place disque estimée : {gigabytes(pregen.estimated_bytes)}</p>
      )}
      <div className="space-y-1">
        <div className="flex items-center justify-between gap-2">
          <span className="font-medium text-foreground">{pregen.state ? PREGEN_STATE_LABELS[pregen.state] : "—"}</span>
          <span className="tabular-nums">
            {number(pregen.percent, 1)} % · {number(pregen.chunks)} chunks
          </span>
        </div>
        <Progress value={pregen.percent} aria-label="Pré-génération du monde" />
      </div>
      {pregen.state !== "done" && (
        <Button
          type="button"
          variant="outline"
          size="sm"
          disabled={busy}
          onClick={() => {
            if (paused) resume.mutate(undefined);
            else pause.mutate(undefined);
          }}
        >
          {paused ? <Play /> : <Pause />}
          {paused ? "Reprendre" : "Mettre en pause"}
        </Button>
      )}
      {error && <ErrorState title="Action impossible" error={error} />}
    </div>
  );
}

/** The world generated ahead of the players, while the server is empty (ADR 0039). */
export function PregenCard({ server }: { server: ServerItem }) {
  const pregen = usePregen(server);
  return (
    <Card className="gap-4 py-5">
      <CardHeader className="px-5">
        <CardTitle className="flex items-center gap-2 text-base">
          <MapIcon className="size-4 text-primary" aria-hidden />
          Pré-génération du monde
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-3 px-5 text-sm text-muted-foreground">
        {pregen.isPending && <Skeleton className="h-16" />}
        {pregen.isError && (
          <ErrorState title="État indisponible" error={pregen.error} onRetry={() => void pregen.refetch()} />
        )}
        {pregen.data &&
          (!pregen.data.available ? (
            <p>
              Indisponible sur Vanilla pur : la pré-génération passe par Chunky, qui demande Fabric, NeoForge, Forge
              ou Paper.
            </p>
          ) : pregen.data.installed && pregen.data.state !== null ? (
            <Progressing server={server} pregen={pregen.data} />
          ) : (
            <TurnOn server={server} pregen={pregen.data} />
          ))}
      </CardContent>
    </Card>
  );
}
