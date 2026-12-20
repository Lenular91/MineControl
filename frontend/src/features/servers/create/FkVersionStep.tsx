import { supportsOldschool } from "./fkFormat";
import { useId } from "react";

import type { Catalog } from "@/api/queries";
import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/ui/input";
import { filterVersions } from "@/features/catalog/filters";
import {
  FK_LEGACY_VERSION,
  newestPaperRelease,
  type FkChoice,
  type FkCombat,
  type ServerForm,
} from "@/features/servers/create/form";
import { VersionCheck } from "@/features/servers/create/VersionStep";
import { FK_COMBAT_LABELS } from "@/lib/labels";
import { cn } from "@/lib/utils";

const COMBAT_TEXT: Record<FkCombat, string> = {
  modern: "Une version récente de Paper, avec le combat actuel (temps de recharge des attaques).",
  modern_old_combat:
    "Une version récente de Paper avec OldCombatMechanics : tout le monde a le combat 1.8, sans temps de recharge.",
  legacy: `Minecraft ${FK_LEGACY_VERSION} avec Paper et Java 8 : le combat d'origine, comme sur les FK d'avant.`,
};

const COMBATS: readonly FkCombat[] = ["modern", "modern_old_combat", "legacy"];

interface FkVersionStepProps {
  catalog: Catalog;
  form: ServerForm;
  fk: FkChoice;
  onChange: (changes: Partial<ServerForm>) => void;
}

/** Fallen Kingdom: the combat first; the software is always Paper. */
export function FkVersionStep({ catalog, form, fk, onChange }: FkVersionStepProps) {
  const selectId = useId();
  const versions = filterVersions(catalog.versions, {
    channel: "release",
    historical: false,
    paperOnly: true,
    search: "",
  }).filter((version) => version.id !== FK_LEGACY_VERSION);

  const choose = (combat: FkCombat) => {
    if (combat === "legacy") {
      onChange({ fk: { ...fk, combat, map: fk.map === "oldschool" ? "" : fk.map }, minecraftVersion: FK_LEGACY_VERSION });
    } else if (fk.combat === "legacy") {
      onChange({ fk: { ...fk, combat }, minecraftVersion: newestPaperRelease(catalog) ?? form.minecraftVersion });
    } else {
      onChange({ fk: { ...fk, combat } });
    }
  };

  return (
    <div className="space-y-6">
      <fieldset className="space-y-3">
        <legend className="text-sm font-medium">Combat</legend>
        <div className="grid gap-3 sm:grid-cols-3">
          {COMBATS.map((combat) => (
            <label
              key={combat}
              className={cn(
                "flex cursor-pointer items-start gap-3 rounded-lg border p-3 transition-colors has-[:focus-visible]:ring-[3px] has-[:focus-visible]:ring-ring",
                fk.combat === combat ? "border-primary bg-primary/10" : "hover:bg-accent/40",
              )}
            >
              <input
                type="radio"
                name="combat"
                value={combat}
                className="mt-1.5 accent-primary"
                checked={fk.combat === combat}
                onChange={() => {
                  choose(combat);
                }}
              />
              <span className="space-y-1">
                <span className="block font-medium">{FK_COMBAT_LABELS[combat]}</span>
                <span className="block text-sm text-muted-foreground">{COMBAT_TEXT[combat]}</span>
              </span>
            </label>
          ))}
        </div>
      </fieldset>

      {fk.combat !== "legacy" && (
        <fieldset className="space-y-2">
          <legend className="text-sm font-medium">Version de Minecraft</legend>
          <Label htmlFor={selectId} className="sr-only">
            Version
          </Label>
          <NativeSelect
            id={selectId}
            value={form.minecraftVersion}
            onChange={(event) => {
              const version = event.target.value;
              onChange({ minecraftVersion: version, fk: fk.map === "oldschool" && !supportsOldschool(version) ? { ...fk, map: "" } : fk });
            }}
            className="max-w-xs"
          >
            {versions.map((version) => (
              <option key={version.id} value={version.id}>
                {version.id}
              </option>
            ))}
          </NativeSelect>
          <p className="text-xs text-muted-foreground">
            Seules les versions pour lesquelles Paper publie une version stable sont proposées.
          </p>
        </fieldset>
      )}

      <p className="text-sm text-muted-foreground">
        Logiciel : <span className="font-medium text-foreground">Paper</span>, avec le plugin FallenKingdom
        {fk.combat === "modern_old_combat" ? " et OldCombatMechanics" : ""}, téléchargés et vérifiés à
        l'installation.
      </p>

      <VersionCheck form={form} />
    </div>
  );
}
