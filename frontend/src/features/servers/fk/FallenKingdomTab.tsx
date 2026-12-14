import { useState } from "react";

import { useFallenKingdom, useFkTeams, type FkTeam, type FkView, type ServerItem } from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Skeleton } from "@/components/ui/skeleton";
import { FkBasesCard } from "@/features/servers/fk/FkBasesCard";
import { FkGameCard } from "@/features/servers/fk/FkGameCard";
import { FkRulesCard } from "@/features/servers/fk/FkRulesCard";
import { FkTeamsCard } from "@/features/servers/fk/FkTeamsCard";

/** The teams and game master being edited, shared by the teams and bases cards. */
export interface TeamsDraft {
  teams: FkTeam[];
  gameMaster: string | null;
  dirty: boolean;
  setTeams: (teams: FkTeam[]) => void;
  setGameMaster: (name: string | null) => void;
  save: () => void;
  saving: boolean;
  error: unknown;
}

/** The game master's tab of a Fallen Kingdom server (ADR 0042). */
export function FallenKingdomTab({ server }: { server: ServerItem }) {
  const fk = useFallenKingdom(server);
  if (fk.isPending) {
    return (
      <div className="space-y-4" aria-busy="true" aria-label="Chargement du Fallen Kingdom">
        <Skeleton className="h-40" />
        <Skeleton className="h-64" />
      </div>
    );
  }
  if (!fk.data) {
    return (
      <ErrorState
        title="Impossible de charger le Fallen Kingdom"
        error={fk.error}
        onRetry={() => void fk.refetch()}
      />
    );
  }
  // A new saved set-up (or a refresh with changes) starts the editing again from it.
  const saved = JSON.stringify([fk.data.teams, fk.data.game_master]);
  return <FkPanels key={saved} server={server} view={fk.data} />;
}

/** The teams as the answer gives them, every field filled in. */
function savedTeams(view: FkView): FkTeam[] {
  return view.teams.map((team) => ({ ...team, players: team.players ?? [], block: team.block ?? null }));
}

function FkPanels({ server, view }: { server: ServerItem; view: FkView }) {
  const [teams, setTeams] = useState<FkTeam[]>(() => savedTeams(view));
  const [gameMaster, setGameMaster] = useState<string | null>(view.game_master);
  const save = useFkTeams(server.id);
  const dirty = JSON.stringify([teams, gameMaster]) !== JSON.stringify([savedTeams(view), view.game_master]);
  const draft: TeamsDraft = {
    teams,
    gameMaster,
    dirty,
    setTeams: (next) => {
      setTeams(next);
      save.reset();
    },
    setGameMaster: (name) => {
      setGameMaster(name);
      // the game master plays in no team
      if (name) {
        const key = name.toLowerCase();
        setTeams(teams.map((team) => ({ ...team, players: team.players.filter((p) => p.toLowerCase() !== key) })));
      }
      save.reset();
    },
    save: () => {
      save.mutate({ game_master: gameMaster, teams: teams.map((team) => ({ ...team, block: team.block === "" ? null : team.block })) });
    },
    saving: save.isPending,
    error: save.error,
  };
  return (
    <div className="space-y-4">
      <FkGameCard server={server} view={view} />
      <div className="grid gap-4 xl:grid-cols-2">
        <FkTeamsCard server={server} view={view} draft={draft} />
        <FkBasesCard server={server} draft={draft} />
      </div>
      <FkRulesCard server={server} view={view} />
    </div>
  );
}
