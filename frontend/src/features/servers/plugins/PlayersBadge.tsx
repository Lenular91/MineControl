import { Monitor, Server, UserCheck, Users, type LucideIcon } from "lucide-react";

import type { PlayersSide } from "@/api/queries";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

type KnownSide = Exclude<PlayersSide, "unknown">;

/** What a mod asks of the players, as Modrinth's authors declare it (ADR 0024). */
const PLAYERS_TEXT: Record<KnownSide, { label: string; text: string; icon: LucideIcon; strong: boolean }> = {
  server_only: {
    label: "Serveur seulement",
    text: "Rien à installer chez les joueurs : le mod agit seulement sur le serveur.",
    icon: Server,
    strong: false,
  },
  optional: {
    label: "Facultatif chez les joueurs",
    text: "Les joueurs se connectent sans ; ceux qui l'installent aussi dans leur jeu (avec le même loader que le serveur) en profitent.",
    icon: UserCheck,
    strong: false,
  },
  required: {
    label: "Obligatoire chez les joueurs",
    text: "Chaque joueur doit l'installer dans son jeu (avec le même loader que le serveur), sinon la connexion est refusée.",
    icon: Users,
    strong: true,
  },
  players_first: {
    label: "Surtout chez les joueurs",
    text: "Un mod fait pour le jeu des joueurs : sur le serveur, il ne sert qu'à ceux qui l'ont installé aussi.",
    icon: Monitor,
    strong: false,
  },
};

/** Nothing when Modrinth does not say. */
export function PlayersBadge({ side, className }: { side: PlayersSide | undefined; className?: string }) {
  if (side === undefined || side === "unknown") return null;
  const { label, text, icon: Icon, strong } = PLAYERS_TEXT[side];
  return (
    <Badge
      variant="outline"
      title={text}
      className={cn(strong ? "border-warning/50 text-warning" : "text-muted-foreground", className)}
    >
      <Icon aria-hidden />
      {label}
    </Badge>
  );
}

/** The badge's meaning, written out: where hovering is not possible. */
export function PlayersNote({ side }: { side: PlayersSide | undefined }) {
  if (side === undefined || side === "unknown") return null;
  const { label, text, strong } = PLAYERS_TEXT[side];
  return (
    <p className={cn("text-sm", strong ? "text-warning" : "text-muted-foreground")}>
      <span className="font-medium">{label} :</span> {text}
    </p>
  );
}
