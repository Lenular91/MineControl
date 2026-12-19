import { Camera, Check, ImageUp, RotateCcw, Star, X } from "lucide-react";
import { Dialog } from "radix-ui";
import { useId, useRef, useState } from "react";

import type { ServerItem } from "@/api/queries";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { themes, usePreferences, type Theme } from "@/features/preferences/preferences";
import { cn } from "@/lib/utils";
import { CATEGORY_LIMIT, coverSource, editEntry, entryFor, makeCover, useLibrary, type Cover } from "./library";

const storageError = "Enregistrement impossible. Vérifiez l’espace disponible et les autorisations de ce navigateur.";

function Editor({ server, categories, close }: {
  server: ServerItem;
  categories: string[];
  close: () => void;
}) {
  const { prefs } = usePreferences();
  const entry = entryFor(useLibrary(), server.id);
  const [cover, setCover] = useState<Cover>(entry.cover);
  const [category, setCategory] = useState(entry.category);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const suggestions = useId();

  async function prepare(file: File) {
    setBusy(true);
    setError("");
    try {
      setCover(await makeCover(file));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Impossible de préparer cette image.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog.Portal>
      <Dialog.Overlay className="fixed inset-0 z-50 bg-black/65 backdrop-blur-sm" />
      <Dialog.Content className="fixed top-1/2 left-1/2 z-50 max-h-[92dvh] w-[calc(100%-2rem)] max-w-lg -translate-x-1/2 -translate-y-1/2 overflow-y-auto rounded-xl border bg-card p-5 shadow-2xl outline-none">
        <div className="mb-4 flex items-start justify-between gap-3">
          <div className="min-w-0">
            <Dialog.Title className="text-lg font-semibold wrap-anywhere">Personnaliser « {server.name} »</Dialog.Title>
            <Dialog.Description className="mt-1 text-sm text-muted-foreground">
              Ces choix restent dans ce navigateur. L’icône en jeu reste inchangée.
            </Dialog.Description>
          </div>
          <Dialog.Close asChild>
            <Button size="icon-sm" variant="ghost" aria-label="Fermer"><X /></Button>
          </Dialog.Close>
        </div>
        <form className="space-y-5" onSubmit={(event) => {
          event.preventDefault();
          if (busy) return;
          if (!editEntry(server.id, { category: category.trim(), cover })) setError(storageError);
          else close();
        }}>
          <fieldset className="min-w-0 space-y-3" disabled={busy}>
            <legend className="mb-2 text-sm font-medium">Couverture</legend>
            <img className="aspect-[3/1] w-full rounded-lg object-cover" alt="Aperçu de la couverture" src={coverSource(cover, prefs.theme)} />
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
              {(Object.keys(themes) as Theme[]).map((theme) => (
                <button key={theme} type="button" aria-pressed={cover === theme}
                  className="group relative space-y-1 rounded-md text-xs text-muted-foreground hover:text-foreground aria-pressed:text-primary"
                  onClick={() => { setCover(theme); setError(""); }}>
                  <img className="aspect-[2.4] w-full rounded-md object-cover group-aria-pressed:ring-2 group-aria-pressed:ring-primary"
                    src={coverSource(theme, theme)} alt="" />
                  {cover === theme && <Check className="absolute top-1 right-1 size-4 rounded-full bg-primary-strong p-0.5 text-primary-foreground" aria-hidden />}
                  {themes[theme].name}
                </button>
              ))}
            </div>
            <div className="flex flex-wrap gap-2">
              <input ref={input} type="file" accept="image/png,image/jpeg,image/webp" hidden aria-label="Fichier de couverture"
                onChange={(event) => {
                  const file = event.target.files?.[0];
                  event.target.value = "";
                  if (file) void prepare(file);
                }} />
              <Button type="button" size="sm" variant="outline" onClick={() => { input.current?.click(); }}>
                <ImageUp />{busy ? "Préparation…" : "Choisir une image"}
              </Button>
              <Button type="button" size="sm" aria-pressed={cover === null} variant="ghost" className="aria-pressed:text-primary"
                onClick={() => { setCover(null); setError(""); }}>
                {cover === null ? <Check /> : <RotateCcw />}Suivre le thème
              </Button>
            </div>
            <p className="text-xs text-muted-foreground">PNG, JPEG ou WebP, 8 Mo maximum. Recadrage centré.</p>
            {!prefs.banner && <p className="text-sm text-warning">Les bannières sont masquées dans Paramètres.</p>}
          </fieldset>
          <label className="block space-y-2 text-sm font-medium">
            <span>Catégorie <span className="font-normal text-muted-foreground">(facultatif)</span></span>
            <Input placeholder="Ex. Survie, Moddé, Mini-jeux" maxLength={CATEGORY_LIMIT} autoComplete="off"
              list={suggestions} value={category} onChange={(event) => { setCategory(event.target.value); }} />
          </label>
          <datalist id={suggestions}>{categories.map((name) => <option key={name} value={name} />)}</datalist>
          {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
          <div className="flex flex-wrap justify-end gap-2 border-t pt-4">
            <Dialog.Close asChild><Button type="button" variant="ghost">Annuler</Button></Dialog.Close>
            <Button type="submit" disabled={busy}>Enregistrer</Button>
          </div>
        </form>
      </Dialog.Content>
    </Dialog.Portal>
  );
}

export function CardEditor({ server, categories }: { server: ServerItem; categories: string[] }) {
  const { favorite } = entryFor(useLibrary(), server.id);
  const [error, setError] = useState(false);
  const [open, setOpen] = useState(false);
  const label = favorite ? "Retirer des favoris" : "Ajouter aux favoris";

  return (
    <div className="flex items-center gap-1">
      <Button size="icon-sm" variant="ghost" aria-pressed={favorite} title={label} aria-label={label}
        className={cn("hover:text-warning", favorite && "text-warning")}
        onClick={() => { setError(!editEntry(server.id, { favorite: !favorite })); }}>
        <Star className={favorite ? "fill-current" : undefined} />
      </Button>
      <Dialog.Root open={open} onOpenChange={setOpen}>
        <Dialog.Trigger asChild>
          <Button size="icon-sm" variant="ghost" title="Personnaliser la fiche" aria-label="Personnaliser la fiche"><Camera /></Button>
        </Dialog.Trigger>
        {open && <Editor server={server} categories={categories} close={() => { setOpen(false); }} />}
      </Dialog.Root>
      {error && <p role="alert" className="absolute top-full right-0 z-10 mt-1 w-48 rounded-md border bg-card p-2 text-sm text-destructive">{storageError}</p>}
    </div>
  );
}
