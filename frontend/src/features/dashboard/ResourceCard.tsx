import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { Skeleton } from "@/components/ui/skeleton";

interface ResourceCardProps {
  title: string;
  icon: LucideIcon;
  value: ReactNode;
  /** 0–100; omit for cards without a gauge. */
  percent?: number | undefined;
  detail?: ReactNode;
}

export function ResourceCard({ title, icon: Icon, value, percent, detail }: ResourceCardProps) {
  return (
    <Card className="min-w-0 gap-3">
      <CardHeader className="flex flex-row items-center justify-between">
        <CardTitle className="text-sm font-medium text-muted-foreground">{title}</CardTitle>
        <Icon className="size-4 text-primary" aria-hidden />
      </CardHeader>
      <CardContent className="space-y-3">
        <div className="text-2xl font-semibold tabular-nums">{value}</div>
        {percent !== undefined && <Progress value={percent} aria-label={title} />}
        {detail && <div className="text-xs text-muted-foreground">{detail}</div>}
      </CardContent>
    </Card>
  );
}

export function ResourceCardSkeleton() {
  return (
    <Card className="gap-3" aria-hidden>
      <CardHeader>
        <Skeleton className="h-4 w-24 max-w-full" />
      </CardHeader>
      <CardContent className="space-y-3">
        <Skeleton className="h-8 w-28 max-w-full" />
        <Skeleton className="h-2 w-full" />
        <Skeleton className="h-3 w-36 max-w-full" />
      </CardContent>
    </Card>
  );
}
