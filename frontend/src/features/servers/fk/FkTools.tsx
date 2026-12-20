import { Box, Copy, ListOrdered, Megaphone, Wrench } from "lucide-react";
import { useState } from "react";

import { useFkTool, type FkTool, type FkView, type ServerItem } from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Notice } from "@/components/states/Notice";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, NativeSelect } from "@/components/ui/input";

import { TIMELINE } from "./fkLabels";

interface Props {
  view: FkView;
  server: ServerItem;
  dirty: boolean;
  underway: boolean;
}

export function FkTools({ server, view, dirty, underway }: Props) {
  const action = useFkTool(server.id);
  const [text, setText] = useState("");
  const [line, setLine] = useState(1);
  const [color, setColor] = useState("f");
  const [block, setBlock] = useState("");
  const [prefix, setPrefix] = useState("!");
  const reason = server.status !== "running" ? "Démarrez le serveur."
    : dirty ? "Enregistrez vos équipes avant d’envoyer un lien."
    : !view.game_master ? "Choisissez votre pseudo de maître du jeu dans Équipes." : "";
  const send = (tool: FkTool, value = "") => {
    action.mutate({ tool, value, line, color });
  };
  const valid = /^[A-Za-zÀ-ÖØ-öø-ÿ0-9 _.,!?+:()%'’-]{1,40}$/u.test(text.trim());
  const canBlock = /^[a-z_]{1,40}$/u.test(block);
  return (
    <div className="space-y-3">
      <FkAnnouncement view={view} />
      <Notice>{reason || `Chaque bouton envoie un lien privé à ${view.game_master ?? ""}. Cliquez dessus dans le chat en tant qu’opérateur pour exécuter l’action.`}</Notice>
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
            <div className="rounded-lg border bg-background p-3">
              <p className="mb-2 text-xs text-muted-foreground">Aperçu de l’ATH · exemple</p>
              <div className="space-y-1 border-l-2 border-amber-400 pl-3 font-mono text-xs">
                <p className="text-sm font-bold"><span className="text-amber-300">FALLEN</span> KINGDOM</p>
                <p>Jour 2 · 08h32</p><p>Équipe Rouge</p>
                <p><span className="text-emerald-300">3 élim.</span> / <span className="text-red-300">1 mort</span></p>
                <p>Base 142 m ↗</p>
                <p className="text-amber-300">PvP · Assauts</p><p className="text-fuchsia-300">Nether · End</p>
              </div>
              <p className="my-3 text-xs text-muted-foreground">Ouvrez l’éditeur en jeu, puis cliquez dans l’ordre sur les neuf liens privés du modèle. Le plugin actualise les valeurs.</p>
              <Button size="sm" onClick={() => { send("hud"); }}>Recevoir le modèle d’ATH</Button>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button size="sm" variant="outline" onClick={() => { send("score"); }}>Ouvrir l’éditeur</Button>
              <Button size="sm" variant="outline" onClick={() => { send("leave"); }}>Quitter</Button>
            </div>
            <label className="block space-y-1">Texte du titre ou de la ligne
              <Input value={text} placeholder="Ex. Les royaumes" maxLength={40} onChange={(e) => { setText(e.target.value); }} />
            </label>
            {!!text && !valid && <p className="text-xs text-warning">Utilisez des lettres, des chiffres et une ponctuation simple.</p>}
            <div className="grid gap-2 @min-[22rem]/fk:grid-cols-2">
              <label>Couleur
                <NativeSelect className="w-full" value={color} onChange={(e) => { setColor(e.target.value); }}>
                  {Object.entries({ f:"Blanc", e:"Jaune", "6":"Or", a:"Vert", b:"Cyan", c:"Rouge", d:"Rose", "9":"Bleu" }).map(([id,label]) => <option key={id} value={id}>{label}</option>)}
                </NativeSelect>
              </label>
              <label>Numéro de ligne
                <NativeSelect className="w-full" value={String(line)} onChange={(e) => { setLine(Number(e.target.value)); }}>
                  {Array.from({ length: 15 },(_,i) => i+1).map((n) => <option key={n}>{n}</option>)}
                </NativeSelect>
              </label>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button size="sm" disabled={!valid} onClick={() => { send("title", text.trim()); }}>Changer le titre</Button>
              <Button size="sm" disabled={!valid} onClick={() => { send("line", text.trim()); }}>Ligne {line}</Button>
              <Button size="sm" variant="outline" onClick={() => { send("undo"); }}>Annuler la dernière édition</Button>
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
      {action.isError && <ErrorState title="Lien non envoyé" error={action.error} />}
      {action.isSuccess && <Notice tone="success">Lien envoyé au maître du jeu. Validez-le dans le chat et vérifiez la réponse du plugin.</Notice>}
    </div>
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
