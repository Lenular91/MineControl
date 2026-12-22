import { Box, Copy, ListOrdered, Megaphone, Wrench } from "lucide-react";
import { useState } from "react";

import { useFkTool, type FkTool, type FkView, type ServerItem } from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Notice } from "@/components/states/Notice";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, NativeSelect } from "@/components/ui/input";

import { TIMELINE } from "./fkLabels";
import { oldNames } from "./fkWalls";

interface Props {
  view: FkView;
  server: ServerItem;
  dirty: boolean;
  underway: boolean;
}

export function FkTools({ server, view, dirty, underway }: Props) {
  const action = useFkTool(server.id);
  const [text, setText] = useState("");
  const [line, setLine] = useState(0);
  const [color, setColor] = useState("f");
  const [block, setBlock] = useState("");
  const [prefix, setPrefix] = useState("!");
  const reason = server.status !== "running" ? "Démarrez le serveur."
    : dirty ? "Enregistrez vos équipes avant d’envoyer un lien."
    : !view.game_master ? "Choisissez votre pseudo de maître du jeu dans Équipes." : "";
  const send = (tool: FkTool, value = "") => {
    action.mutate({ tool, value, line, color });
  };
  const lineLimit = oldNames(server.minecraft_version) ? 28 : 40;
  const board = ["hud", "reset", "title", "line"].includes(action.variables?.tool ?? "");
  const valid = /^[A-Za-zÀ-ÖØ-öø-ÿ0-9 _.,!?+:()%'’-]{1,40}$/u.test(text.trim());
  const canBlock = /^[a-z_]{1,40}$/u.test(block);
  return (
    <div className="space-y-3">
      <FkAnnouncement view={view} />
      <Notice>{reason || `Chaque bouton envoie un lien privé à ${view.game_master ?? ""}. Cliquez dessus dans le chat en tant qu’opérateur pour exécuter l’action. Le tableau des scores change directement, sans lien.`}</Notice>
      <fieldset disabled={Boolean(reason) || action.isPending} className="grid min-w-0 grid-cols-1 items-start gap-3 @min-[42rem]/fk:grid-cols-2">
        <Card>
          <CardHeader><CardTitle className="flex items-center gap-2"><Box aria-hidden className="size-4 text-primary" />Salles des coffres</CardTitle></CardHeader>
          <CardContent className="space-y-3 text-sm">
            <p className="text-muted-foreground">Le plugin peut détecter les coffres placés dans les bases. Ajustez la distance et le taux de capture dans Règles.</p>
            <Button size="sm" variant="outline" disabled={underway} onClick={() => { send("chests"); }}>Activer les salles</Button>
            <p className="text-muted-foreground">Variante avec cœur de base. Placez-vous dans la base avant de cliquer sur le lien de création du cristal.</p>
            <div className="flex flex-wrap gap-2">
              {view.teams.map((team) => (
                <Button key={team.name} size="sm" variant="outline" disabled={underway} className="h-auto min-h-8 whitespace-normal wrap-anywhere"
                  onClick={() => { send("crystal", team.name); }}>Cœur · {team.name}</Button>
              ))}
            </div>
            {underway && <p className="text-xs text-warning">Préparez les salles et l’inventaire avant le lancement.</p>}
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle className="flex items-center gap-2"><ListOrdered aria-hidden className="size-4 text-primary" />Tableau des scores</CardTitle></CardHeader>
          <CardContent className="space-y-3 text-sm">
            <FkBoardPreview />
            <p className="text-xs text-muted-foreground">
              Le modèle remplace tout le tableau du plugin, pour tous les joueurs. Il s’affiche une fois la partie lancée. Un joueur déjà connecté voit le nouveau titre à sa prochaine connexion.
            </p>
            <div className="flex flex-wrap gap-2">
              <Button size="sm" onClick={() => { send("hud"); }}>Appliquer le modèle</Button>
              <Button size="sm" variant="outline" onClick={() => { send("reset"); }}>Remettre le tableau du plugin</Button>
            </div>
            <label className="block space-y-1">Texte du titre ou de la ligne
              <Input value={text} placeholder="Ex. Les royaumes" maxLength={40} onChange={(e) => { setText(e.target.value); }} />
            </label>
            {!!text && !valid && <p className="text-xs text-warning">Utilisez des lettres, des chiffres et une ponctuation simple.</p>}
            <p className="text-xs text-muted-foreground">
              Le numéro d’une ligne est le chiffre rouge affiché à sa droite en jeu : 0 est tout en bas. Titre de 29 caractères au plus, ligne de {lineLimit}.
            </p>
            <div className="grid gap-2 @min-[22rem]/fk:grid-cols-2">
              <label>Couleur
                <NativeSelect className="w-full" value={color} onChange={(e) => { setColor(e.target.value); }}>
                  {Object.entries({ f:"Blanc", e:"Jaune", "6":"Or", a:"Vert", b:"Cyan", c:"Rouge", d:"Rose", "9":"Bleu" }).map(([id,label]) => <option key={id} value={id}>{label}</option>)}
                </NativeSelect>
              </label>
              <label>Numéro de ligne
                <NativeSelect className="w-full" value={String(line)} onChange={(e) => { setLine(Number(e.target.value)); }}>
                  {Array.from({ length: 15 }, (_, i) => i).map((n) => <option key={n}>{n}</option>)}
                </NativeSelect>
              </label>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button size="sm" disabled={!valid || text.trim().length > 29} onClick={() => { send("title", text.trim()); }}>Changer le titre</Button>
              <Button size="sm" disabled={!valid || text.trim().length > lineLimit} onClick={() => { send("line", text.trim()); }}>Changer la ligne {line}</Button>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="basis-full text-xs text-muted-foreground">Pour voir les numéros en jeu, ouvrez l’éditeur du plugin par un lien privé.</span>
              <Button size="sm" variant="outline" onClick={() => { send("score"); }}>Ouvrir l’éditeur</Button>
              <Button size="sm" variant="outline" onClick={() => { send("leave"); }}>Quitter l’éditeur</Button>
            </div>
          </CardContent>
        </Card>
        <Card className="@min-[42rem]/fk:col-span-2">
          <CardHeader><CardTitle className="flex items-center gap-2"><Wrench aria-hidden className="size-4 text-primary" />Matériel et discussion</CardTitle></CardHeader>
          <CardContent className="space-y-3 text-sm">
            <p className="text-muted-foreground">Pour le kit de départ, préparez votre inventaire en jeu avant de valider le lien.</p>
            <div className="flex flex-wrap gap-2">
              <Button size="sm" variant="outline" disabled={underway} onClick={() => { send("starter"); }}>Inventaire de départ</Button>
              <Button size="sm" variant="outline" onClick={() => { send("potions"); }}>Potions interdites</Button>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <Input aria-label="Identifiant du bloc" className="max-w-48" placeholder="Ex. torch" value={block} maxLength={40} onChange={(e) => { setBlock(e.target.value); }} />
              <Button size="sm" disabled={!canBlock} variant="outline" onClick={() => { send("allow",block); }}>Autoriser le bloc</Button>
              <Button size="sm" disabled={!canBlock} variant="outline" onClick={() => { send("deny",block); }}>Interdire le bloc</Button>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <NativeSelect aria-label="Préfixe de discussion" value={prefix} onChange={(e) => { setPrefix(e.target.value); }}>
                {["!", "#", "@", "$"].map((char) => <option key={char}>{char}</option>)}
              </NativeSelect>
              <Button size="sm" variant="outline" className="h-auto min-h-8 whitespace-normal" onClick={() => { send("prefix",prefix); }}>Préfixe du chat global</Button>
            </div>
          </CardContent>
        </Card>
      </fieldset>
      {action.isError && <ErrorState title={board ? "Tableau non modifié" : "Lien non envoyé"} error={action.error} />}
      {action.isSuccess && <Notice tone="success">
        {board ? "Tableau des scores envoyé au plugin." : "Lien envoyé au maître du jeu. Validez-le dans le chat et vérifiez la réponse du plugin."}
      </Notice>}
    </div>
  );
}

/** The model as players see it, with example values (the lines are in fk_commands.HUD). */
function FkBoardPreview() {
  const row = "flex gap-1.5";
  const yes = <span className="text-green-500">✔</span>;
  const no = <span className="text-red-500">✘</span>;
  return (
    <figure className="space-y-2">
      <figcaption className="text-xs text-muted-foreground">Aperçu, avec des valeurs d’exemple</figcaption>
      <div className="w-48 max-w-full rounded-sm bg-black/60 px-3 py-2 font-mono text-xs text-neutral-300">
        <p className="text-center font-bold text-amber-400">FALLEN KINGDOM</p>
        <p className="mt-3 text-yellow-200">Jour 2 <span className="text-neutral-500">-</span> <span className="text-white">08h32</span></p>
        <div className="mt-3">
          <p>Équipe : <span className="text-red-400">Rouge</span></p>
          <p>Kills : <span className="text-green-400">3</span></p>
          <p>Morts : <span className="text-red-400">1</span></p>
          <p>Base : <span className="text-white">142 ↗</span></p>
        </div>
        <div className="mt-3">
          <p className={row}>PvP {yes}</p>
          <p className={row}>Assauts {yes}</p>
          <p className={row}>Nether {no}</p>
          <p className={row}>End {no}</p>
        </div>
      </div>
    </figure>
  );
}

/** A local draft for the group. Never include an address or secret base coordinates. */
function FkAnnouncement({ view }: { view: FkView }) {
  const [copied, setCopied] = useState<string | null>(null);
  const days = TIMELINE.flatMap(({ rule, label }) => {
    const value = view.rules[rule];
    return typeof value === "number" ? [{ day: value, label }] : [];
  }).sort((a, b) => a.day - b.day);
  const duration = view.rules.dayDuration;
  const message = [
    "⚔ Fallen Kingdom",
    `${String(view.expected_players)} joueurs prévus · ${String(view.border_side)} × ${String(view.border_side)} blocs`,
    ...(typeof duration === "number" ? [`Durée d’un jour · ${String(duration)} min`] : []),
    ...days.map(({ day, label }) => `Jour ${String(day)} · ${label}`),
    ...view.teams.map(({ name, players }) => `${name} · ${players?.length ? players.join(", ") : "à compléter"}`),
  ].join("\n");
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(message);
      setCopied(message);
    } catch {
      setCopied("");
    }
  };
  return (
    <details className="space-y-3 rounded-xl border bg-card p-4 text-sm">
      <summary className="cursor-pointer font-medium">
        <Megaphone aria-hidden className="mr-2 inline size-4 text-primary" />
        Annonce pour les joueurs
      </summary>
      <p className="text-muted-foreground">Ce message reprend les réglages enregistrés. Copiez-le pour le partager avec vos amis.</p>
      <textarea aria-label="Annonce de la partie" readOnly value={message}
        className="block h-40 w-full resize-y rounded-md border bg-background p-3" onFocus={(event) => { event.target.select(); }} />
      <Button type="button" size="sm" variant="outline" onClick={() => { void copy(); }}>
        <Copy aria-hidden />Copier l’annonce
      </Button>
      <span role="status" className="ml-2 text-xs">
        {copied === message ? "Copiée" : copied === "" && "Sélectionnez le texte et copiez-le manuellement."}
      </span>
    </details>
  );
}
