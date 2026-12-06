import { useState } from "react";

import { cn } from "@/lib/utils";

/**
 * A plugin's icon, served by Modrinth's or Hangar's CDN (the backend keeps no
 * other URL). Loaded only when shown, without telling the CDN which page asked;
 * the first letter of the name stands in when there is none or it fails.
 */
export function PluginIcon({ name, url, className }: { name: string; url: string | null; className?: string | undefined }) {
  const [failed, setFailed] = useState<string | null>(null);
  const box = cn("flex size-11 shrink-0 items-center justify-center overflow-hidden rounded-lg", className);
  if (url && failed !== url) {
    return (
      <img
        src={url}
        alt=""
        loading="lazy"
        decoding="async"
        referrerPolicy="no-referrer"
        className={cn(box, "bg-accent object-cover")}
        onError={() => {
          setFailed(url);
        }}
      />
    );
  }
  return (
    <span className={cn(box, "bg-accent text-lg font-semibold text-primary")} aria-hidden>
      {name.charAt(0).toUpperCase()}
    </span>
  );
}
