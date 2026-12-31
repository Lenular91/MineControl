import type { ServerItem, VitalsChecks } from "@/api/queries";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { softwareLabel } from "@/lib/labels";

/** Every version that counts when something goes wrong. */
export function InstalledCard({ server, checks }: { server: ServerItem; checks: VitalsChecks }) {
  const build = checks.loader_version ?? (checks.software_build === null ? null : `build ${String(checks.software_build)}`);
  const rows: [string, string][] = [
    ["Minecraft", checks.minecraft_version],
    ...(build ? [[softwareLabel(server), build] as [string, string]] : []),
    ["Java", checks.java_version ?? `${String(checks.java_major)} (non installé)`],
    ...(checks.minigames_revision === null ? [] : [["Mini-jeux", `version ${String(checks.minigames_revision)}`] as [string, string]]),
    ["MineControl", checks.minecontrol_version],
  ];
  return (
    <Card className="gap-4 py-5">
      <CardHeader className="px-5"><CardTitle><h3>Versions installées</h3></CardTitle></CardHeader>
      <CardContent className="space-y-4 px-5 text-sm">
        <dl className="space-y-1.5">
          {rows.map(([label, value]) => (
            <div key={label} className="flex justify-between gap-3">
              <dt className="text-muted-foreground">{label}</dt>
              <dd className="text-right font-medium wrap-anywhere">{value}</dd>
            </div>
          ))}
        </dl>
        {checks.plugins.length > 0 && (
          <div className="border-t pt-3">
            <h4 className="pb-2 font-medium">{checks.plugins.length} {["fabric", "neoforge", "forge"].includes(checks.software) ? "mods" : "plugins"}</h4>
            <ul className="space-y-1.5">
              {checks.plugins.map((plugin) => (
                <li key={plugin.file_name} className="flex justify-between gap-3">
                  <span className="min-w-0 text-muted-foreground wrap-anywhere">
                    {plugin.name ?? plugin.file_name}{!plugin.enabled && " (désactivé)"}
                  </span>
                  <span className="text-right font-medium wrap-anywhere">{plugin.version ?? "version inconnue"}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
