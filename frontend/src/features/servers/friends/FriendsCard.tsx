import { Check, Copy, Loader2, ShieldCheck, Users } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";

import { ApiError } from "@/api/client";
import {
  useAllowFirewall,
  useFriends,
  useOsName,
  useRemoteSession,
  useSetFriends,
  type Friends,
  type ServerItem,
} from "@/api/queries";
import { ConfirmDialog } from "@/components/feedback/ConfirmDialog";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { usePreferences } from "@/features/preferences/preferences";
import { TAB_PARAM } from "@/features/servers/serverTabs";

/** What to do about each failure the box can give (ADR 0032). */
const HELP: Record<string, string> = {
  whitelist_required:
    "Après avoir activé la liste blanche, décochez puis recochez l’option pour rouvrir le port.",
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
  const { prefs } = usePreferences();
  const [copied, setCopied] = useState(false);
  return (
    <div className="flex items-center gap-2 rounded-md border bg-background/60 p-2">
      <code className="min-w-0 flex-1 font-mono text-sm break-all text-foreground">{prefs.hideAddress ? "Adresse masquée" : address}</code>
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
  if (friends.error_code === "upnp_close_failed") {
    return <p role="alert" className="text-destructive">{friends.error_message}</p>;
  }
  if (!friends.open_to_friends) {
    return <p>MineControl ne demande aucune ouverture de port.</p>;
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

/** The tools follow the active tab on phones. Bring the player controls back into view. */
function showSections() {
  document.getElementById("sections-serveur")?.scrollIntoView({ block: "nearest" });
}

/** Open the server to friends over the Internet: its port on the box, by UPnP (ADR 0032). */
export function FriendsCard({ server }: { server: ServerItem }) {
  const friends = useFriends(server);
  const setFriends = useSetFriends(server.id);
  const firewall = useAllowFirewall(server.id);
  const session = useRemoteSession();
  const windows = useOsName() === "Windows";
  // What the user just ticked, shown at once (a controlled box would flick back meanwhile).
  const [confirmPublic, setConfirmPublic] = useState(false);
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
            <label className="flex cursor-pointer flex-row-reverse items-start justify-between gap-3 rounded-lg border bg-background/50 p-3 text-foreground">
              <input
                type="checkbox"
                className="mt-0.5 size-4 shrink-0 cursor-pointer"
                checked={ticked ?? friends.data.open_to_friends}
                disabled={setFriends.isPending}
                onChange={(event) => {
                  const open = event.target.checked;
                  if (open && !friends.data.whitelist_enabled) {
                    setConfirmPublic(true);
                    return;
                  }
                  setTicked(open);
                  setFriends.mutate(open ? "friends" : "closed", {
                    onSettled: (_, error) => {
                      setTicked(null);
                      // The whitelist may have changed outside this tab. Never retry as public.
                      if (open && error instanceof ApiError && error.status === 409 && error.code === "whitelist_required") {
                        setFriends.reset();
                        setConfirmPublic(true);
                        void friends.refetch();
                      }
                    },
                  });
                }}
              />
              <span>
                <span className="font-medium">Ouvrir sur Internet</span>
                <span className="block text-xs text-muted-foreground">
                  Le port de la box s’ouvre par UPnP quand le serveur tourne.
                </span>
              </span>
            </label>
            {setFriends.isError && <ErrorState title="Réglage non enregistré" error={setFriends.error} />}
            <FriendsState server={server} friends={friends.data} />
            {friends.data.allow_public ? (
              <p className="text-warning">Accès public autorisé, même sans liste blanche. Fermez le port pour retirer cet accord.</p>
            ) : friends.data.whitelist_enabled ? (
              <p>Liste blanche activée. Seuls les comptes autorisés peuvent rejoindre la partie.</p>
            ) : (
              <p>
                Pour jouer entre amis, activez la{" "}
                <Link className="text-primary underline underline-offset-2" to={`?${TAB_PARAM}=joueurs`} onClick={showSections}>
                  liste blanche
                </Link>{" "}
                et ajoutez leurs pseudos avant d’ouvrir le port.
              </p>
            )}
            {friends.data.whitelist_enabled && friends.data.whitelist_empty === true && (
              <p role="status" className="text-warning">
                La liste blanche est vide. Ajoutez votre pseudo et ceux de vos amis dans{" "}
                <Link className="underline underline-offset-2" to={`?${TAB_PARAM}=joueurs`} onClick={showSections}>
                  Joueurs
                </Link>{" "}
                pour autoriser ces comptes à rejoindre le serveur.
              </p>
            )}
            {confirmPublic && (
              <ConfirmDialog
                title="Ouvrir sans liste blanche ?"
                confirmLabel="Autoriser l’accès public"
                pending={setFriends.isPending}
                onCancel={() => { setConfirmPublic(false); }}
                onConfirm={() => {
                  setFriends.mutate("public", { onSettled: () => { setConfirmPublic(false); } });
                }}
              >
                MineControl ne peut pas confirmer que la liste blanche est active. Des inconnus pourraient
                rejoindre le serveur. Cet accord reste valable aux prochains démarrages jusqu’à la fermeture du port.
              </ConfirmDialog>
            )}
            {friends.data.open_to_friends && local && windows && (
              <div className="space-y-2">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="h-auto min-h-8 max-w-full whitespace-normal"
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
