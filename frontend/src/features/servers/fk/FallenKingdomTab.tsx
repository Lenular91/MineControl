import { Map, Shield, Flag, Gamepad2, Gift, RefreshCw, SlidersHorizontal, Trophy, Users } from "lucide-react";
import { useRef, useState } from "react";
import { useServerBackups } from "@/api/queries/backups";
import { isActive } from "@/features/servers/backups/backupLabels";
import { JobStatus } from "@/features/servers/backups/BackupParts";
import { Button } from "@/components/ui/button";
import { FkEvents } from "./FkEvents";
import { FkDirector } from "./FkDirector";
import { FkChests } from "./FkChests";
import { FkCatalog } from "./FkCatalog";
import { FkMaps } from "./FkMaps";
import { FkReports } from "./FkReports";
import { FkTools } from "./FkTools";
import { REPORTS_SECTION, gameUnderway } from "./fkLabels";

import { useFallenKingdom, useFkTerrain, useFkTeams, type FkTeam, type FkView, type ServerItem } from "@/api/queries";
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
  return (
    <div className="@container/fk min-w-0 space-y-3 wrap-anywhere [&_[data-slot=button]]:max-w-full [&_[data-slot=button]]:whitespace-normal [&_[data-slot=button]]:h-auto [&_[data-slot=button]]:min-h-8 [&_[data-slot=button]]:py-1.5 [&_[data-size=icon-sm]]:shrink-0">
      {fk.isError && <ErrorState title="Actualisation impossible" error={fk.error} onRetry={() => void fk.refetch()} />}
      <FkPanels key={server.id} server={server} view={fk.data} stale={fk.isError}
        refresh={() => { void fk.refetch(); }} fetching={fk.isFetching} />
    </div>
  );
}

const sections = [
  ["Carte", Map, 1], ["Équipes", Shield, 0], ["Bases", Flag, 5], ["Joueurs", Users, 6],
  ["Règles", SlidersHorizontal, 2], ["En jeu", Gamepad2, 3], ["Événements", Gift, 4], ["Bilan", Trophy, REPORTS_SECTION],
] as const;

/** The teams as the answer gives them, every field filled in. */
function savedTeams(view: FkView): FkTeam[] {
  return view.teams.map((team) => ({ ...team, players: team.players ?? [], block: team.block ?? null }));
}

interface Panels {
  server: ServerItem;
  view: FkView;
  stale: boolean;
  refresh: () => void;
  fetching: boolean;
}

function FkPanels({ server, view, stale, refresh, fetching }: Panels) {
  const [section, setSection] = useState(() => {
    if (server.running && gameUnderway(view.live)) return 3;
    return view.requested_map || (!view.target_teams && !view.teams.length) ? 1 : 0;
  });
  const menu = useRef<HTMLDivElement>(null);
  const navigate = (index: number) => {
    setSection(index);
    menu.current?.scrollIntoView({ block: "start" });
  };
  const [rulesDirty, setRulesDirty] = useState(false);
  const saved = JSON.stringify([view.world, view.requested_map, view.arena, view.teams, view.game_master, view.expected_players, view.target_teams]);
  const job = useServerBackups(server.id).data?.job;
  const restore = job?.operation === "restore" ? job : null;
  const locked = view.launching || stale || isActive(restore);
  return (
    <>
      {restore && <JobStatus job={restore} />}
      <Setup navigate={navigate} key={saved} server={server} view={view} section={section} locked={locked} rulesDirty={rulesDirty}
        navigation={
          <div ref={menu} className="flex scroll-mt-4 items-center gap-2">
            <div className="grid min-w-0 flex-1 grid-cols-2 gap-1 rounded-xl border bg-card p-1 @min-[30rem]/fk:grid-cols-4 @min-[56rem]/fk:grid-cols-8" role="group" aria-label="Organisation de la partie">
              {sections.map(([label, Icon, i]) => (
                <Button key={label} type="button" size="sm" variant={section === i ? "secondary" : "ghost"}
                  aria-pressed={section === i} className="h-auto min-h-9 gap-1 px-1 text-xs whitespace-normal aria-pressed:bg-primary/15 aria-pressed:text-primary @min-[64rem]/fk:text-sm"
                  onClick={() => { navigate(i); }}>
                  <Icon aria-hidden className="hidden @min-[22rem]/fk:block" />{label}{i===2 && rulesDirty ? " *" : ""}
                </Button>
              ))}
            </div>
            <Button size="icon-sm" variant="outline" aria-label="Actualiser la partie" title="Actualiser la partie"
              onClick={refresh} disabled={fetching}><RefreshCw aria-hidden /></Button>
          </div>
        } />
      <fieldset disabled={locked} hidden={section !== 2} className="min-w-0">
        <FkRulesCard server={server} view={view} changed={setRulesDirty} />
      </fieldset>
    </>
  );
}

interface SetupProps {
  server: ServerItem;
  view: FkView;
  section: number;
  navigation: React.ReactNode;
  navigate: (index: number) => void;
  locked: boolean;
  rulesDirty: boolean;
}

function Setup({ server, view, section, navigation, navigate, locked, rulesDirty }: SetupProps) {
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
      // The game master keeps their team when they also play.
      setGameMaster(name);
      save.reset();
    },
    save: () => {
      save.mutate({ expected_world: view.world, game_master: gameMaster, teams: teams.map((team) => ({ ...team, block: team.block === "" ? null : team.block })) });
    },
    saving: save.isPending,
    error: save.error,
  };
  const terrain = useFkTerrain(server.id, view, !locked && ([5,3,4].includes(section)));
  const underway = gameUnderway(view.live) || Boolean(view.live.pending);
  return (
    <>
      <FkGameCard navigate={navigate} section={section} rulesDirty={rulesDirty} server={server} view={view} blocked={locked} dirty={dirty || rulesDirty || save.isPending} />
      {navigation}
      {dirty && ![0,5,6].includes(section) && <p className="text-sm text-warning">Enregistrez les changements dans Équipes, Bases ou Joueurs.</p>}
      <fieldset hidden={section !== 0 && section !== 6} disabled={locked || save.isPending || underway} className="min-w-0">
        <FkTeamsCard playersStep={section === 6} server={server} view={view} draft={draft} />
      </fieldset>
      <fieldset hidden={section !== 1} disabled={locked || save.isPending} className="min-w-0 space-y-4">
        {section === 1 && <>
          <FkCatalog server={server} view={view} dirty={dirty || rulesDirty} underway={underway} />
          <FkMaps compact={false} server={server} view={view} dirty={dirty || rulesDirty} />
        </>}
      </fieldset>
      <fieldset hidden={section !== 5} disabled={locked || save.isPending} className="min-w-0 space-y-4">
        <FkBasesCard terrain={terrain} server={server} view={view} draft={draft} underway={underway} />
      </fieldset>
      {section === 3 && <fieldset disabled={locked} className="min-w-0">
        <FkDirector key={server.process?.started_at ?? server.status} server={server} view={view}
          terrain={terrain} locked={locked} dirty={dirty || save.isPending} events={() => { navigate(4); }} />
      </fieldset>}
      <fieldset hidden={section !== 4} disabled={locked} className="min-w-0 space-y-3">
        <FkChests server={server} view={view} terrain={terrain} dirty={dirty || save.isPending} />
      </fieldset>
      <fieldset hidden={section !== 4 && section !== 3} disabled={locked} className="min-w-0">
        <FkEvents server={server} view={view} dirty={dirty || rulesDirty || save.isPending} />
      </fieldset>
      <fieldset hidden={section !== 3} disabled={locked} className="min-w-0">
        <FkTools server={server} view={view} dirty={dirty} underway={underway} />
      </fieldset>
      {section === REPORTS_SECTION && <fieldset disabled={locked} className="min-w-0">
        <FkReports server={server} view={view} />
      </fieldset>}
    </>
  );
}
