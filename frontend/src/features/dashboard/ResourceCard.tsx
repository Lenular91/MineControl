import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";

interface ResourceCardProps {
  title: string;
  icon: LucideIcon;
  value: ReactNode;
  /** 0–100; omit for cards without a gauge. */
  percent?: number | undefined;
  detail?: ReactNode;
  grouped?: boolean;
}

export function ResourceCard({ title, icon: Icon, value, percent, detail, grouped }: ResourceCardProps) {
  return (
    <Card className={cn("min-w-0 gap-3", grouped && "gap-1.5 rounded-none border-0 py-3 shadow-none")}>
      <CardHeader className={cn("flex flex-row items-center justify-between gap-1", grouped && "px-3 @min-[65rem]/server:px-4")}>
        <CardTitle className="text-sm font-medium text-muted-foreground">{title}</CardTitle>
        <Icon className="size-4 text-primary" aria-hidden />
      </CardHeader>
      <CardContent className={grouped ? "space-y-1.5 px-3 @min-[65rem]/server:px-4" : "space-y-3"}>
        <div className={cn("font-semibold tabular-nums", grouped ? "text-xl @min-[65rem]/server:text-2xl" : "text-2xl")}>{value}</div>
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
