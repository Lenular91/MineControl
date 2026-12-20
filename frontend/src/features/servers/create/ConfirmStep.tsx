import { maps, namesOf } from "./fkFormat";
import { ExternalLink } from "lucide-react";
import type { ReactNode } from "react";

import { useCatalogVersion, usePerformanceAvailability, type CatalogVersionDetail } from "@/api/queries";
import { Label } from "@/components/ui/label";
import {
  availableMods,
  canOptimize,
  canPregen,
  EULA_URL,
  fkBorderSide,
  type ServerForm,
} from "@/features/servers/create/form";
import { MotdText } from "@/features/servers/identity/MotdPreview";
import { formatMegabytes } from "@/lib/format";
import {
  DIFFICULTY_LABELS,
  FK_COMBAT_LABELS,
  GAMEMODE_LABELS,
  JVM_PROFILE_LABELS,
  SOFTWARE_LABELS,
} from "@/lib/labels";
import { toSection } from "@/lib/motd";

interface ConfirmStepProps {
  form: ServerForm;
  onChange: (changes: Partial<ServerForm>) => void;
  /** The server is made from this modpack: its name, version and loader's version. */
  modpack?: { name: string; version: string; loaderVersion: string } | undefined;
}

function loaderBuild(software: ServerForm["software"], detail: CatalogVersionDetail | undefined) {
  if (software === "neoforge") return detail?.neoforge.version ?? null;
  if (software === "forge") return detail?.forge.version ?? null;
  return null;
}

/** Summary, and the EULA: accepted only by the user's own explicit action. */
export function ConfirmStep({ form, onChange, modpack }: ConfirmStepProps) {
  const detail = useCatalogVersion(form.minecraftVersion);
  // The loader's build the installer will set up: NeoForge's stable one, Forge's recommended one.
  const loader = modpack ? null : loaderBuild(form.software, detail.data);
  const availability = usePerformanceAvailability(form.software, form.minecraftVersion, !modpack);
  const pregen = !modpack && !form.fk?.map && canPregen(form.software, form.optimized && canOptimize(form.software, availability.data));
  const rows: [string, ReactNode][] = [
    ["Nom", form.name.trim()],
    ["Logiciel", `${SOFTWARE_LABELS[form.software]} ${form.minecraftVersion}`],
    ["Mémoire", `${formatMegabytes(form.memoryMinMb)} – ${formatMegabytes(form.memoryMaxMb)}`],
    ["Port", String(form.port)],
    ["Joueurs maximum", String(form.maxPlayers)],
    ["Mode", `${GAMEMODE_LABELS[form.gamemode]} · ${DIFFICULTY_LABELS[form.difficulty]}`],
    ["Message d'accueil", form.motd.trim() ? <MotdText motd={toSection(form.motd)} /> : "—"],
    ["Options Java", JVM_PROFILE_LABELS[form.jvmProfile]],
  ];
  if (form.fk) {
    const side = fkBorderSide(form.fk.expectedPlayers);
    rows.splice(
      2,
      0,
      ["Type", "Fallen Kingdom"],
      ["Combat", FK_COMBAT_LABELS[form.fk.combat]],
      ["Maître du jeu", form.fk.host ? `${form.fk.host} · une place supplémentaire` : "À définir"],
      ["Équipes", `${String(form.fk.count)} · ${String(namesOf(form.fk).length)} joueurs répartis`],
      ["Carte", form.fk.map ? `${maps.find((item) => item.id === form.fk?.map)?.name ?? ""} · ZIP à importer` : `${String(side)} × ${String(side)} blocs`],
    );
    rows.splice(rows.findIndex(([label]) => label === "Joueurs maximum"), 1, [
      "Joueurs prévus",
      String(form.fk.expectedPlayers),
    ]);
  }
  if (modpack) {
    rows.splice(1, 1, ["Modpack", `${modpack.name} ${modpack.version}`], [
      "Logiciel",
      `${SOFTWARE_LABELS[form.software]} ${form.minecraftVersion} · loader ${modpack.loaderVersion}`,
    ]);
  } else {
    if (form.software === "fabric") {
      rows.splice(2, 0, ["Fabric API", form.fabricApi ? "Installée avec le serveur" : "Non installée"]);
    } else if (loader) {
      rows.splice(2, 0, [`Version de ${SOFTWARE_LABELS[form.software]}`, loader]);
    }
    if (form.software !== "paper") {
      const names = availableMods(availability.data);
      const optimized = form.optimized && canOptimize(form.software, availability.data);
      const mods = names.length > 0 ? names.join(", ") : "mods vérifiés à l'installation";
      rows.splice(2, 0, ["Optimisation", optimized ? `${mods} · vue 12` : "Non"]);
    }
  }
  return (
    <div className="space-y-6">
      <dl className="grid min-w-0 gap-2 text-sm" aria-label="Récapitulatif">
        {rows.map(([label, value]) => (
          <div key={label} className="flex min-w-0 justify-between gap-4">
            <dt className="shrink-0 text-muted-foreground">{label}</dt>
            {/* min-w-0: a long value is cut inside the card instead of widening it */}
            <dd className="min-w-0 truncate text-right font-medium">{value}</dd>
          </div>
        ))}
      </dl>

      {form.fk?.map && <p className="rounded-lg border p-3 text-sm text-muted-foreground">
        La pré-génération est désactivée pour que vous puissiez importer le terrain avant le premier démarrage.
      </p>}
      {pregen && (
        <div className="space-y-1 rounded-lg border p-4">
          <Label className="items-start leading-normal font-normal">
            <input
              type="checkbox"
              className="mt-1 accent-primary"
              checked={form.pregen}
              onChange={(event) => {
                onChange({ pregen: event.target.checked });
              }}
            />
            <span>Pré-générer le monde (recommandé)</span>
          </Label>
          <p className="pl-6 text-xs text-muted-foreground">
            {form.acceptEula
              ? "Le serveur démarrera environ une minute pour préparer le monde autour du spawn."
              : "Le monde sera préparé automatiquement au premier lancement, tant que personne ne joue."}{" "}
            Vos amis arrivent dans un monde déjà prêt.
          </p>
        </div>
      )}

      <div className="space-y-2 rounded-lg border p-4">
        <Label className="items-start leading-normal font-normal">
          <input
            type="checkbox"
            className="mt-1 accent-primary"
            checked={form.acceptEula}
            onChange={(event) => {
              onChange({ acceptEula: event.target.checked });
            }}
          />
          <span>
            J'ai lu et j'accepte le{" "}
            <a
              href={EULA_URL}
              target="_blank"
              rel="noreferrer noopener"
              className="inline-flex items-center gap-1 text-primary underline-offset-4 hover:underline"
            >
              contrat de licence utilisateur final de Minecraft (EULA)
              <ExternalLink className="size-3" aria-hidden />
            </a>
            .
          </span>
        </Label>
        <p className="text-xs text-muted-foreground">
          {form.acceptEula
            ? "Votre acceptation sera enregistrée dans le fichier eula.txt du serveur."
            : "Sans votre acceptation, le serveur sera installé mais ne pourra pas démarrer. Vous pourrez l'accepter plus tard."}
        </p>
      </div>
    </div>
  );
}
