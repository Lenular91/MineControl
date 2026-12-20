import { Crosshair, Gift, Megaphone, Plus, Send, Trash2 } from "lucide-react";
import { useState } from "react";

import type { FkView, ServerItem } from "@/api/queries";
import {
  useFkAutomatic, useFkChat, useFkPrize, useFkSpot, type FkMessage, type FkPrize,
} from "@/api/queries/fallenKingdom";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, NativeSelect } from "@/components/ui/input";
import { COLOR_LABELS, TIMELINE } from "./fkLabels";

type Stack = FkPrize["rewards"][number];
const items: Record<Stack["item"], string> = {
  diamond: "Diamant", golden_apple: "Pomme dorée", ender_pearl: "Perle de l’Ender",
  iron_ingot: "Lingot de fer", arrow: "Flèche", obsidian: "Obsidienne", cooked_beef: "Steak",
  experience_bottle: "Fiole d’expérience", emerald: "Émeraude", gold_ingot: "Lingot d’or", tnt: "TNT",
};
const tones = { gold: "Or", aqua: "Aqua", red: "Rouge" };
const colors = { gold: "text-amber-300", aqua: "text-cyan-300", red: "text-red-300" };
const validText = (text: string) => /^[a-zA-ZÀ-ÖØ-öø-ÿ0-9 _.,!?%():+'’-]{1,180}$/u.test(text.trim());
interface Props { server: ServerItem; view: FkView; dirty: boolean }

export function FkEvents({ server, view, dirty }: Props) {
  const post = useFkChat(server.id);
  const automatic = useFkAutomatic(server.id);
  const [text, setText] = useState("");
  const [tone, setTone] = useState<FkMessage["tone"]>("gold");
  const calendar = TIMELINE.some(({ rule }) => rule in view.rules);
  const offline = server.status !== "running";
  return (
    <div className="space-y-3">
      <Card>
        <CardHeader><CardTitle className="flex items-center gap-2"><Megaphone className="size-4 text-primary" />Annonces en jeu</CardTitle></CardHeader>
        <CardContent className="space-y-3 text-sm">
          <div className="flex flex-wrap gap-2">
            <Input placeholder="Message à tous les joueurs…" aria-label="Annonce à tous" maxLength={180} value={text}
              className="min-w-0 flex-1 basis-60" onChange={(e) => { setText(e.target.value); post.reset(); }} disabled={post.isPending} />
            <NativeSelect className="w-24" aria-label="Couleur du préfixe" value={tone}
              onChange={(e) => { setTone(e.target.value as FkMessage["tone"]); }}>
              {Object.entries(tones).map(([id, label]) => <option key={id} value={id}>{label}</option>)}
            </NativeSelect>
            <Button size="sm" disabled={offline || post.isPending || !validText(text)}
              onClick={() => { post.mutate({ text: text.trim(), tone }, { onSuccess: () => { setText(""); } }); }}>
              <Send />Envoyer l’annonce
            </Button>
          </div>
          {text && <p className="rounded-lg bg-black/70 p-3 font-mono text-white"><strong className={colors[tone]}>[FK]</strong> {text}</p>}
          {text && !validText(text) && <p className="text-warning">Utilisez du texte simple avec une ponctuation courante.</p>}
          {post.isSuccess && <p role="status" className="text-primary">Annonce envoyée à la console.</p>}
          {post.error && <ErrorState title="Annonce non envoyée" error={post.error} />}
          <div className="border-t pt-3">
            <label className="flex items-center gap-2 font-medium">
              <input type="checkbox" className="size-4 accent-primary" checked={automatic.isPending ? automatic.variables : view.automatic} aria-busy={automatic.isPending} disabled={offline || dirty || automatic.isPending || (!calendar && !view.automatic)}
                onChange={(e) => { automatic.mutate(e.target.checked); }} />
              Annoncer les étapes du calendrier
            </label>
            <p className="mt-1 text-xs text-muted-foreground">PvP, assauts, Nether et End selon les règles enregistrées et le jour observé. La sauvegarde du plugin peut retarder l’annonce. À réactiver après chaque démarrage du serveur.</p>
          </div>
          {!calendar && <p className="text-xs text-warning">Dans Règles, choisissez un modèle ou définissez les jours à annoncer.</p>}
          {automatic.error && <ErrorState title="Calendrier non modifié" error={automatic.error} />}
          {offline && <p className="text-xs text-warning">Démarrez le serveur pour diffuser des annonces.</p>}
        </CardContent>
      </Card>
      <Card>
        <CardHeader><CardTitle className="flex items-center gap-2"><Gift className="size-4 text-primary" />Coffre de ravitaillement</CardTitle></CardHeader>
        <CardContent className="space-y-4 text-sm">
          {view.can_drop ? <PrizeEditor view={view} server={server} dirty={dirty} />
            : <p>Les coffres temporisés nécessitent Minecraft Java 1.20.5 ou plus récent.</p>}
        </CardContent>
      </Card>
    </div>
  );
}

function clock(value: number) {
  return `${String(Math.floor(value / 60))}:${String(value % 60).padStart(2, "0")}`;
}

const stages = {
  scheduled: "Coffre programmé",
  locating: "En attente d’un emplacement libre et chargé",
  checking: "Vérification de la zone avant ouverture",
  locked: "Aperçu en place · butin verrouillé",
  sent: "Commande de pose envoyée. Vérifiez le coffre en jeu.",
  failed: "Événement interrompu. Vérifiez la zone et la console avant de réessayer.",
  cancelled: "Événement annulé",
};

function PrizeEditor({ view, server, dirty }: Props) {
  const spot = useFkSpot(server.id);
  const prize = useFkPrize(server.id);
  const [x, setX] = useState(String(view.arena?.x ?? 0));
  const [z, setZ] = useState(String(view.arena?.z ?? 0));
  const [y, setY] = useState("");
  const [message, setMessage] = useState("Attention, un coffre de ravitaillement arrive !");
  const [timing, setTiming] = useState({ reveal: "2", spawn: "3", cooldown: "60" });
  const [rewards, setRewards] = useState<Stack[]>([{ item: "diamond", count: 3 }, { item: "golden_apple", count: 1 }]);
  const current = view.prize;
  const running = server.status === "running" && view.live.phase === "started" && !view.live.pending;
  const choose = (px: number, pz: number) => { setX(String(px)); setZ(String(pz)); setY(""); };
  if (current && ["scheduled", "locating", "locked", "checking"].includes(current.phase)) {
    return (
      <div className="space-y-3 rounded-xl border border-primary/40 bg-primary/5 p-4">
        <p className="font-semibold text-primary">{stages[current.phase]}</p>
        <p>X {current.x} · Y {current.y ?? "surface"} · Z {current.z}</p>
        <div className="grid gap-3 @min-[28rem]/fk:grid-cols-3">
          {[
            ["Coordonnées", current.revealed ? "Révélées" : clock(current.until_reveal)],
            ["Apparition", current.phase === "scheduled" ? clock(current.until_spawn) : current.phase !== "locating" ? "Confirmée" : "En attente"],
            ["Ouverture", current.phase === "checking" ? "Vérification" : current.phase === "locked" ? clock(current.until_open) : "Après apparition"],
          ].map(([label, value]) => <div key={label} className="rounded-lg border bg-background p-3">
            <p className="text-xs text-muted-foreground">{label}</p><p className="mt-1 font-semibold tabular-nums">{value}</p>
          </div>)}
        </div>
        {!running && <p className="text-warning">Minuterie suspendue jusqu’à la reprise confirmée.</p>}
        {(current.phase === "locating" || current.phase === "checking") && <p>Approchez-vous du point pour charger la zone. La pose exige de l’air au-dessus du sol.</p>}
        <Button size="sm" variant="outline" disabled={prize.isPending} onClick={() => { prize.mutate(null); }}>Annuler le coffre</Button>
        {prize.error && <ErrorState title="Annulation impossible" error={prize.error} />}
      </div>
    );
  }
  const spawn = Number(timing.spawn) * 60;
  const reveal = Number(timing.reveal) * 60;
  const cooldown = Number(timing.cooldown);
  const px = Number(x), pz = Number(z);
  const side = view.border_side;
  const cx = view.arena?.x ?? 0, cz = view.arena?.z ?? 0;
  const inside = Math.max(Math.abs(px - cx), Math.abs(pz - cz)) + 2 < side / 2 &&
    view.teams.every((t) => Math.max(Math.abs(t.x - px), Math.abs(t.z - pz)) > t.radius + 5);
  const reason = dirty || view.requested_map ? "Terminez la configuration et enregistrez vos changements."
    : view.teams.length < 2 ? "Prévoyez au moins deux bases."
    : !x || !z || ![px, pz, Number(y)].every(Number.isInteger) || Number(y) < -63 || Number(y) > 318 || !inside
      ? "Choisissez un point dans la bordure, à plus de cinq blocs des bases, avec Y entre -63 et 318 ou vide."
    : !Object.values(timing).every((v) => v && Number.isInteger(Number(v))) || Math.min(reveal, spawn) < 0 ||
      Math.max(reveal, spawn) > 7200 || cooldown < 5 || cooldown > 1800 || reveal > spawn + cooldown
      ? "Délais de 0 à 120 minutes, verrou de 5 à 1 800 secondes. Révélez les coordonnées avant l’ouverture."
    : !validText(message) ? "Utilisez du texte simple pour l’annonce du coffre."
    : rewards.some((r) => !Number.isInteger(r.count) || r.count < 1 || r.count > limit(r.item)) ? "Vérifiez les quantités du coffre."
    : !running ? "Attendez que la partie soit en cours pour programmer le coffre." : "";
  return (
    <>
      {current && <p role="status" className="rounded-lg border p-3">{stages[current.phase]}</p>}
      <fieldset className="min-w-0 space-y-4" disabled={prize.isPending}>
        <label className="block space-y-1">Annonce de départ
          <Input value={message} maxLength={180} onChange={(e) => { setMessage(e.target.value); }} />
        </label>
        <div className="grid gap-3 @min-[30rem]/fk:grid-cols-3">
          {([["reveal", "Coordonnées dans (min)"], ["spawn", "Apparition dans (min)"], ["cooldown", "Verrou après apparition (s)"]] as const)
            .map(([key,label]) => <label key={key} className="space-y-1 text-xs">{label}
              <Input type="number" min={key === "cooldown" ? 5 : 0} max={key === "cooldown" ? 1800 : 120}
                value={timing[key]} onChange={(e) => { setTiming({ ...timing, [key]: e.target.value }); }} />
            </label>)}
        </div>
        <div className="grid items-center gap-4 border-y py-4 @min-[36rem]/fk:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
          <button type="button" className="mx-auto aspect-square w-full max-w-60 cursor-crosshair overflow-hidden rounded-xl border bg-background text-primary"
            aria-label="Placer le coffre sur le plan" onClick={(e) => {
              if (!e.detail) return;
              const box = e.currentTarget.getBoundingClientRect();
              choose(cx + Math.round(((e.clientX - box.left) / box.width - 0.5) * side),
                cz + Math.round(((e.clientY - box.top) / box.height - 0.5) * side));
            }}>
            <svg viewBox="0 0 240 240" aria-hidden className="size-full">
              {Array.from({ length: 11 }, (_, i) => (i + 1) * 20).map((v) =>
                <path key={v} d={`M0 ${String(v)}H240 M${String(v)} 0V240`} stroke="currentColor" opacity={v === 120 ? 0.5 : 0.12} />)}
              <text x="120" y="13" fill="currentColor" fontSize="11" textAnchor="middle">N</text>
              {view.teams.map((team, i) => {
                const bx = 120 + 240 * (team.x - cx) / side, bz = 120 + 240 * (team.z - cz) / side;
                const r = 240 * (team.radius + 5) / side;
                const color = COLOR_LABELS[team.color]?.swatch ?? "currentColor";
                return <g key={team.name}>
                  <path d={`M${String(bx)} ${String(bz)}L${String(120 + 240 * (px-cx)/side)} ${String(120 + 240 * (pz-cz)/side)}`} stroke={color} opacity=".6" strokeDasharray="3 4" />
                  <rect x={bx-r} y={bz-r} width={2*r} height={2*r} fill={color} fillOpacity=".25" stroke={color} />
                  <text x={bx} y={bz+4} fill="var(--foreground)" textAnchor="middle" fontSize="11">{i+1}</text>
                </g>;
              })}
              <Gift x={110 + 240 * (px-cx)/side} y={110 + 240 * (pz-cz)/side} width="20" height="20" className="text-amber-300" />
            </svg>
          </button>
          <div className="space-y-3">
            <p className="font-medium">Point de rendez-vous · {view.world}</p>
            <p className="text-xs text-muted-foreground">Cliquez sur le plan ou saisissez les coordonnées. Laissez Y vide pour viser la surface. Vérifiez les obstacles et le chargement de la zone en jeu.</p>
            <div className="grid grid-cols-3 gap-2">
              {([["X", x, setX], ["Z", z, setZ], ["Y", y, setY]] as const).map(([label,value,set]) =>
                <label key={label} className="text-xs">{label}
                  <Input type="number" aria-label={`${label} du coffre`} placeholder={label === "Y" ? "Auto" : ""} value={value}
                    onChange={(e) => { set(e.target.value); }} />
                </label>)}
            </div>
            <Button size="sm" variant="outline" disabled={spot.isPending || dirty || Boolean(view.requested_map) || view.teams.length < 2}
              onClick={() => { spot.mutate(undefined, { onSuccess: (point) => { choose(point.x, point.z); } }); }}>
              <Crosshair />Point équitable
            </Button>
            {px === spot.data?.x && pz === spot.data.z && <p className="text-xs text-primary">De {spot.data.nearest} à {spot.data.farthest} blocs des centres à vol d’oiseau, sans le relief.</p>}
            {spot.error && <ErrorState title="Point indisponible" error={spot.error} />}
          </div>
        </div>
        <Loot rewards={rewards} setRewards={setRewards} />
        <p className="text-xs text-muted-foreground">L’annonce part tout de suite avec les délais. Une image de coffre précède le vrai coffre, créé avec le butin après le verrou. La pause suspend les délais. L’arrêt du serveur annule l’événement.</p>
        {reason && <p className="text-xs text-warning">{reason}</p>}
        <Button size="sm" disabled={Boolean(reason) || spot.isPending}
          onClick={() => { prize.mutate({ world: view.world, x: px, z: pz, y: y ? Number(y) : null, rewards, spawn, cooldown, reveal, message: { text: message.trim(), tone: "gold" } }); }}>
          <Gift />Programmer et annoncer
        </Button>
      </fieldset>
      {prize.error && <ErrorState title="Programmation impossible" error={prize.error} />}
    </>
  );
}

function limit(item: Stack["item"]) {
  return item === "ender_pearl" ? 16 : 64;
}

function Loot({ rewards, setRewards }: { rewards: Stack[]; setRewards: (list: Stack[]) => void }) {
  const change = (index: number, stack: Stack) => { setRewards(rewards.map((r,i) => i === index ? stack : r)); };
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="font-medium">Butin · {rewards.length} / 9</p>
        <Button size="sm" variant="outline" disabled={rewards.length >= 9}
          onClick={() => { setRewards([...rewards, { item: "iron_ingot", count: 8 }]); }}><Plus />Ajouter un objet</Button>
      </div>
      <div className="grid gap-2 @min-[43rem]/fk:grid-cols-2">
        {rewards.map((reward, i) =>
          <div key={i} className="flex min-w-0 gap-2 rounded-lg border p-2">
            <NativeSelect className="min-w-0 flex-1" aria-label={`Objet ${String(i+1)}`} value={reward.item}
              onChange={(e) => {
                const item = e.target.value as Stack["item"];
                change(i, { item, count: Math.min(limit(item), reward.count) });
              }}>
              {Object.entries(items).map(([key,label]) => <option key={key} value={key}>{label}</option>)}
            </NativeSelect>
            <Input type="number" aria-label={`Quantité ${String(i+1)}`} className="w-16" min={1} max={limit(reward.item)}
              value={reward.count || ""} onChange={(e) => { change(i, { ...reward, count: Number(e.target.value) }); }} />
            <Button size="icon-sm" variant="ghost" aria-label={`Retirer l’objet ${String(i+1)}`} disabled={rewards.length === 1}
              onClick={() => { setRewards(rewards.filter((_, n) => n !== i)); }}><Trash2 /></Button>
          </div>)}
      </div>
    </div>
  );
}
