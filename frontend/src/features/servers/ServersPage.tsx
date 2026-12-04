import { Server } from "lucide-react";

import { EmptyState } from "@/components/states/EmptyState";

export function ServersPage() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Serveurs</h1>
        <p className="text-sm text-muted-foreground">Vos serveurs Minecraft locaux.</p>
      </div>
      <EmptyState icon={Server} title="Aucun serveur">
        La création et la gestion des serveurs arrivent dans une prochaine étape de MineControl.
      </EmptyState>
    </div>
  );
}
