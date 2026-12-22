import { LogIn } from "lucide-react";
import { useState, type SyntheticEvent } from "react";

import { ApiError } from "@/api/client";
import { useRemoteLogin } from "@/api/queries";
import { MineControlLogo } from "@/components/brand/MineControlLogo";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { usePreferences } from "@/features/preferences/preferences";

/** Shown instead of the interface to a device that reached MineControl remotely, signed out. */
export function LoginPage() {
  const [password, setPassword] = useState("");
  const [remember, setRemember] = useState(true);
  const { prefs: { theme } } = usePreferences();
  const login = useRemoteLogin();

  function submit(event: SyntheticEvent) {
    event.preventDefault();
    if (password) login.mutate({ password, remember });
  }

  const error = login.error;
  const locked = error instanceof ApiError && error.code === "remote_locked";

  return (
    <main className="flex min-h-svh items-center justify-center p-4">
      <Card className="w-full max-w-sm overflow-hidden pt-0">
        <img alt="" src={`/themes/${theme}.png`}
          className="h-36 w-full object-cover [image-rendering:pixelated] [mask-image:linear-gradient(to_bottom,black_50%,transparent)]" />
        <CardHeader className="relative -mt-14 text-center">
          <MineControlLogo className="mx-auto size-12" />
          <CardTitle>
            <h1 className="font-brand text-2xl font-bold">
              Mine<span className="text-primary">Control</span>
            </h1>
          </CardTitle>
          <p className="text-sm text-muted-foreground">Accès à distance : entrez votre mot de passe.</p>
        </CardHeader>
        <CardContent>
          <form className="space-y-4" onSubmit={submit}>
            <div className="space-y-2">
              <Label htmlFor="remote-password">Mot de passe</Label>
              <Input
                id="remote-password"
                type="password"
                autoComplete="current-password"
                autoFocus
                value={password}
                onChange={(event) => {
                  setPassword(event.target.value);
                }}
              />
            </div>
            <label className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                className="size-4"
                checked={remember}
                onChange={(event) => {
                  setRemember(event.target.checked);
                }}
              />
              Rester connecté (30 jours)
            </label>
            {error && (
              <ErrorState title={locked ? "Trop d'essais" : "Connexion refusée"} error={error} />
            )}
            <Button type="submit" className="w-full" disabled={!password || login.isPending}>
              <LogIn />
              Se connecter
            </Button>
          </form>
        </CardContent>
      </Card>
    </main>
  );
}
