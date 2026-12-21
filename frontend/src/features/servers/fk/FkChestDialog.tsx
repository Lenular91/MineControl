import { Eraser, Lock, LoaderCircle, MapPin, RefreshCw, Save, X } from "lucide-react";
import { Dialog } from "radix-ui";
import { useEffect, useMemo, useRef, useState } from "react";

import {
  fkItemIcon, useFkChestOpen, useFkChestSave, useFkChestTp, useFkItems,
  type FkChest, type FkChestSlot, type FkItem, type FkView, type ServerItem,
} from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";

type Slot = FkChestSlot | null;
type Category = FkItem["category"];

const CATEGORIES: [Category | "tout", string][] = [
  ["tout", "Tout"], ["construction", "Construction"], ["outils", "Outils"], ["combat", "Combat"],
  ["nourriture", "Nourriture"], ["ressources", "Ressources"], ["redstone", "Redstone"], ["divers", "Divers"],
];
const MAX_AMOUNT = 99;

interface Props { server: ServerItem; view: FkView; chest: FkChest; onClose: () => void }

/** A lock chest's 27 slots as the game shows them, filled from a creative-like picker. */
export function FkChestDialog({ server, view, chest, onClose }: Props) {
  const version = server.minecraft_version;
  const open = useFkChestOpen(server.id, chest.key);
  const save = useFkChestSave(server.id, chest.key);
  const tp = useFkChestTp(server.id, chest.key);
  const items = useFkItems(version);
  const [loaded, setLoaded] = useState<{ token: string; slots: Slot[] } | null>(null);
  const [slots, setSlots] = useState<Slot[]>([]);
  const [selected, setSelected] = useState<number | null>(null);
  const [amount, setAmount] = useState("1");
  const catalog = useMemo(() => new Map((items.data ?? []).map(item => [item.id, item])), [items.data]);
  const { mutate: read } = open;

  // Read once on opening, also under StrictMode's double effects: the server
  // answers one chest request at a time.
  const started = useRef(false);
  useEffect(() => {
    if (started.current) return;
    started.current = true;
    read(undefined, { onSuccess: (content) => { setLoaded(content); setSlots(content.slots); } });
  }, [read]);

  const reload = () => {
    save.reset();
    open.mutate(undefined, { onSuccess: (content) => { setLoaded(content); setSlots(content.slots); } });
  };
  const changed = loaded !== null && JSON.stringify(slots) !== JSON.stringify(loaded.slots);
  const busy = open.isPending || save.isPending;
  const name = (id: string) => catalog.get(id)?.name ?? id;

  function place(item: string, index?: number) {
    const target = index ?? selected ?? slots.findIndex(slot => slot === null);
    if (busy || target < 0 || slots[target]?.protected) return;
    const stack = Math.min(MAX_AMOUNT, catalog.get(item)?.stack ?? 64);
    const count = Math.max(1, Math.min(stack, Math.trunc(Number(amount)) || 1));
    setSlots(current => current.map((slot, i) => i === target ? { item, amount: count, protected: false } : slot));
    setSelected(target);
    save.reset();
  }

  function clear(index: number) {
    if (busy || slots[index]?.protected) return;
    setSlots(current => current.map((slot, i) => i === index ? null : slot));
    save.reset();
  }

  return (
    <Dialog.Root open onOpenChange={(next) => { if (!next && !save.isPending) onClose(); }}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-black/65 backdrop-blur-sm" />
        <Dialog.Content className="fixed top-1/2 left-1/2 z-50 max-h-[94dvh] w-[calc(100%-1rem)] max-w-3xl -translate-x-1/2 -translate-y-1/2 overflow-y-auto rounded-xl border bg-card p-4 shadow-2xl outline-none sm:p-5">
          <div className="flex items-start gap-3">
            <div className="min-w-0 flex-1">
              <Dialog.Title className="text-lg font-semibold wrap-anywhere">{chest.name}</Dialog.Title>
              <Dialog.Description className="text-sm text-muted-foreground">
                Jour {chest.day} · crochetage {chest.seconds} s · X {chest.x} Y {chest.y} Z {chest.z}
              </Dialog.Description>
            </div>
            <Dialog.Close asChild>
              <Button type="button" size="icon-sm" variant="ghost" aria-label="Fermer" disabled={save.isPending}><X /></Button>
            </Dialog.Close>
          </div>

          <div className="mt-4 space-y-3">
            <div className="flex flex-wrap gap-2">
              <Button type="button" size="sm" variant="outline" disabled={!server.running || !view.game_master || tp.isPending}
                onClick={() => { tp.mutate(); }}><MapPin />Se téléporter</Button>
              <Button type="button" size="sm" variant="outline" disabled={busy} onClick={reload}>
                {open.isPending ? <LoaderCircle className="animate-spin" /> : <RefreshCw />}Relire
              </Button>
              <Button type="button" size="sm" disabled={!changed || busy}
                onClick={() => { if (loaded) save.mutate({ token: loaded.token, slots }, { onSuccess: (content) => { setLoaded(content); setSlots(content.slots); } }); }}>
                {save.isPending ? <LoaderCircle className="animate-spin" /> : <Save />}Enregistrer
              </Button>
            </div>
            {tp.isSuccess && <p role="status" className="text-xs text-muted-foreground">Téléportation demandée pour {view.game_master}.</p>}
            {tp.error && <ErrorState title="Téléportation impossible" error={tp.error} />}
            {open.error && <ErrorState title="Coffre illisible" error={open.error} />}
            {save.error && <ErrorState title="Enregistrement non confirmé" error={save.error} />}
            {save.isSuccess && !changed && <p role="status" className="text-xs text-success">Coffre enregistré en jeu.</p>}

            {loaded ? <ChestGrid slots={slots} version={version} name={name} selected={selected}
              select={(i) => { setSelected(i === selected ? null : i); }} drop={place} clear={clear} />
              : open.isPending && <p className="flex items-center gap-2 text-sm text-muted-foreground"><LoaderCircle className="size-4 animate-spin" />Lecture du coffre en jeu…</p>}

            {loaded && <div className="flex flex-wrap items-end gap-3">
              <label className="grid gap-1 text-sm">Quantité
                <Input type="number" className="h-8 w-24" min={1} max={MAX_AMOUNT} value={amount} onChange={e => { setAmount(e.target.value); }} />
              </label>
              <Button type="button" size="sm" variant="outline" disabled={selected === null || !slots[selected] || slots[selected].protected}
                onClick={() => { if (selected !== null) clear(selected); }}><Eraser />Vider la case</Button>
              <p className="min-w-0 flex-1 text-xs text-muted-foreground">
                Choisissez une case puis un objet, ou glissez l’objet sur une case. Les objets enchantés ou renommés sont protégés et restent tels quels.
              </p>
            </div>}

            {loaded && <Picker version={version} items={items.data ?? []} loading={items.isPending} place={place} />}
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

interface GridProps {
  slots: Slot[];
  version: string;
  name: (id: string) => string;
  selected: number | null;
  select: (index: number) => void;
  drop: (item: string, index: number) => void;
  clear: (index: number) => void;
}

function ChestGrid({ slots, version, name, selected, select, drop, clear }: GridProps) {
  return (
    <div className="w-fit max-w-full overflow-x-auto rounded-md border-2 border-[#555] bg-[#c6c6c6] p-2">
      <p className="mb-1 px-0.5 text-sm font-medium text-[#3f3f3f]">Coffre</p>
      <div className="grid grid-cols-9 gap-0.5">
        {slots.map((slot, i) => {
          const label = slot ? `Case ${String(i + 1)} : ${name(slot.item)} ×${String(slot.amount)}${slot.protected ? " (protégé)" : ""}` : `Case ${String(i + 1)} : vide`;
          return <button key={i} type="button" data-chest-slot={i} aria-label={label} title={label} aria-pressed={selected === i}
            className={cn("relative grid size-9 place-items-center border-2 border-t-[#373737] border-r-white border-b-white border-l-[#373737] bg-[#8b8b8b] outline-none sm:size-10",
              "hover:bg-[#a0a0a0] focus-visible:ring-2 focus-visible:ring-primary aria-pressed:ring-2 aria-pressed:ring-primary")}
            onClick={() => { select(i); }}
            onContextMenu={(e) => { e.preventDefault(); clear(i); }}
            onDragOver={(e) => { e.preventDefault(); }}
            onDrop={(e) => { e.preventDefault(); const item = e.dataTransfer.getData("text/plain"); if (/^[a-z0-9_]{1,64}$/.test(item)) drop(item, i); }}>
            {slot && <ItemIcon version={version} item={slot.item} label={name(slot.item)} />}
            {slot && slot.amount > 1 && <span className="pointer-events-none absolute right-0.5 bottom-0 font-mono text-xs font-bold text-white [text-shadow:1px_1px_0_#3f3f3f]">{slot.amount}</span>}
            {slot?.protected && <Lock className="pointer-events-none absolute top-0.5 left-0.5 size-3 text-white drop-shadow" aria-hidden />}
          </button>;
        })}
      </div>
    </div>
  );
}

function ItemIcon({ version, item, label }: { version: string; item: string; label: string }) {
  const [broken, setBroken] = useState(false);
  if (broken) {
    return <span aria-hidden className="grid size-7 place-items-center overflow-hidden rounded-sm bg-primary/40 text-[0.6rem] leading-none font-bold text-white">
      {label.slice(0, 3)}
    </span>;
  }
  return <img src={fkItemIcon(version, item)} alt="" className="size-7 [image-rendering:pixelated] sm:size-8" draggable={false}
    loading="lazy" onError={() => { setBroken(true); }} />;
}

function Picker({ version, items, loading, place }: { version: string; items: FkItem[]; loading: boolean; place: (item: string) => void }) {
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState<Category | "tout">("tout");
  const [typed, setTyped] = useState("");
  const query = search.trim().toLocaleLowerCase("fr");
  const shown = items.filter(item => (category === "tout" || item.category === category)
    && (!query || item.name.toLocaleLowerCase("fr").includes(query) || item.id.includes(query)));
  if (loading) return <p className="text-sm text-muted-foreground">Lecture du client Minecraft…</p>;
  if (items.length === 0) {
    const ok = /^[a-z0-9_]{1,64}$/.test(typed);
    return <div className="space-y-2 rounded-lg border p-3 text-sm">
      <p className="text-muted-foreground">Client Minecraft {version} introuvable sur ce PC : lancez cette version une fois depuis votre launcher pour voir les objets, ou saisissez l’identifiant d’un objet.</p>
      <div className="flex flex-wrap items-end gap-2">
        <label className="grid gap-1">Identifiant<Input className="h-8 w-56" placeholder="golden_apple" value={typed} onChange={e => { setTyped(e.target.value.trim().replace(/^minecraft:/, "")); }} /></label>
        <Button type="button" size="sm" disabled={!ok} onClick={() => { place(typed); }}>Ajouter</Button>
      </div>
    </div>;
  }
  return (
    <div className="space-y-2 rounded-lg border p-3">
      <Input aria-label="Rechercher un objet" placeholder="Rechercher un objet" value={search} onChange={e => { setSearch(e.target.value); }} />
      <div className="flex flex-wrap gap-1" role="group" aria-label="Catégories">
        {CATEGORIES.map(([key, label]) => <Button key={key} type="button" size="sm" variant={category === key ? "secondary" : "ghost"}
          aria-pressed={category === key} className="h-7 px-2 text-xs aria-pressed:bg-primary/15 aria-pressed:text-primary"
          onClick={() => { setCategory(key); }}>{label}</Button>)}
      </div>
      <div className="grid max-h-64 grid-cols-[repeat(auto-fill,minmax(2.5rem,1fr))] gap-0.5 overflow-y-auto rounded-md bg-[#c6c6c6] p-1">
        {shown.map(item => <button key={item.id} type="button" aria-label={item.name} title={item.name} draggable
          className="grid size-10 place-items-center border border-[#8b8b8b] bg-[#8b8b8b] hover:bg-[#a0a0a0] focus-visible:ring-2 focus-visible:ring-primary"
          onDragStart={(e) => { e.dataTransfer.setData("text/plain", item.id); }}
          onClick={() => { place(item.id); }}>
          <ItemIcon version={version} item={item.id} label={item.name} />
        </button>)}
      </div>
      {shown.length === 0 && <p className="text-sm text-muted-foreground">Aucun objet ne correspond.</p>}
    </div>
  );
}
