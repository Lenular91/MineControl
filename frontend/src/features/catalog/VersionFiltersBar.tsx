import { Search } from "lucide-react";

import { Button } from "@/components/ui/button";
import type { ChannelFilter, VersionFilters } from "@/features/catalog/filters";

const CHANNELS: readonly { value: ChannelFilter; label: string }[] = [
  { value: "release", label: "Releases" },
  { value: "snapshot", label: "Snapshots" },
  { value: "all", label: "Toutes" },
];

interface VersionFiltersBarProps {
  filters: VersionFilters;
  paperKnown: boolean;
  onChange: (filters: VersionFilters) => void;
}

interface ToggleProps {
  pressed: boolean;
  label: string;
  disabled?: boolean;
  /** Inside a segmented group, an unpressed toggle has no border. */
  segmented?: boolean;
  onClick: () => void;
}

function Toggle({ pressed, label, disabled, segmented = false, onClick }: ToggleProps) {
  return (
    <Button
      type="button"
      size="sm"
      variant={pressed ? "secondary" : segmented ? "ghost" : "outline"}
      aria-pressed={pressed}
      disabled={disabled}
      onClick={onClick}
    >
      {label}
    </Button>
  );
}

export function VersionFiltersBar({ filters, paperKnown, onChange }: VersionFiltersBarProps) {
  return (
    <div className="flex flex-wrap items-center gap-2">
      <div role="group" aria-label="Type de version" className="flex gap-1 rounded-lg border p-1">
        {CHANNELS.map(({ value, label }) => (
          <Toggle
            key={value}
            segmented
            pressed={filters.channel === value}
            label={label}
            onClick={() => { onChange({ ...filters, channel: value }); }}
          />
        ))}
      </div>
      <Toggle
        pressed={filters.historical}
        label="Versions historiques"
        onClick={() => { onChange({ ...filters, historical: !filters.historical }); }}
      />
      <Toggle
        pressed={filters.paperOnly}
        label="Paper uniquement"
        disabled={!paperKnown}
        onClick={() => { onChange({ ...filters, paperOnly: !filters.paperOnly }); }}
      />
      <label className="relative ml-auto w-full sm:w-56">
        <span className="sr-only">Rechercher une version</span>
        <Search className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
        <input
          type="search"
          value={filters.search}
          maxLength={64}
          placeholder="Rechercher (ex. 1.21)"
          onChange={(event) => { onChange({ ...filters, search: event.target.value }); }}
          className="h-9 w-full rounded-md border bg-transparent pr-3 pl-8 text-sm outline-none placeholder:text-muted-foreground focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50"
        />
      </label>
    </div>
  );
}
