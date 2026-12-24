import { ChevronRight, Users } from "lucide-react";

import type { Minigames } from "@/api/queries";
import { joinNames, type ServerForm } from "@/features/servers/create/form";
import { VersionCheck } from "@/features/servers/create/VersionStep";
import { byCategory } from "@/features/servers/minigames/categories";

/** What a minigames server contains; its software and version are fixed. */
export function MinigamesStep({ minigames, form }: { minigames: Minigames; form: ServerForm }) {
  return (
    <div className="space-y-6">
      <section className="space-y-3" aria-labelledby="minigames-title">
        <h2 id="minigames-title" className="text-sm font-medium">
          {minigames.games.length} jeux installés avec le hub
        </h2>
        <p className="text-sm text-muted-foreground">Cliquez sur un jeu pour lire ses règles.</p>
        {byCategory(minigames.games).map((category, index) => (
          <div key={category.name} className="space-y-2">
            <h3 id={`minigames-${String(index)}`} className="text-xs font-medium text-muted-foreground">{category.name}</h3>
            <ul className="grid items-start gap-2 sm:grid-cols-2" aria-labelledby={`minigames-${String(index)}`}>
              {category.games.map((game) => (
                <li key={game.id}>
                  <details className="group rounded-lg border open:bg-muted/40">
                    <summary className="flex cursor-pointer list-none items-center gap-2 rounded-lg px-3 py-2.5 text-sm [&::-webkit-details-marker]:hidden">
                      <ChevronRight className="size-4 shrink-0 text-muted-foreground transition-transform group-open:rotate-90" aria-hidden />
                      <span className="min-w-0 flex-1 font-medium">{game.name}</span>
                      <span className="flex items-center gap-1.5 text-xs whitespace-nowrap text-muted-foreground">
                        <Users className="size-3.5" aria-hidden />
                        {game.min_players} à {game.max_players}
                        <span className="sr-only">joueurs</span>
                      </span>
                    </summary>
                    <p className="px-3 pb-3 pl-9 text-sm text-muted-foreground">{game.description}</p>
                  </details>
                </li>
              ))}
            </ul>
          </div>
        ))}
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
