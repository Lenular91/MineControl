import { Server } from "lucide-react";
import { Link } from "react-router";

import { errorMessage } from "@/api/client";
import { useServers } from "@/api/queries";
import {
  ResourceCard,
  ResourceCardSkeleton,
} from "@/features/dashboard/ResourceCard";

export function ServersCard() {
  const servers = useServers();

  if (servers.isPending) return <ResourceCardSkeleton />;
  if (!servers.data) {
    return (
      <ResourceCard
        title="Serveurs"
        icon={Server}
        value="Indisponible"
        detail={errorMessage(servers.error)}
      />
    );
  }
  const { total, running } = servers.data;
  const summary =
    total === 0
      ? "Aucun serveur configuré"
      : `${String(running)} en cours d'exécution sur ${String(total)}`;
  return (
    <ResourceCard
      title="Serveurs"
      icon={Server}
      value={String(total)}
      detail={
        <>
          {summary} ·{" "}
          <Link
            to="/servers"
            className="text-primary underline-offset-4 hover:underline"
          >
            Voir les serveurs
          </Link>
        </>
      }
    />
  );
}
