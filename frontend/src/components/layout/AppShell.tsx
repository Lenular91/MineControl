import { Boxes, Coffee, Globe, LayoutDashboard, Menu, Server, X, type LucideIcon } from "lucide-react";
import { Dialog } from "radix-ui";
import { Suspense, useState } from "react";
import { NavLink, Outlet } from "react-router";

import { MineControlLogo } from "@/components/brand/MineControlLogo";
import { Toaster } from "@/components/feedback/Toaster";
import { BackendStatus } from "@/components/layout/BackendStatus";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
}

const NAV_ITEMS: readonly NavItem[] = [
  { to: "/", label: "Tableau de bord", icon: LayoutDashboard },
  { to: "/servers", label: "Serveurs", icon: Server },
  { to: "/versions", label: "Versions", icon: Boxes },
  { to: "/java", label: "Java", icon: Coffee },
  { to: "/remote", label: "Accès à distance", icon: Globe },
];

function Logo() {
  return (
    <span className="flex items-center gap-2 text-lg font-bold tracking-tight">
      <MineControlLogo className="size-7" />
      <span>
        Mine<span className="text-primary">Control</span>
      </span>
    </span>
  );
}

function NavLinks({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <nav aria-label="Navigation principale" className="flex flex-col gap-1">
      {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
        <NavLink
          key={to}
          to={to}
          onClick={onNavigate}
          end={to === "/"}
          className={({ isActive }) =>
            cn(
              "flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium text-sidebar-foreground/75 transition-colors",
              "hover:bg-sidebar-accent hover:text-sidebar-accent-foreground",
              isActive && "bg-sidebar-accent text-sidebar-accent-foreground shadow-glow",
            )
          }
        >
          <Icon className="size-4" aria-hidden />
          <span>{label}</span>
        </NavLink>
      ))}
    </nav>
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
          <div className="flex-1 px-3 py-2">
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
  return (
    <div className="min-h-svh md:grid md:grid-cols-[15rem_1fr]">
      {/* First stop of the keyboard: past the menu, straight to the page. */}
      <a
        href="#contenu"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:rounded-md focus:bg-primary-strong focus:px-4 focus:py-2 focus:text-sm focus:font-medium focus:text-primary-foreground"
      >
        Aller au contenu
      </a>
      <aside className="hidden border-r border-sidebar-border bg-sidebar md:flex md:h-svh md:flex-col md:sticky md:top-0">
        <div className="flex h-14 items-center px-5">
          <Logo />
        </div>
        <div className="flex-1 px-3 py-2">
          <NavLinks />
        </div>
        <BackendStatus className="border-t border-sidebar-border px-5 py-4" />
      </aside>

      <header className="sticky top-0 z-10 flex h-14 items-center gap-4 border-b bg-sidebar/95 px-4 backdrop-blur md:hidden">
        <Logo />
        <div className="ml-auto">
          <MobileMenu />
        </div>
      </header>

      <main id="contenu" tabIndex={-1} className="mx-auto w-full max-w-7xl px-4 py-6 outline-none md:px-8 md:py-8">
        <Suspense fallback={<p role="status">Chargement…</p>}>
          <Outlet />
        </Suspense>
        <BackendStatus className="mt-8 md:hidden" />
      </main>
      <Toaster />
    </div>
  );
}
