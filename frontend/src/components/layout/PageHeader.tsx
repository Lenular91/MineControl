import { ArrowLeft } from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router";

import { Button } from "@/components/ui/button";

interface PageHeaderProps {
  title: string;
  description?: ReactNode;
  /** Beside the title: a status badge, for instance. */
  badge?: ReactNode;
  /** On the right: the page's main actions, or when it was updated. */
  actions?: ReactNode;
  /** A link back to the parent page. */
  back?: { to: string; label: string };
  /** Before the title: a server's block, for instance. */
  icon?: ReactNode;
}

/** The top of every page: one h1, the same sizes and spacing everywhere. */
export function PageHeader({
  title,
  description,
  badge,
  actions,
  back,
  icon,
}: PageHeaderProps) {
  return (
    <header className="space-y-2">
      {back && (
        <Button asChild variant="ghost" size="sm" className="-ml-2">
          <Link to={back.to}>
            <ArrowLeft />
            {back.label}
          </Link>
        </Button>
      )}
      <div className="flex flex-wrap items-end justify-between gap-x-4 gap-y-3">
        <div className="flex min-w-0 items-center gap-3">
          {icon}
          <div className="min-w-0 space-y-1">
            <div className="flex min-w-0 flex-wrap items-center gap-3">
              <h1
                className="min-w-0 truncate text-2xl font-bold tracking-tight md:text-3xl"
                title={title}
              >
                {title}
              </h1>
              {badge}
            </div>
            {description && (
              <div className="text-sm text-muted-foreground">{description}</div>
            )}
          </div>
        </div>
        {actions && (
          <div className="flex flex-wrap items-center gap-3">{actions}</div>
        )}
      </div>
    </header>
  );
}
