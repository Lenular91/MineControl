import { Users } from "lucide-react";

import type { Minigames } from "@/api/queries";
import { joinNames, type ServerForm } from "@/features/servers/create/form";
import { VersionCheck } from "@/features/servers/create/VersionStep";

/** What a minigames server contains; its software and version are fixed. */
export function MinigamesStep({ minigames, form }: { minigames: Minigames; form: ServerForm }) {
  return (
    <div className="space-y-6">
      <section className="space-y-3" aria-labelledby="minigames-title">
        <h2 id="minigames-title" className="text-sm font-medium">
          Jeux installés avec le hub
        </h2>
        <ul className="grid gap-3 sm:grid-cols-2">
          {minigames.games.map((game) => (
            <li key={game.id} className="space-y-1.5 rounded-lg border p-3">
              <p className="font-medium">{game.name}</p>
              <p className="text-sm text-muted-foreground">{game.description}</p>
              <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
                <Users className="size-3.5" aria-hidden />
                {game.min_players} à {game.max_players} joueurs
              </p>
            </li>
          ))}
        </ul>
      </section>

      <div className="space-y-1.5 text-sm text-muted-foreground">
        <p>
          Logiciel : <span className="font-medium text-foreground">Paper {minigames.minecraft_version}</span>, la
          version pour laquelle tous ces jeux existent. Vos amis se connectent avec Minecraft{" "}
          {minigames.minecraft_version}.
        </p>
        <p>Plugins téléchargés depuis Modrinth et vérifiés : {joinNames(minigames.plugins)}.</p>
        <p>À la connexion, Minecraft demande d'accepter un petit pack de textures pour l'affichage.</p>
      </div>

      <VersionCheck form={form} />
    </div>
  );
}
