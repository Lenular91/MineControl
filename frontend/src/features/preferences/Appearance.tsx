import {
  Check, Maximize, PanelLeftClose, RectangleHorizontal, Rows3, Sparkles, Type, WandSparkles,
} from "lucide-react";

import { cn } from "@/lib/utils";
import { Choice, Panel, Toggle } from "./Controls";
import { currentAccent, themes, updatePreferences, usePreferences, type Accent, type Theme } from "./preferences";

const colors: Record<Accent, string> = {
  violet: "Violet", blue: "Bleu", cyan: "Cyan", mint: "Menthe",
  honey: "Ambre", coral: "Corail", pink: "Rose", silver: "Argent",
};

function Palette() {
  const { prefs } = usePreferences();
  return (
    <section className="@container/palette min-w-0 space-y-5 rounded-xl border bg-card p-4 shadow-sm sm:p-6">
      <div className="space-y-3">
        <h2 className="text-lg font-semibold tracking-tight">Thème</h2>
        <div role="radiogroup" aria-label="Thème" className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          {(Object.keys(themes) as Theme[]).map((id) => {
            const active = id === prefs.theme;
            return (
              <label key={id} className={cn(
                "group relative isolate flex aspect-[1.82] w-full min-w-0 cursor-pointer items-end overflow-hidden rounded-lg border bg-black p-2.5 has-focus-visible:outline-2 has-focus-visible:outline-offset-4 has-focus-visible:outline-ring sm:p-4",
                active ? "border-primary ring-1 ring-primary" : "border-white/10 hover:border-white/50",
              )}>
                <input type="radio" className="sr-only" name="theme" checked={active}
                  onChange={() => { updatePreferences({ theme: id }); }} />
                <img alt="" src={`/themes/${id}.png`} className="absolute inset-0 -z-20 size-full object-cover [image-rendering:pixelated] transition-transform duration-300 motion-safe:group-hover:scale-105" />
                <span className="absolute inset-0 -z-10 bg-linear-to-t from-black/95 via-black/10 to-transparent" />
                <span className="text-xs font-semibold text-white drop-shadow-lg sm:text-base">{themes[id].name}</span>
                {active && <span className="absolute top-1.5 right-1.5 grid size-5 sm:top-2.5 sm:right-2.5 sm:size-6 place-items-center rounded-full bg-primary text-black shadow-md">
                  <Check aria-hidden className="size-4" strokeWidth={3} />
                </span>}
              </label>
            );
          })}
        </div>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-4 border-t pt-5">
        <div className="space-y-1">
          <h3 className="text-sm font-medium">Couleur d’accent</h3>
          <p className="text-xs text-muted-foreground">
            {prefs.accent === "auto" ? "Selon le thème · " : ""}{colors[currentAccent(prefs)]}
          </p>
        </div>
        <div role="radiogroup" aria-label="Couleur d’accent" className="grid w-full grid-cols-9 items-center justify-items-center gap-0.5 @md/palette:flex @md/palette:w-auto @md/palette:gap-2">
          {(["auto", ...Object.keys(colors)] as ("auto" | Accent)[]).map((id) => {
            const label = id === "auto" ? "Selon le thème" : colors[id];
            return (
              <label key={id} title={label}
                className="grid aspect-square w-full max-w-[2.125rem] cursor-pointer @md/palette:size-[2.125rem] place-items-center rounded-full has-checked:ring-2 has-checked:ring-primary has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-foreground">
                <input type="radio" name="accent" aria-label={label} className="sr-only" checked={prefs.accent === id}
                  onChange={() => { updatePreferences({ accent: id }); }} />
                {id === "auto" ? <WandSparkles aria-hidden className="size-5 text-primary" /> : (
                  <span data-accent={id} className="grid size-[79%] place-items-center rounded-full bg-primary text-black transition-transform hover:scale-110">
                    {prefs.accent === id && <Check aria-hidden className="size-4" strokeWidth={3} />}
                  </span>
                )}
              </label>
            );
          })}
        </div>
      </div>
    </section>
  );
}

export function Appearance() {
  const { prefs } = usePreferences();
  return (
    <>
      <Palette />
      <Panel title="Affichage">
        <Choice icon={Type} title="Taille de l’interface" value={prefs.scale}
          options={[[90, "90 %"], [100, "100 %"], [110, "110 %"], [120, "120 %"]]}
          onChange={(scale) => { updatePreferences({ scale }); }} />
        <Choice icon={Rows3} title="Densité" value={prefs.density}
          options={[["compact", "Compacte"], ["comfortable", "Confortable"]]}
          onChange={(density) => { updatePreferences({ density }); }} />
        <Choice icon={RectangleHorizontal} title="Coins des cartes" value={prefs.corners}
          options={[["square", "Droits"], ["soft", "Doux"], ["round", "Arrondis"]]}
          onChange={(corners) => { updatePreferences({ corners }); }} />
        <Toggle icon={Maximize} title="Pleine largeur" detail="Utiliser tout l’espace disponible sur les grands écrans."
          checked={prefs.wide} onChange={(wide) => { updatePreferences({ wide }); }} />
        <Toggle icon={PanelLeftClose} title="Menu réduit" detail="Afficher uniquement les icônes sur ordinateur."
          checked={prefs.collapsed} onChange={(collapsed) => { updatePreferences({ collapsed }); }} />
        <Toggle icon={Sparkles} title="Réduire les animations" detail="Le réglage de votre système reste prioritaire s’il réduit déjà les animations."
          checked={prefs.reduceMotion} onChange={(reduceMotion) => { updatePreferences({ reduceMotion }); }} />
      </Panel>
    </>
  );
}
