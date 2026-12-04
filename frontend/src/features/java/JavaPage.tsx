import { CloudOff, Coffee } from "lucide-react";

import { useJava } from "@/api/queries";
import { EmptyState } from "@/components/states/EmptyState";
import { ErrorState } from "@/components/states/ErrorState";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Skeleton } from "@/components/ui/skeleton";
import { AvailableJavaList } from "@/features/java/AvailableJavaList";
import { DetectedJavaList } from "@/features/java/DetectedJavaList";
import { RuntimeList } from "@/features/java/RuntimeList";

function Section({ title, description, children }: { title: string; description: string; children: React.ReactNode }) {
  return (
    <section className="space-y-3">
      <div>
        <h2 className="text-lg font-semibold">{title}</h2>
        <p className="text-sm text-muted-foreground">{description}</p>
      </div>
      {children}
    </section>
  );
}

export function JavaPage() {
  const java = useJava();

  let content: React.ReactNode;
  if (java.isPending) {
    content = (
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3" aria-busy="true" aria-label="Chargement">
        {Array.from({ length: 3 }, (_, index) => (
          <Skeleton key={index} className="h-36 w-full" />
        ))}
      </div>
    );
  } else if (!java.data) {
    content = (
      <ErrorState title="Impossible de charger Java" error={java.error} onRetry={() => void java.refetch()} />
    );
  } else {
    const { runtimes, available, adoptium_available, detected, installs } = java.data;
    content = (
      <div className="space-y-8">
        <Section
          title="Versions disponibles"
          description="Environnements Temurin LTS (Adoptium), téléchargés et vérifiés par MineControl."
        >
          {adoptium_available ? (
            <AvailableJavaList available={available} installs={installs} />
          ) : (
            <Alert>
              <CloudOff className="text-warning" />
              <AlertTitle>Adoptium injoignable</AlertTitle>
              <AlertDescription>
                Impossible de connaître les versions de Java installables pour le moment.
              </AlertDescription>
            </Alert>
          )}
        </Section>
        <Section
          title="Installés par MineControl"
          description="Les seuls Java utilisés par les serveurs."
        >
          {runtimes.length === 0 ? (
            <EmptyState icon={Coffee} title="Aucun Java installé">
              Installez la version demandée par vos serveurs ci-dessus.
            </EmptyState>
          ) : (
            <RuntimeList runtimes={runtimes} />
          )}
        </Section>
        <Section
          title="Détectés sur la machine"
          description="Pour information : MineControl ne les utilise pas et ne les modifie jamais."
        >
          <DetectedJavaList detected={detected} />
        </Section>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Java</h1>
        <p className="text-sm text-muted-foreground">
          Environnements d'exécution Java nécessaires aux serveurs Minecraft.
        </p>
      </div>
      {content}
    </div>
  );
}
