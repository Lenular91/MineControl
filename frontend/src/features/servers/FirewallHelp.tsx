import { Check, Copy, Network } from "lucide-react";
import { useState } from "react";

import { useOsName, type ServerItem } from "@/api/queries";
import { Button } from "@/components/ui/button";

/** Rule name: quotes would end the argument, so they are left out. */
function ruleName(server: ServerItem): string {
  return `MineControl - ${server.name.replaceAll('"', "")}`;
}

function allowCommand(server: ServerItem): string {
  return `netsh advfirewall firewall add rule name="${ruleName(server)}" dir=in action=allow protocol=TCP localport=${String(server.port)} profile=private`;
}

function removeCommand(server: ServerItem): string {
  return `netsh advfirewall firewall delete rule name="${ruleName(server)}"`;
}

function CommandLine({ label, command }: { label: string; command: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <div className="space-y-1">
      <p className="text-xs text-muted-foreground">{label}</p>
      <div className="flex items-start gap-2 rounded-md border bg-background/60 p-2">
        <code className="min-w-0 flex-1 font-mono text-xs break-all">{command}</code>
        <Button
          type="button"
          variant="ghost"
          size="icon-xs"
          aria-label={copied ? "Copié" : `Copier : ${label}`}
          onClick={() => {
            void navigator.clipboard.writeText(command).then(() => {
              setCopied(true);
            });
          }}
        >
          {copied ? <Check className="text-success" /> : <Copy />}
        </Button>
      </div>
    </div>
  );
}

/**
 * Explains the Windows prompt and gives the commands to run as an administrator;
 * the friends card can also add the rule, after Windows asks the user (ADR 0032).
 */
export function FirewallHelp({ servers }: { servers: readonly ServerItem[] }) {
  // The commands only exist on Windows (ADR 0065).
  if (useOsName() !== "Windows") return null;
  return (
    <details className="group rounded-xl border bg-card px-5 py-4 text-sm">
      <summary className="flex cursor-pointer list-none items-center gap-2 font-medium [&::-webkit-details-marker]:hidden">
        <Network className="size-4 text-primary" aria-hidden />
        Jouer depuis un autre appareil : le pare-feu Windows
        <span className="ml-auto text-xs text-muted-foreground group-open:hidden">Afficher</span>
      </summary>
      <div className="mt-4 space-y-4 text-muted-foreground">
        <p>
          Au premier démarrage d'un serveur, Windows peut demander d'autoriser <strong>« OpenJDK Platform
          binary »</strong> (Java) sur le réseau. MineControl ne modifie le pare-feu que si vous le lui demandez
          (bouton de la carte « Jouer avec des amis », après la confirmation de Windows).
        </p>
        <ul className="list-disc space-y-1 pl-5">
          <li>
            <strong className="text-foreground">Jouer seulement sur ce PC</strong> : vous pouvez refuser. Connectez-vous
            dans Minecraft à <code className="font-mono">localhost:port</code>.
          </li>
          <li>
            <strong className="text-foreground">Jouer en réseau local</strong> : autorisez uniquement les{" "}
            <strong>réseaux privés</strong>, jamais les réseaux publics.
          </li>
          <li>
            <strong className="text-foreground">Jouer par Internet</strong> demande en plus d'ouvrir le port sur votre
            box : cochez « Ouvrir sur Internet » dans la page du serveur, et protégez-le par une liste blanche.
          </li>
        </ul>
        {servers.length > 0 && (
          <div className="space-y-3">
            <p>
              Si la fenêtre n'est pas apparue ou a été refusée, ces commandes, à lancer dans un terminal{" "}
              <strong>administrateur</strong>, autorisent le port d'un serveur sur les réseaux privés, ou retirent
              cette autorisation :
            </p>
            {servers.map((server) => (
              <div key={server.id} className="space-y-2">
                <p className="font-medium text-foreground">
                  {server.name} <span className="text-muted-foreground">· port {server.port}</span>
                </p>
                <CommandLine label={`Autoriser ${server.name}`} command={allowCommand(server)} />
                <CommandLine label={`Retirer l'autorisation de ${server.name}`} command={removeCommand(server)} />
              </div>
            ))}
          </div>
        )}
      </div>
    </details>
  );
}
