import {
  Boxes, Coffee, Globe, LayoutDashboard, Menu, PanelLeftClose, PanelLeftOpen, Server, Settings, X,
} from "lucide-react";
import { Dialog } from "radix-ui";
import { Suspense, useState } from "react";
import { NavLink, Outlet } from "react-router";

import { MineControlLogo } from "@/components/brand/MineControlLogo";
import { Toaster } from "@/components/feedback/Toaster";
import { BackendStatus } from "@/components/layout/BackendStatus";
import { Button } from "@/components/ui/button";
import { updatePreferences, usePreferences } from "@/features/preferences/preferences";
import { cn } from "@/lib/utils";

const groups = [
  {
    label: "Espace de travail",
    links: [
      { to: "/", label: "Tableau de bord", icon: LayoutDashboard },
      { to: "/servers", label: "Serveurs", icon: Server },
      { to: "/versions", label: "Versions", icon: Boxes },
      { to: "/java", label: "Java", icon: Coffee },
    ],
  },
  {
    label: "Application",
    links: [
      { to: "/remote", label: "Accès à distance", icon: Globe },
      { to: "/settings", label: "Paramètres", icon: Settings },
    ],
  },
];

function Logo({ small = false }: { small?: boolean }) {
  return (
    <span className="flex items-center gap-2 text-xl font-bold tracking-tight">
      <MineControlLogo className="size-9" />
      <span className={small ? "sr-only" : undefined}>
        Mine<span className="text-primary">Control</span>
      </span>
    </span>
  );
}

function NavLinks({ small = false, onNavigate }: { small?: boolean; onNavigate?: () => void }) {
  return (
    <nav aria-label="Navigation principale" className="space-y-7">
      {groups.map((group) => (
        <div key={group.label} className="flex flex-col gap-1">
          <div className={cn("mb-1.5 px-3 text-[0.67rem] font-semibold tracking-[0.12em] text-muted-foreground uppercase", small && "sr-only")}>
            {group.label}
          </div>
          {group.links.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              title={small ? label : undefined}
              onClick={onNavigate}
              end={to === "/"}
              className={({ isActive }) => cn(
                "flex min-h-11 items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                small && "justify-center px-0",
                isActive
                  ? "bg-primary/12 text-primary ring-1 ring-primary/20"
                  : "text-sidebar-foreground/75 hover:bg-sidebar-accent hover:text-sidebar-accent-foreground",
              )}
            >
              <Icon className="size-[1.125rem] shrink-0" aria-hidden />
              <span className={small ? "sr-only" : undefined}>{label}</span>
            </NavLink>
          ))}
        </div>
      ))}
    </nav>
  );
}

function Sidebar({ small }: { small: boolean }) {
  const title = small ? "Développer le menu" : "Réduire le menu";
  return (
    <aside className="sticky top-0 hidden h-svh flex-col border-r border-sidebar-border bg-sidebar md:flex">
      <div className={cn("flex min-h-20 items-center", small ? "justify-center" : "px-5")}>
        <Logo small={small} />
      </div>
      <div className="flex-1 overflow-y-auto px-3 py-4">
        <NavLinks small={small} />
      </div>
      <div className="mx-3 mb-3">
        <Button type="button" size="sm" variant="ghost" aria-label={title} title={title}
          className={cn("w-full text-muted-foreground", !small && "justify-start")}
          onClick={() => { updatePreferences({ collapsed: !small }); }}>
          {small ? <PanelLeftOpen /> : <><PanelLeftClose /> {title}</>}
        </Button>
      </div>
      <BackendStatus compact={small} className="border-t border-sidebar-border px-4 py-5" />
    </aside>
  );
}

/** Small screens: the navigation in a drawer, with its labels. */
function MobileMenu() {
  const [open, setOpen] = useState(false);
  return (
    <Dialog.Root open={open} onOpenChange={setOpen}>
      <Dialog.Trigger asChild>
        <Button variant="ghost" size="icon" aria-label="Ouvrir le menu">
          <Menu />
        </Button>
      </Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-black/60 data-[state=open]:motion-safe:animate-in data-[state=open]:motion-safe:fade-in-0" />
        <Dialog.Content
          aria-describedby={undefined}
          className="fixed inset-y-0 left-0 z-50 flex w-72 max-w-[85vw] flex-col border-r border-sidebar-border bg-sidebar shadow-2xl outline-none data-[state=open]:motion-safe:animate-in data-[state=open]:motion-safe:slide-in-from-left"
        >
          <div className="flex h-14 items-center justify-between px-5">
            <Logo />
            <Dialog.Close asChild>
              <Button variant="ghost" size="icon" aria-label="Fermer le menu">
                <X />
              </Button>
            </Dialog.Close>
          </div>
          <Dialog.Title className="sr-only">Menu</Dialog.Title>
          <div className="flex-1 overflow-y-auto px-3 py-4">
            <NavLinks
              onNavigate={() => {
                setOpen(false);
              }}
            />
          </div>
          <BackendStatus className="border-t border-sidebar-border px-5 py-4" />
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

export function AppShell() {
  const { prefs } = usePreferences();
  return (
    <div className={cn("min-h-svh md:grid", prefs.collapsed
      ? "md:grid-cols-[4.75rem_minmax(0,1fr)]" : "md:grid-cols-[15rem_minmax(0,1fr)]")}>
      {/* First stop of the keyboard: past the menu, straight to the page. */}
      <a
        href="#contenu"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:rounded-md focus:bg-primary-strong focus:px-4 focus:py-2 focus:text-sm focus:font-medium focus:text-primary-foreground"
      >
        Aller au contenu
      </a>
      <Sidebar small={prefs.collapsed} />

      <header className="sticky top-0 z-10 flex h-14 items-center gap-4 border-b bg-sidebar/95 px-4 backdrop-blur md:hidden">
        <Logo />
        <div className="ml-auto">
          <MobileMenu />
        </div>
      </header>

      <main id="contenu" tabIndex={-1} className={cn("mx-auto min-w-0 w-full px-4 py-6 outline-none md:px-7 md:py-8 xl:px-9", !prefs.wide && "max-w-7xl has-[[data-server-page]]:max-w-[100rem] has-[[data-server-library]]:max-w-[100rem]")}>
        <Suspense fallback={<p role="status">Chargement…</p>}>
          <Outlet />
        </Suspense>
        <BackendStatus className="mt-8 md:hidden" />
      </main>
      <Toaster />
    </div>
  );
}
