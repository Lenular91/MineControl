import { TriangleAlert, X } from "lucide-react";
import { useEffect, useRef } from "react";
import { Link } from "react-router";

import { useCatalogVersion, type CatalogVersionDetail, type JavaRequirement } from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { formatBytes, formatDate } from "@/lib/format";
import {
  CHANNEL_LABELS,
  PAPER_AVAILABILITY_LABELS,
  PAPER_SUPPORT_LABELS,
  VERSION_WARNINGS,
} from "@/lib/labels";

function Rows({ rows }: { rows: readonly [string, string][] }) {
  return (
    <dl className="grid gap-2 text-sm">
      {rows.map(([label, value]) => (
        <div key={label} className="flex justify-between gap-4">
          <dt className="text-muted-foreground">{label}</dt>
          <dd className="text-right font-medium">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="space-y-2">
      <h3 className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">{title}</h3>
      {children}
    </section>
  );
}

/** "Java 21 : installé" or "à installer", with a link to the Java page. */
function JavaRow({ label, java }: { label: string; java: JavaRequirement }) {
  let status: React.ReactNode;
  if (java.recommended === null) {
    status = <span className="text-destructive">aucun Java LTS compatible</span>;
  } else if (java.runtime_id !== null) {
    status = (
      <>
        Java {java.recommended} : <span className="text-success">installé</span>
      </>
    );
  } else {
    status = (
      <>
        Java {java.recommended} :{" "}
        <Link to="/java" className="text-primary underline-offset-4 hover:underline">
          à installer
        </Link>
      </>
    );
  }
  return (
    <div className="flex justify-between gap-4">
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="text-right font-medium">{status}</dd>
    </div>
  );
}

function DetailBody({ detail }: { detail: CatalogVersionDetail }) {
  const { version, vanilla, paper } = detail;
  const paperRows: [string, string][] = [["Disponibilité", PAPER_AVAILABILITY_LABELS[paper.availability]]];
  if (paper.support) paperRows.push(["Support", PAPER_SUPPORT_LABELS[paper.support]]);
  if (paper.build) {
    paperRows.push(
      ["Dernier build stable", `n° ${String(paper.build.number)} du ${formatDate(new Date(paper.build.published_at))}`],
      ["Taille", formatBytes(paper.build.size)],
    );
  }
  if (paper.java_minimum !== null) paperRows.push(["Java minimum (Paper)", String(paper.java_minimum)]);

  return (
    <div className="space-y-5">
      {detail.warnings.map((warning) => (
        <Alert key={warning}>
          <TriangleAlert className="text-warning" />
          <AlertTitle>{VERSION_WARNINGS[warning].title}</AlertTitle>
          <AlertDescription>{VERSION_WARNINGS[warning].text}</AlertDescription>
        </Alert>
      ))}
      <Section title="Version">
        <Rows
          rows={[
            ["Type", CHANNEL_LABELS[version.channel]],
            ["Sortie", formatDate(new Date(version.released_at))],
            ["Java requis", String(detail.java.required)],
          ]}
        />
      </Section>
      <Section title="Java utilisé">
        <dl className="grid gap-2 text-sm">
          <JavaRow label="Vanilla" java={detail.java} />
          {detail.paper_java && <JavaRow label="Paper" java={detail.paper_java} />}
        </dl>
      </Section>
      <Section title="Serveur Vanilla (Mojang)">
        <Rows
          rows={
            vanilla.available && vanilla.size !== null
              ? [["Disponibilité", "Disponible"], ["Taille", formatBytes(vanilla.size)]]
              : [["Disponibilité", "Mojang ne publie pas de serveur"]]
          }
        />
      </Section>
      <Section title="Serveur Paper">
        <Rows rows={paperRows} />
      </Section>
    </div>
  );
}

const SIDE_BY_SIDE = "(min-width: 80rem)"; // Tailwind xl

interface VersionDetailProps {
  versionId: string;
  onClose: () => void;
}

export function VersionDetail({ versionId, onClose }: VersionDetailProps) {
  const detail = useCatalogVersion(versionId);
  const card = useRef<HTMLDivElement>(null);

  // Below the xl breakpoint the detail sits under the list: bring it into view.
  useEffect(() => {
    if (!window.matchMedia(SIDE_BY_SIDE).matches) {
      card.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }, [versionId]);

  return (
    <Card ref={card} className="scroll-mt-20" aria-label={`Détail de la version ${versionId}`} role="region">
      <CardHeader className="flex flex-row items-center justify-between gap-2">
        <CardTitle className="truncate">Minecraft {versionId}</CardTitle>
        <Button variant="ghost" size="icon-sm" aria-label="Fermer le détail" onClick={onClose}>
          <X />
        </Button>
      </CardHeader>
      <CardContent>
        {detail.isPending ? (
          <div className="space-y-3" aria-busy="true" aria-label="Chargement">
            <Skeleton className="h-5 w-full" />
            <Skeleton className="h-5 w-4/5" />
            <Skeleton className="h-5 w-3/5" />
          </div>
        ) : detail.data ? (
          <DetailBody detail={detail.data} />
        ) : (
          <ErrorState
            title="Impossible de charger cette version"
            error={detail.error}
            onRetry={() => void detail.refetch()}
          />
        )}
      </CardContent>
    </Card>
  );
}
