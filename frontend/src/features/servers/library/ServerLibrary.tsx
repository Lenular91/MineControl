import { LayoutGrid, List, Search, SearchX, SlidersHorizontal, Star } from "lucide-react";
import { useState } from "react";

import type { ServerItem } from "@/api/queries";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { updatePreferences, usePreferences, type Preferences } from "@/features/preferences/preferences";
import { ServerCard } from "@/features/servers/ServerCard";
import { serverFacts } from "@/features/servers/serverFacts";
import { cn } from "@/lib/utils";
import { byFavorite, byRecent, entryFor, useLibrary } from "./library";

const selectStyle = "h-9 max-w-full rounded-md border border-input bg-card px-2 text-sm";
const collator = new Intl.Collator("fr", { numeric: true, sensitivity: "base" });
const normalize = (value: string) => value.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().trim();

export function ServerLibrary({ items }: { items: ServerItem[] }) {
  const library = useLibrary();
  const { prefs: { serverView, serverSort, rememberVisits } } = usePreferences();
  const sort = !rememberVisits && serverSort === "recent" ? "default" : serverSort;
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("");
  const [status, setStatus] = useState("");
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [favorites, setFavorites] = useState(false);
  const categories = [...new Set(items.map(({ id }) => entryFor(library, id).category).filter(Boolean))].sort(collator.compare);
  const words = normalize(query).split(/\s+/u);
  const pinned = byFavorite(library);
  const recent = byRecent(library);
  const visible = items.filter((server) => {
    const entry = entryFor(library, server.id);
    if (favorites && !entry.favorite) return false;
    if (category && entry.category !== category) return false;
    if (status && server.status !== status) return false;
    if (!query) return true;
    const haystack = normalize([server.name, serverFacts(server).software, server.port, entry.category].join(" "));
    return words.every((word) => haystack.includes(word));
  }).sort((a, b) => pinned(a, b) || (
    sort === "recent" ? recent(a, b) : sort === "name" ? collator.compare(a.name, b.name) : 0
  ));

  function reset() {
    setQuery("");
    setCategory("");
    setStatus("");
    setFavorites(false);
  }

  return (
    <section data-server-library="" aria-label="Bibliothèque de serveurs" className="@container/library min-w-0 space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        {items.length > 1 || query || favorites || status || category ? (
          <>
            <div className="relative min-w-0 flex-[1_1_11rem]">
              <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
              <Input type="search" aria-label="Rechercher un serveur" placeholder="Nom, version, port…" value={query} className="pl-9"
                onChange={(event) => { setQuery(event.target.value); }} />
            </div>
            <Button size="icon" title="Filtres et tri" aria-label="Filtres et tri" variant="outline"
              className={cn("relative @min-[64rem]/library:hidden", (category || favorites || status) && "border-primary text-primary")}
              aria-expanded={filtersOpen} aria-controls="library-filters"
              onClick={() => { setFiltersOpen(!filtersOpen); }}>
              <SlidersHorizontal />
              {(category || favorites || status) && <span className="absolute top-0 right-0 size-2 rounded-full bg-primary" />}
            </Button>
            <div id="library-filters" className={cn("order-last w-full flex-wrap gap-2 @min-[64rem]/library:contents", filtersOpen ? "flex" : "hidden")}>
              <Button variant="outline" aria-pressed={favorites} className="aria-pressed:border-primary/60 aria-pressed:text-primary"
                onClick={() => { setFavorites(!favorites); }}>
                <Star className={favorites ? "fill-current" : undefined} />Favoris
              </Button>
              {(categories.length > 0 || category) && (
                <select aria-label="Catégorie" className={selectStyle} value={category} onChange={(event) => { setCategory(event.target.value); }}>
                  <option value="">Toutes les catégories</option>
                  {category && !categories.includes(category) && <option>{category}</option>}
                  {categories.map((name) => <option key={name}>{name}</option>)}
                </select>
              )}
              <select aria-label="État" className={selectStyle} value={status} onChange={(event) => { setStatus(event.target.value); }}>
                <option value="">Tous les états</option>
                <option value="running">En cours d’exécution</option>
                <option value="stopped">À l’arrêt</option>
                <option value="starting">Démarrage</option>
                <option value="stopping">Arrêt en cours</option>
                <option value="orphaned">Orphelins</option>
              </select>
              <select aria-label="Trier les serveurs" className={selectStyle} value={sort}
                onChange={(event) => { updatePreferences({ serverSort: event.target.value as Preferences["serverSort"] }); }}>
                <option value="default">Tri par défaut</option>
                <option value="name">Nom (A à Z)</option>
                {rememberVisits && <option value="recent">Consultés récemment</option>}
              </select>
              {(category || favorites || status) && (
                <Button variant="ghost" size="sm" className="@min-[64rem]/library:hidden" onClick={reset}>Réinitialiser</Button>
              )}
            </div>
          </>
        ) : <p className="text-sm font-medium">Ma bibliothèque</p>}
        <div className="ml-auto flex items-center gap-3">
          <span role="status" className="text-sm text-muted-foreground tabular-nums">
            {visible.length !== items.length && `${String(visible.length)} sur `}
            {items.length} serveur{items.length > 1 && "s"}
          </span>
          <div className="flex gap-0.5 rounded-lg border bg-card p-0.5" role="group" aria-label="Affichage des serveurs">
            {(["grid", "list"] as const).map((view) => {
              const label = view === "grid" ? "Vue en cartes" : "Vue en liste";
              return (
                <Button key={view} size="icon-sm" variant="ghost" title={label} aria-label={label}
                  className="aria-pressed:bg-primary/15 aria-pressed:text-primary"
                  aria-pressed={serverView === view} onClick={() => { updatePreferences({ serverView: view }); }}>
                  {view === "grid" ? <LayoutGrid /> : <List />}
                </Button>
              );
            })}
          </div>
        </div>
      </div>
      {visible.length ? (
        <div className={cn("grid min-w-0 grid-cols-1", serverView === "grid"
          ? "grid-cols-[repeat(auto-fit,minmax(min(100%,22rem),1fr))] gap-4" : "gap-3")}>
          {visible.map((server) => <ServerCard key={server.id} server={server} categories={categories} />)}
        </div>
      ) : (
        <div className="flex flex-col items-center gap-3 rounded-xl border border-dashed py-10">
          <SearchX className="size-6 text-muted-foreground" aria-hidden />
          <h2 className="font-medium">Aucun serveur ne correspond</h2>
          <Button size="sm" variant="outline" onClick={reset}>Effacer les filtres</Button>
        </div>
      )}
    </section>
  );
}
