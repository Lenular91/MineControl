import { Download } from "lucide-react";
import { Button } from "@/components/ui/button";
import { hanami, supportsHanami } from "../create/fkFormat";

interface Props { version: string; teams: number; disabled: boolean; installing: boolean; install: () => void }

/** The map drawn for MineControl, ahead of the others. Nothing installs it but its button. */
export function FkHanamiCard({ version, teams, disabled, installing, install }: Props) {
  const supported = supportsHanami(version);
  return <article aria-label={hanami.name} className="grid overflow-hidden rounded-xl border border-primary/50 bg-primary/5 text-sm @min-[38rem]/fk:grid-cols-[minmax(0,17rem)_1fr]">
    <img src="/maps/hanami.webp" width={760} height={760} loading="lazy" className="aspect-video size-full bg-[#3873ba] object-cover @min-[38rem]/fk:aspect-square @min-[38rem]/fk:object-contain"
      alt="Vue du ciel : une île en forme de fleur de cerisier, un camp sur chacun de ses cinq pétales" />
    <div className="flex flex-col gap-3 p-4">
      <div>
        <p className="text-xs font-medium text-primary">La carte de MineControl · {hanami.bases} bases{teams < hanami.bases ? ` · ${String(hanami.bases - teams)} en réserve` : ""}</p>
        <h4 className="mt-1 text-base font-semibold">{hanami.name}</h4>
      </div>
      <p>Une île en fleur de cerisier : un camp par pétale, chacun avec sa saison, et le grand arbre Sakura au centre. Des grottes sur plusieurs étages, riches en minerais, courent sous toute l’île, et on en remonte toujours sans poser de bloc. Le Nether est une petite arène fermée, avec blazes et verrues.</p>
      <ul className="list-disc space-y-1 pl-4 text-muted-foreground">
        <li>48 emplacements préparés pour les coffres à crocheter</li>
        <li>Bordure de 1 000 blocs et bases déjà placées, rayon 15</li>
        <li>Minecraft 1.8.8, ou 1.20 et plus récent</li>
      </ul>
      {supported
        ? <Button className="mt-auto self-start" aria-label={`Installer ${hanami.name}`} disabled={disabled} onClick={install}>
          <Download />{installing ? "Installation…" : "Installer cette carte"}</Button>
        : <p className="mt-auto text-warning">La carte Hanami existe pour Minecraft 1.8.8 et pour Minecraft 1.20 ou plus récent. Ce serveur est en {version}.</p>}
    </div>
  </article>;
}
