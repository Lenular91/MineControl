import { Check, Copy, Loader2, ShieldCheck, Users } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";

import {
  useAllowFirewall,
  useFriends,
  useLoadedServerProperties,
  useRemoteSession,
  useSetFriends,
  type Friends,
  type ServerItem,
} from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { TAB_PARAM } from "@/features/servers/serverTabs";

/** What to do about each failure the box can give (ADR 0032). */
const HELP: Record<string, string> = {
  upnp_not_found:
    "Activez l'UPnP dans l'interface de votre box (souvent dans Réseau ou NAT), puis redémarrez le serveur.",
  upnp_no_public_address:
    "Votre connexion n'a pas d'adresse publique (connexion partagée, 4G/5G) : vos amis ne peuvent pas vous rejoindre directement.",
  upnp_port_unavailable:
    "Les ports proches sont déjà utilisés sur la box : libérez-en un ou changez le port du serveur, puis redémarrez-le.",
  upnp_port_refused:
    "Chez Free, demandez une « IP fullstack » (gratuite) dans votre espace abonné, redémarrez la box, puis redémarrez le serveur. Ailleurs, vérifiez que l'UPnP de la box autorise ce port.",
  upnp_failed: "La box a refusé l'ouverture. Redémarrez le serveur pour réessayer.",
};

function CopyAddress({ address }: { address: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <div className="flex items-center gap-2 rounded-md border bg-background/60 p-2">
      <code className="min-w-0 flex-1 font-mono text-sm break-all text-foreground">{address}</code>
      <Button
        type="button"
        variant="ghost"
        size="sm"
        onClick={() => {
          void navigator.clipboard.writeText(address).then(() => {
            setCopied(true);
          });
        }}
      >
        {copied ? <Check className="text-success" /> : <Copy />}
        {copied ? "Copié" : "Copier"}
      </Button>
    </div>
  );
}

function FriendsState({ server, friends }: { server: ServerItem; friends: Friends }) {
  if (!friends.open_to_friends) {
    return <p>Fermé : seuls les appareils de votre réseau peuvent rejoindre ce serveur.</p>;
  }
  if (!server.running) {
    return <p>Serveur arrêté : l'adresse apparaîtra au démarrage.</p>;
  }
  switch (friends.state) {
    case "open":
      return (
        <div className="space-y-2">
          <p>
            <strong className="text-success">Ouvert</strong> : donnez cette adresse à vos amis (Multijoueur, puis
            Ajouter un serveur).
          </p>
          {friends.address && <CopyAddress address={friends.address} />}
        </div>
      );
    case "failed":
      return (
        <div className="space-y-1" role="alert">
          <p>
            <strong className="text-destructive">Impossible</strong>
            {friends.error_message ? ` : ${friends.error_message}` : ""}
          </p>
          {friends.error_code && HELP[friends.error_code] && <p>{HELP[friends.error_code]}</p>}
        </div>
      );
    case "opening":
      return (
        <p className="flex items-center gap-2">
          <Loader2 className="size-4 animate-spin" aria-hidden />
          Ouverture du port sur la box…
        </p>
      );
    default:
      return <p>Fermé.</p>;
  }
}

/** A whitelist keeps strangers out: suggested only if the properties are already loaded. */
function WhitelistHint({ serverId }: { serverId: string }) {
  const properties = useLoadedServerProperties(serverId);
  const whitelist = properties.data?.items.find((item) => item.key === "white-list");
  if (whitelist?.value !== "false") return null;
  return (
    <p>
      Conseil : activez la{" "}
      <Link className="text-primary underline underline-offset-2" to={`?${TAB_PARAM}=joueurs`}>
        liste blanche
      </Link>{" "}
      pour que seuls vos amis puissent entrer.
    </p>
  );
}

/** Open the server to friends over the Internet: its port on the box, by UPnP (ADR 0032). */
export function FriendsCard({ server }: { server: ServerItem }) {
  const friends = useFriends(server);
  const setFriends = useSetFriends(server.id);
  const firewall = useAllowFirewall(server.id);
  const session = useRemoteSession();
  // What the user just ticked, shown at once (a controlled box would flick back meanwhile).
  const [ticked, setTicked] = useState<boolean | null>(null);
  const local = session.data?.remote === false;

  return (
    <Card className="gap-4 py-5">
      <CardHeader className="px-5">
        <CardTitle className="flex items-center gap-2 text-base">
          <Users className="size-4 text-primary" aria-hidden />
          Jouer avec des amis
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-3 px-5 text-sm text-muted-foreground">
        {friends.isPending && <Skeleton className="h-16" />}
        {friends.isError && (
          <ErrorState title="État indisponible" error={friends.error} onRetry={() => void friends.refetch()} />
        )}
        {friends.data && (
          <>
            <label className="flex items-start gap-2 text-foreground">
              <input
                type="checkbox"
                className="mt-0.5 size-4 accent-primary"
                checked={ticked ?? friends.data.open_to_friends}
                disabled={setFriends.isPending}
                onChange={(event) => {
                  const open = event.target.checked;
                  setTicked(open);
                  setFriends.mutate(open, {
                    onSettled: () => {
                      setTicked(null);
                    },
                  });
                }}
              />
              <span>
                Ouvert aux amis
                <span className="block text-xs text-muted-foreground">
                  MineControl ouvre le port du serveur sur votre box (UPnP) tant qu'il tourne.
                </span>
              </span>
            </label>
            {setFriends.isError && <ErrorState title="Réglage non enregistré" error={setFriends.error} />}
            <FriendsState server={server} friends={friends.data} />
            {friends.data.open_to_friends && <WhitelistHint serverId={server.id} />}
            {friends.data.open_to_friends && local && (
              <div className="space-y-2">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={firewall.isPending}
                  onClick={() => {
                    firewall.mutate();
                  }}
                >
                  <ShieldCheck />
                  Autoriser dans le pare-feu Windows
                </Button>
                {firewall.isError && <ErrorState title="Pare-feu inchangé" error={firewall.error} />}
              </div>
            )}
          </>
        )}
      </CardContent>
    </Card>
  );
}
