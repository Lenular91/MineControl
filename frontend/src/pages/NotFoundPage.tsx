import { Compass } from "lucide-react";
import { Link } from "react-router";

import { EmptyState } from "@/components/states/EmptyState";
import { Button } from "@/components/ui/button";

export function NotFoundPage() {
  return (
    <EmptyState icon={Compass} title="Page introuvable">
      <p>Cette adresse ne correspond à aucune page de MineControl.</p>
      <Button asChild variant="outline" size="sm" className="mt-4">
        <Link to="/">Retour au tableau de bord</Link>
      </Button>
    </EmptyState>
  );
}
