import { useMutation, useQuery } from "@tanstack/react-query";
import { Apple, ArrowUpRight, Beef, Box, Cookie, Diamond, Flame, Gem, Hammer, Lock, Pickaxe, Shield, Sword, Trash2 } from "lucide-react";
import { useState } from "react";
import { sendJson } from "@/api/client";
import type { components } from "@/api/schema";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";

type Inventory = components["schemas"]["Inventory"];
type Item = components["schemas"]["Slot"];
const palette = [
  ["diamond","Diamant",Gem,"#5fe9e8"], ["iron_ingot","Fer",Box,"#e4e6ed"],
  ["gold_ingot","Or",Box,"#ffdf67"], ["emerald","Émeraude",Diamond,"#65df93"],
  ["golden_apple","Pomme dorée",Apple,"#ffdf67"], ["cooked_beef","Steak",Beef,"#f89d84"],
  ["bread","Pain",Cookie,"#f6c683"], ["ender_pearl","Perle de l’Ender",Gem,"#54cfbf"],
  ["experience_bottle","Fiole d’expérience",Flame,"#9fef61"],
  ["diamond_sword","Épée en diamant",Sword,"#5fe9e8"], ["diamond_pickaxe","Pioche en diamant",Pickaxe,"#5fe9e8"],
  ["shield","Bouclier",Shield,"#f6c683"], ["bow","Arc",ArrowUpRight,"#f6c683"],
  ["arrow","Flèche",ArrowUpRight,"#d4d7eb"], ["tnt","TNT",Box,"#ff7272"],
  ["obsidian","Obsidienne",Box,"#bd94ff"], ["blaze_rod","Bâton de Blaze",Flame,"#ffad52"],
  ["anvil","Enclume",Hammer,"#d4d7eb"],
] as const;
const iconFor = (id: string) => palette.find(item => item[0] === id);
const label = (item: Item) => `${iconFor(item.item)?.[1] ?? item.item} × ${String(item.amount)}${item.protected ? " · protégé" : ""}`;

interface Catalogue {items:Record<string,number>}

export function FkInventory({path,title,items}: Catalogue & {path:`/api/${string}`; title:string}) {
  const read = useQuery({queryKey:["fk-inventory",path], queryFn:() => sendJson<Inventory>("POST",path),
    retry:false, gcTime:0, refetchOnWindowFocus:false, refetchOnReconnect:false});
  return <div className="space-y-3 border-t pt-3">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <h4 className="font-semibold wrap-anywhere">{title}</h4>
      <Button size="sm" variant="outline" disabled={read.isFetching} onClick={() => { void read.refetch(); }}>Relire et annuler les modifications</Button>
    </div>
    {read.isFetching ? <p role="status">Ouverture du coffre…</p> : read.error ? <ErrorState title="Lecture impossible" error={read.error} />
      : read.data && <Editor items={items} key={read.data.token} path={path} initial={read.data} />}
  </div>;
}

function Editor({path,initial,items}: Catalogue & {path:`/api/${string}`; initial:Inventory}) {
  const [inventory,setInventory] = useState(initial);
  const [slots,setSlots] = useState(initial.slots);
  const [source,setSource] = useState<number | string | null>(null);
  const [amount,setAmount] = useState("1");
  const [search,setSearch] = useState("");
  const save = useMutation({mutationFn: (body: Inventory) => sendJson<Inventory>("PUT",path,body),
    onSuccess: data => { setInventory(data); setSlots(data.slots); }});
  const dirty = JSON.stringify(slots) !== JSON.stringify(inventory.slots);
  const item = typeof source === "number" ? slots[source]?.item : source;
  const quantity = Number(amount);
  const known = Object.keys(items);
  const limit = (id: string) => Object.hasOwn(items,id) ? (items[id] ?? 0) : known.length ? 0 : 99;
  function select(id:string) {
    setSource(id);
    if (quantity > limit(id)) setAmount(String(limit(id)));
  }
  const valid = item && /^[a-z0-9_]{1,64}$/.test(item) && Number.isInteger(quantity) && quantity > 0 && quantity <= limit(item);
  function place(index: number, from: string | number) {
    if (slots[index]?.protected || save.isPending) return;
    const updated = [...slots];
    if (typeof from === "number") {
      const current = updated[from];
      if (!current || current.protected) return;
      updated[from] = updated[index] ?? null;
      updated[index] = current;
      setSource(null);
    } else {
      if (from && (!/^[a-z0-9_]{1,64}$/.test(from) || !Number.isInteger(quantity) || quantity < 1 || quantity > limit(from))) return;
      updated[index] = from ? {item:from,amount:quantity,protected:false} : null;
    }
    setSlots(updated);
  }
  const transfer = "application/x-minecontrol-fk-slot";
  const filter = search.trim().toLowerCase().replace(/^minecraft:/,"");
  const matching = known.filter(id => id.includes(filter.replaceAll(" ","_")) && !iconFor(id));
  return <fieldset disabled={save.isPending} className="min-w-0 space-y-3">
    <p className="text-xs text-muted-foreground">Glissez un objet vers une case ou choisissez un objet puis sa destination. Déplacez une pile pour échanger deux cases. Les objets personnalisés restent protégés.</p>
    <div className="grid items-start gap-4 @min-[48rem]/fk:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)]">
      <div className="space-y-2">
        <div className="grid grid-cols-9 gap-1 rounded-lg border bg-muted p-2" role="group" aria-label="Inventaire de 27 cases">
          {slots.map((stack,i) => {
            const info = stack && iconFor(stack.item);
            const Icon = info?.[2] ?? Box;
            const title = `Case ${String(i+1)} · ${stack ? label(stack) : "vide"}`;
            return <button key={i} type="button" aria-label={title} title={title} disabled={stack?.protected} aria-pressed={i===source}
              draggable={!!stack && !stack.protected}
              onDragStart={e => { e.dataTransfer.setData(transfer,String(i)); }}
              onDragOver={e => { if (!stack?.protected && e.dataTransfer.types.includes(transfer)) e.preventDefault(); }}
              onDrop={e => {
                e.preventDefault();
                const value = e.dataTransfer.getData(transfer);
                if (value) place(i,value.startsWith("item:") ? value.slice(5) : Number(value));
              }}
              onClick={() => { if (source !== null) place(i,source); else if (stack) setSource(i); }}
              className={cn("relative grid aspect-square min-w-0 place-items-center rounded-sm border border-white/25 bg-zinc-900 text-white shadow-inner hover:border-primary focus-visible:ring-2 focus-visible:ring-primary", i===source && "ring-2 ring-primary")}>
              {stack && <>
                <Icon aria-hidden className="size-3/5" color={info?.[3] ?? "#ddd"} />
                <span className="absolute right-0 bottom-0 bg-black/75 px-0.5 text-[10px] leading-tight font-bold">{stack.amount}</span>
                {stack.protected && <Lock className="absolute top-0 left-0 size-3" aria-hidden />}
              </>}
            </button>;
          })}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <label className="flex items-center gap-2 text-xs">Quantité<Input type="number" value={amount} min={1} max={item ? limit(item) : 99} className="w-20" onChange={e => { setAmount(e.target.value); }} /></label>
          <Button size="sm" variant={source === "" ? "secondary" : "outline"} onClick={() => { setSource(""); }}><Trash2/>Effacer une case</Button>
        </div>
        <p className="text-xs text-muted-foreground wrap-anywhere">{typeof source === "number" ? `Déplacer la case ${String(source+1)}`
          : source === null ? "Choisissez un objet ou une pile." : source === "" ? "Cliquez sur une case à vider." : valid ? `Placer ${source} × ${amount}` : "Vérifiez la quantité et l’identifiant."}</p>
      </div>
      <div className="min-w-0 space-y-2">
        {known.length > 0 && <p className="text-xs text-muted-foreground">{known.length} objets sur ce serveur · Recherche par identifiant</p>}
        <Input placeholder="Nom ou identifiant Minecraft" aria-label="Chercher un objet" value={search} onChange={e => { setSearch(e.target.value); }} />
        <div className="grid max-h-52 grid-cols-2 gap-1 overflow-y-auto p-1">
          {palette.filter(([id,text]) => limit(id) && (id.includes(filter) || text.toLowerCase().includes(filter))).map(([id,text,Icon,color]) =>
            <button type="button" key={id} draggable aria-pressed={source === id} title={id}
              onDragStart={e => { e.dataTransfer.setData(transfer,"item:"+id); }}
              onClick={() => { select(id); }}
              className="flex items-center gap-1 rounded-md border p-1 text-left text-xs hover:bg-accent aria-pressed:border-primary aria-pressed:bg-primary/10">
              <Icon color={color} className="size-5 shrink-0" aria-hidden />{text}
            </button>)}
          {matching.slice(0,90).map(id => <button key={id} type="button" className="flex items-center gap-1 rounded-md border p-1 text-left text-xs wrap-anywhere hover:bg-accent aria-pressed:border-primary aria-pressed:bg-primary/10"
            draggable aria-pressed={source === id} onDragStart={e => { e.dataTransfer.setData(transfer,"item:"+id); }}
            onClick={() => { select(id); }}><Box className="size-4 shrink-0" aria-hidden />{id}</button>)}
          {matching.length > 90 && <p className="col-span-2 text-xs text-muted-foreground">Précisez la recherche pour afficher les autres objets.</p>}
        </div>
        {!known.length && /^[a-z0-9_]{1,64}$/.test(filter) && !iconFor(filter) && <Button className="max-w-full" variant="outline" size="sm" onClick={() => { setSource(filter); }}>
          <span className="truncate">Utiliser {filter}</span></Button>}
      </div>
    </div>
    {item && !valid && <p role="alert" className="text-xs text-warning">Maximum par pile pour {item} · {limit(item)}</p>}
    <Button disabled={!dirty || save.isError} onClick={() => { save.mutate({token: inventory.token,slots}); }}>Enregistrer le contenu</Button>
    {save.isSuccess && !dirty && <p role="status">Contenu relu sur le serveur.</p>}
    {save.error && <ErrorState title="Relisez le coffre avant de réessayer" error={save.error} />}
  </fieldset>;
}
