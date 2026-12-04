import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

// Placeholder until the application shell and dashboard (Phase 1, step 6).
export default function App() {
  return (
    <main className="grid min-h-svh place-items-center p-6">
      <Card className="w-full max-w-md shadow-glow">
        <CardHeader>
          <CardTitle className="text-2xl">
            Mine<span className="text-primary">Control</span>
          </CardTitle>
          <CardDescription>Interface en cours de construction.</CardDescription>
        </CardHeader>
      </Card>
    </main>
  );
}
