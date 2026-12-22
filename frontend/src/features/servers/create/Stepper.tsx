import { Castle, Check, Gamepad2, Package, Server, TreePine } from "lucide-react";
import { Link, NavLink } from "react-router";

import { cn } from "@/lib/utils";

/** The wizard's steps, the current one highlighted. */
export function Stepper({ steps, current }: { steps: readonly string[]; current: number }) {
  return (
    <ol className="flex flex-wrap gap-x-6 gap-y-2 text-sm" aria-label="Étapes">
      {steps.map((label, index) => (
        <li
          key={label}
          aria-current={index === current ? "step" : undefined}
          className={cn(
            "flex items-center gap-2",
            index === current ? "font-medium text-foreground" : "text-muted-foreground",
          )}
        >
          <span
            className={cn(
              "flex size-6 items-center justify-center rounded-full border text-xs tabular-nums",
              index < current && "border-primary bg-primary-strong text-primary-foreground",
              index === current && "border-primary text-primary shadow-[0_0_8px] shadow-primary/40",
            )}
            aria-hidden
          >
            {index < current ? <Check className="size-3.5" /> : index + 1}
          </span>
          {label}
        </li>
      ))}
    </ol>
  );
}

export type ServerCategory = "survival" | "minigames";

const CATEGORIES = [
  { id: "survival", to: "/servers/new", label: "Survie", icon: TreePine },
  { id: "minigames", to: "/servers/new/minigames", label: "Mini-jeux", icon: Gamepad2 },
] as const;

const MODES = [
  { to: "/servers/new", label: "Serveur classique", hint: "Vanilla, Paper, Fabric, NeoForge ou Forge", icon: Server },
  { to: "/servers/new/modpack", label: "Depuis un modpack", hint: "Un pack Fabric, NeoForge ou Forge de Modrinth", icon: Package },
  { to: "/servers/new/fallen-kingdom", label: "Fallen Kingdom", hint: "Équipes, bases et assauts, en maître du jeu", icon: Castle },
] as const;

/** What the new server is for; survival servers are then made in one of three ways. */
export function CreateModeSwitch({ category = "survival" }: { category?: ServerCategory }) {
  return (
    <div className="space-y-3">
      <nav aria-label="Catégorie de serveur" className="grid grid-cols-2 gap-1 rounded-lg border bg-card p-1">
        {CATEGORIES.map(({ id, to, label, icon: Icon }) => (
          <Link
            key={id}
            to={to}
            aria-current={id === category ? "page" : undefined}
            className={cn(
              "flex items-center justify-center gap-2 rounded-md px-3 py-2 text-sm font-medium transition-colors",
              "focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none",
              id === category
                ? "bg-primary/15 text-primary"
                : "text-muted-foreground hover:bg-accent/40 hover:text-foreground",
            )}
          >
            <Icon className="size-4" aria-hidden />
            {label}
          </Link>
        ))}
      </nav>
      {category === "survival" && <SurvivalModes />}
    </div>
  );
}

/** Chosen piece by piece, from a ready-made modpack, or for a Fallen Kingdom. */
function SurvivalModes() {
  return (
    <nav aria-label="Type de création" className="grid gap-2 sm:grid-cols-3">
      {MODES.map(({ to, label, hint, icon: Icon }) => (
        <NavLink
          key={to}
          to={to}
          end
          className={({ isActive }) =>
            cn(
              "flex items-center gap-3 rounded-lg border bg-card p-3 transition-colors hover:border-primary/40",
              "focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none",
              isActive && "border-primary/60 bg-primary/5 shadow-[0_0_12px] shadow-primary/10",
            )
          }
        >
          {({ isActive }) => (
            <>
              <span
                className={cn(
                  "flex size-9 shrink-0 items-center justify-center rounded-md bg-accent",
                  isActive ? "text-primary" : "text-muted-foreground",
                )}
                aria-hidden
              >
                <Icon className="size-4.5" />
              </span>
              <span className="min-w-0">
                <span className="block text-sm font-medium">{label}</span>
                <span className="block text-xs text-pretty text-muted-foreground">{hint}</span>
              </span>
            </>
          )}
        </NavLink>
      ))}
    </nav>
  );
}
