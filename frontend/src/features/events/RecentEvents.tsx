import {
  CircleAlert,
  Info,
  ScrollText,
  TriangleAlert,
  type LucideIcon,
} from "lucide-react";

import { useEvents, type EventItem } from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { formatDateTime } from "@/lib/format";
import { EVENT_LEVEL_LABELS } from "@/lib/labels";

const RECENT_EVENTS = 8;

const LEVEL_ICONS: Record<
  EventItem["level"],
  { icon: LucideIcon; className: string }
> = {
  info: { icon: Info, className: "text-primary" },
  warning: { icon: TriangleAlert, className: "text-warning" },
  error: { icon: CircleAlert, className: "text-destructive" },
};

function EventRow({ event }: { event: EventItem }) {
  const { icon: Icon, className } = LEVEL_ICONS[event.level];
  const date = new Date(event.created_at);
  return (
    <li className="flex items-start gap-3 text-sm">
      <Icon
        className={`mt-0.5 size-4 shrink-0 ${className}`}
        aria-label={EVENT_LEVEL_LABELS[event.level]}
      />
      <span className="min-w-0 flex-1 break-words">{event.message}</span>
      <time
        className="shrink-0 text-xs text-muted-foreground"
        dateTime={event.created_at}
      >
        {formatDateTime(date)}
      </time>
    </li>
  );
}

function EventsBody() {
  const events = useEvents(RECENT_EVENTS);

  if (events.isPending) {
    return (
      <div className="space-y-3" aria-busy="true" aria-label="Chargement">
        <Skeleton className="h-5 w-full" />
        <Skeleton className="h-5 w-4/5" />
        <Skeleton className="h-5 w-3/5" />
      </div>
    );
  }
  if (!events.data) {
    return (
      <ErrorState
        title="Impossible de charger les événements"
        error={events.error}
        onRetry={() => void events.refetch()}
      />
    );
  }
  if (events.data.items.length === 0) {
    return (
      <p className="text-sm text-muted-foreground">
        Aucun événement pour le moment.
      </p>
    );
  }
  return (
    <ul className="space-y-3" aria-label="Événements récents">
      {events.data.items.map((event) => (
        <EventRow key={event.id} event={event} />
      ))}
    </ul>
  );
}

export function RecentEvents() {
  return (
    <Card className="min-w-0 gap-4">
      <CardHeader className="flex flex-row items-center justify-between">
        <CardTitle className="flex items-center gap-2">
          <ScrollText className="size-4 text-primary" aria-hidden />
          Événements récents
        </CardTitle>
      </CardHeader>
      <CardContent>
        <EventsBody />
      </CardContent>
    </Card>
  );
}
