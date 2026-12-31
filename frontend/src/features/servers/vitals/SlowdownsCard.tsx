import { useState } from "react";

import type { Slowdown, Vitals } from "@/api/queries";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { formatDateTime, formatDuration } from "@/lib/format";

import { slowdownAround, slowdownFacts } from "./vitals";

const FIRST = 4;

function SlowdownItem({ slowdown }: { slowdown: Slowdown }) {
  const seconds = (Date.parse(slowdown.ended_at) - Date.parse(slowdown.started_at)) / 1000;
  const around = slowdownAround(slowdown);
  return (
    <li className="space-y-0.5 border-t py-2.5 first:border-t-0 first:pt-0">
      <p className="flex flex-wrap justify-between gap-x-3">
        <time dateTime={slowdown.started_at} className="font-medium">{formatDateTime(new Date(slowdown.started_at))}</time>
        {seconds >= 1 && <span className="text-muted-foreground">{formatDuration(seconds)}</span>}
      </p>
      <p>{slowdownFacts(slowdown).join(", ")}</p>
      {around && <p className="text-muted-foreground">{around}</p>}
    </li>
  );
}

export function SlowdownsCard({ vitals }: { vitals: Vitals }) {
  const [all, setAll] = useState(false);
  const { slowdowns, settings } = vitals;
  return (
    <Card className="gap-4 py-5">
      <CardHeader className="px-5">
        <CardTitle><h3>Ralentissements{slowdowns.length > 0 && ` (${String(slowdowns.length)})`}</h3></CardTitle>
      </CardHeader>
      <CardContent className="space-y-3 px-5 text-sm">
        {slowdowns.length === 0 ? (
          <p className="text-muted-foreground">
            {settings.level === "off"
              ? "Le diagnostic est coupé : aucun ralentissement n’est noté."
              : "Aucun ralentissement noté ces 30 derniers jours."}
          </p>
        ) : (
          <ol aria-label="Ralentissements">
            {(all ? slowdowns : slowdowns.slice(0, FIRST)).map((slowdown) => <SlowdownItem key={slowdown.id} slowdown={slowdown} />)}
          </ol>
        )}
        {slowdowns.length > FIRST && (
          <Button type="button" variant="ghost" size="sm" aria-expanded={all} onClick={() => { setAll(!all); }}>
            {all ? "Montrer moins" : `Voir les ${String(slowdowns.length)}`}
          </Button>
        )}
      </CardContent>
    </Card>
  );
}
