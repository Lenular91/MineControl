import { Save, Shuffle, UserPlus, Users, X } from "lucide-react";
import { useId, useState } from "react";

import {
  useFkPlayers,
  useFkShuffle,
  useFkSplit,
  useServerPlayers,
  type FkView,
  type ServerItem,
} from "@/api/queries";
import { ConfirmDialog } from "@/components/feedback/ConfirmDialog";
import { ErrorState } from "@/components/states/ErrorState";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, NativeSelect } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { FK_MAX_PLAYERS, FK_MIN_PLAYERS } from "@/features/servers/create/form";
import type { TeamsDraft } from "@/features/servers/fk/FallenKingdomTab";
import { COLOR_LABELS } from "@/features/servers/fk/fkLabels";
import { cn } from "@/lib/utils";

const PLAYER = /^[A-Za-z0-9_]{3,16}$/;

interface TeamsCardProps {
  server: ServerItem;
  view: FkView;
  draft: TeamsDraft;
}

/** Expected players, proposed splits, the game master and the teams. */
export function FkTeamsCard({ server, view, draft }: TeamsCardProps) {
  const split = useFkSplit(server.id);
  const shuffle = useFkShuffle(server.id);
  const [pendingSplit, setPendingSplit] = useState<number[] | null>(null);
  const players = useServerPlayers(server.id);
  const masterId = useId();

  const placed = draft.teams.some((team) => team.players.length > 0 || team.manual);
  const [roster, setRoster] = useState("");
  const names = roster.trim().split(/[\s,;]+/u).filter(Boolean);
  const rosterError = names.length > 40 ? "40 joueurs maximum."
    : names.some((name) => !PLAYER.test(name)) ? "Vérifiez les pseudos. Utilisez 3 à 16 lettres, chiffres ou traits de soulignement."
    : new Set(names.map((name) => name.toLowerCase())).size !== names.length ? "Un pseudo apparaît plusieurs fois."
    : names.some((name) => name.toLowerCase() === draft.gameMaster?.toLowerCase()) ? "Retirez le maître du jeu de la liste." : "";
  const fromPlayers = (list: string[]) => {
    const pool = new Map<string,string>();
    for (const name of list) {
      if (PLAYER.test(name) && name.toLowerCase() !== draft.gameMaster?.toLowerCase()) pool.set(name.toLowerCase(), name);
    }
    setRoster([...pool.values()].join(", "));
  };
  const known = new Set<string>(players.data?.whitelist.map((player) => player.name) ?? []);
  for (const player of players.data?.online?.names ?? []) known.add(player);
  for (const team of draft.teams) for (const player of team.players) known.add(player);
  if (draft.gameMaster) known.add(draft.gameMaster);

  const chooseSplit = (sizes: number[]) => {
    if (placed) setPendingSplit(sizes);
    else split.mutate(sizes);
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Users className="size-4 text-primary" aria-hidden />
          Joueurs et équipes
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-5">
        <ExpectedPlayers server={server} view={view} dirty={draft.dirty} />

        <div className="space-y-2">
          <p className="text-sm font-medium">Répartitions proposées</p>
          <div className="flex flex-wrap gap-2" role="group" aria-label="Répartitions proposées">
            {view.splits.map((item) => (
              <Button
                key={item.label}
                type="button"
                size="sm"
                variant="outline"
                disabled={split.isPending || draft.dirty}
                onClick={() => {
                  chooseSplit(item.sizes);
                }}
              >
                {item.label}
                {item.even && <span className="text-xs text-muted-foreground">égal</span>}
              </Button>
            ))}
          </div>
          <p className="text-xs text-muted-foreground">
            {draft.dirty ? "Enregistrez les équipes avant de changer la répartition."
              : "Crée les équipes avec des noms et couleurs par défaut, modifiables ensuite."}
          </p>
        </div>

        <div className="space-y-1.5">
          <Label htmlFor={masterId}>Maître du jeu</Label>
          <Input
            id={masterId}
            list={`${masterId}-players`}
            value={draft.gameMaster ?? ""}
            maxLength={16}
            placeholder="Pseudo Minecraft"
            className="max-w-xs"
            onChange={(event) => {
              draft.setGameMaster(event.target.value.trim() || null);
            }}
          />
          <datalist id={`${masterId}-players`}>
            {[...known].map((name) => (
              <option key={name} value={name} />
            ))}
          </datalist>
          <p className="text-xs text-muted-foreground">
            Il reste hors équipe. « Préparer » lui donne les droits d’opérateur.
          </p>
        </div>

        {draft.teams.length > 0 && (
          <div className="space-y-2 rounded-xl border bg-muted/20 p-3">
            <label className="space-y-2 text-sm font-medium">
              <span>Répartition rapide</span>
              <textarea rows={2} placeholder="Collez les pseudos, séparés par des espaces ou des virgules"
                className="block w-full resize-y rounded-md border bg-background p-2 text-sm font-normal"
                value={roster} onChange={(event) => { setRoster(event.target.value); }} />
            </label>
            <div className="flex flex-wrap gap-2">
              <Button size="sm" type="button" variant="outline" disabled={!players.data?.whitelist.length}
                onClick={() => { fromPlayers(players.data?.whitelist.map((p) => p.name) ?? []); }}>Liste blanche</Button>
              <Button size="sm" type="button" variant="outline" disabled={!players.data?.online?.names.length}
                onClick={() => { fromPlayers(players.data?.online?.names ?? []); }}>Connectés</Button>
              <Button size="sm" type="button" disabled={!names.length || Boolean(rosterError)}
                onClick={() => {
                  draft.setTeams(draft.teams.map((team, i) => ({ ...team, players: names.filter((_, n) => n % draft.teams.length === i) })));
                }}>Répartir la liste ({names.length})</Button>
            </div>
            <p className="text-xs text-muted-foreground">Remplace la répartition à l’écran, dans l’ordre des pseudos. Vérifiez les équipes avant d’enregistrer.</p>
            {rosterError && <p role="alert" className="text-sm text-destructive">{rosterError}</p>}
          </div>
        )}
        {draft.teams.length === 0 ? (
          <p className="text-sm text-muted-foreground">Aucune équipe : choisissez une répartition.</p>
        ) : (
          <div className="grid items-start gap-3 @min-[42rem]/fk:grid-cols-2">
            {draft.teams.map((_, index) => (
              <TeamEditor key={index} index={index} draft={draft} colors={view.colors} />
            ))}
          </div>
        )}

        {(draft.error ?? split.error ?? shuffle.error) !== null && (
          <ErrorState title="Équipes non enregistrées" error={draft.error ?? split.error ?? shuffle.error} />
        )}

        <div className="flex flex-wrap gap-2 border-t pt-4">
          <Button type="button" disabled={!draft.dirty || draft.saving} onClick={draft.save}>
            <Save />
            {draft.saving ? "Enregistrement…" : "Enregistrer les équipes"}
          </Button>
          <Button
            type="button"
            variant="outline"
            disabled={draft.dirty || draft.teams.length === 0 || shuffle.isPending}
            onClick={() => {
              shuffle.mutate(undefined);
            }}
          >
            <Shuffle />
            Répartir au hasard
          </Button>
          <p className="text-xs text-muted-foreground">Le tirage au hasard inclut aussi les pseudos de la liste blanche, sauf le maître du jeu.</p>
          {draft.dirty && (
            <p className="self-center text-xs text-muted-foreground">Modifications non enregistrées.</p>
          )}
        </div>
      </CardContent>

      {pendingSplit && (
        <ConfirmDialog
          title="Remplacer les équipes ?"
          confirmLabel="Remplacer"
          pending={split.isPending}
          onCancel={() => {
            setPendingSplit(null);
          }}
          onConfirm={() => {
            split.mutate(pendingSplit, {
              onSuccess: () => {
                setPendingSplit(null);
              },
            });
          }}
        >
          Les équipes actuelles et leurs joueurs sont remplacés par {String(pendingSplit.length)} équipes vides.
        </ConfirmDialog>
      )}
    </Card>
  );
}

function ExpectedPlayers({ server, view, dirty }: { server: ServerItem; view: FkView; dirty: boolean }) {
  const id = useId();
  const update = useFkPlayers(server.id);
  const [value, setValue] = useState(String(view.expected_players));
  const number = Number(value);
  const valid = Number.isInteger(number) && number >= FK_MIN_PLAYERS && number <= FK_MAX_PLAYERS;
  return (
    <div className="space-y-1.5">
      <Label htmlFor={id}>Joueurs prévus</Label>
      <div className="flex flex-wrap items-center gap-2">
        <Input
          id={id}
          type="number"
          inputMode="numeric"
          min={FK_MIN_PLAYERS}
          max={FK_MAX_PLAYERS}
          value={value}
          aria-invalid={!valid}
          className="w-24"
          onChange={(event) => {
            setValue(event.target.value);
            update.reset();
          }}
        />
        <Button
          type="button"
          size="sm"
          variant="outline"
          disabled={dirty || !valid || number === view.expected_players || update.isPending}
          onClick={() => {
            update.mutate(number);
          }}
        >
          Modifier
        </Button>
        <span className="text-sm text-muted-foreground">
          Carte de {view.border_side} × {view.border_side} blocs
        </span>
      </div>
      {!valid && (
        <p className="text-xs text-destructive">
          Entre {FK_MIN_PLAYERS} et {FK_MAX_PLAYERS} joueurs.
        </p>
      )}
      {update.isError && <ErrorState title="Nombre de joueurs non modifié" error={update.error} />}
      <p className="text-xs text-muted-foreground">
        Modifiable à tout moment : la carte et les bases proposées suivent, appliquées au prochain « Préparer ».
      </p>
    </div>
  );
}

function TeamEditor({ index, draft, colors }: { index: number; draft: TeamsDraft; colors: string[] }) {
  const team = draft.teams[index];
  const [newPlayer, setNewPlayer] = useState("");
  if (!team) return null;
  const others = draft.teams.filter((_, i) => i !== index);
  const change = (changes: Partial<typeof team>) => {
    draft.setTeams(draft.teams.map((item, i) => (i === index ? { ...item, ...changes } : item)));
  };
  const move = (player: string, target: number) => {
    draft.setTeams(
      draft.teams.map((item, i) => {
        if (i === index) return { ...item, players: item.players.filter((p) => p !== player) };
        if (i === target) return { ...item, players: [...item.players, player] };
        return item;
      }),
    );
  };
  const taken = new Set(draft.teams.flatMap((item) => item.players.map((p) => p.toLowerCase())));
  const candidate = newPlayer.trim();
  const canAdd =
    PLAYER.test(candidate) &&
    !taken.has(candidate.toLowerCase()) &&
    candidate.toLowerCase() !== (draft.gameMaster ?? "").toLowerCase();
  const swatch = COLOR_LABELS[team.color]?.swatch;

  return (
    <section className="min-w-0 space-y-2 rounded-lg border p-3" aria-label={`Équipe ${team.name}`}>
      <div className="flex flex-wrap items-center gap-2">
        <span className="size-3 shrink-0 rounded-full border" style={{ backgroundColor: swatch }} aria-hidden />
        <Input
          aria-label={`Nom de l'équipe ${String(index + 1)}`}
          value={team.name}
          maxLength={16}
          className="h-8 w-36"
          onChange={(event) => {
            change({ name: event.target.value });
          }}
        />
        <NativeSelect
          aria-label={`Couleur de l'équipe ${team.name}`}
          value={team.color}
          className="h-8 w-32"
          onChange={(event) => {
            change({ color: event.target.value });
          }}
        >
          {colors.map((color) => (
            <option key={color} value={color}>
              {COLOR_LABELS[color]?.label ?? color}
            </option>
          ))}
        </NativeSelect>
        <Badge variant="secondary">
          {team.players.length} joueur{team.players.length > 1 ? "s" : ""}
        </Badge>
      </div>
      {team.players.length > 0 && (
        <ul className="flex flex-wrap gap-2">
          {team.players.map((player) => (
            <li key={player} className="flex min-w-0 flex-wrap items-center gap-1 rounded-md border bg-accent/30 py-0.5 pr-1 pl-2 text-sm">
              {player}
              {others.length > 0 && (
                <NativeSelect
                  aria-label={`Déplacer ${player}`}
                  value=""
                  className="h-7 w-auto max-w-full border-none bg-transparent px-1 text-xs"
                  onChange={(event) => {
                    move(player, Number(event.target.value));
                  }}
                >
                  <option value="" disabled>
                    Déplacer…
                  </option>
                  {draft.teams.map((item, i) =>
                    i === index ? null : (
                      <option key={item.name} value={i}>
                        {item.name}
                      </option>
                    ),
                  )}
                </NativeSelect>
              )}
              <Button
                type="button"
                variant="ghost"
                size="icon"
                className="size-6"
                aria-label={`Retirer ${player}`}
                onClick={() => {
                  change({ players: team.players.filter((p) => p !== player) });
                }}
              >
                <X className="size-3.5" />
              </Button>
            </li>
          ))}
        </ul>
      )}
      <form
        className="flex flex-wrap gap-2"
        onSubmit={(event) => {
          event.preventDefault();
          if (!canAdd) return;
          change({ players: [...team.players, candidate] });
          setNewPlayer("");
        }}
      >
        <Input
          aria-label={`Ajouter un joueur à ${team.name}`}
          value={newPlayer}
          maxLength={16}
          placeholder="Pseudo"
          className={cn("h-8 min-w-0 flex-1 basis-28")}
          onChange={(event) => {
            setNewPlayer(event.target.value);
          }}
        />
        <Button type="submit" size="sm" variant="ghost" disabled={!canAdd}>
          <UserPlus />
          Ajouter
        </Button>
      </form>
    </section>
  );
}
