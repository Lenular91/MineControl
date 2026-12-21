import { Megaphone, Send } from "lucide-react";
import { useState } from "react";

import type { FkView, ServerItem } from "@/api/queries";
import { useFkAutomatic, useFkChat, type FkMessage } from "@/api/queries/fallenKingdom";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, NativeSelect } from "@/components/ui/input";
import { TIMELINE } from "./fkLabels";

const tones = { gold: "Or", aqua: "Aqua", red: "Rouge" };
const colors = { gold: "text-amber-300", aqua: "text-cyan-300", red: "text-red-300" };
const validText = (text: string) => /^[a-zA-ZÀ-ÖØ-öø-ÿ0-9 _.,!?%():+'’-]{1,180}$/u.test(text.trim());
interface Props { server: ServerItem; view: FkView; dirty: boolean }

export function FkEvents({ server, view, dirty }: Props) {
  const post = useFkChat(server.id);
  const automatic = useFkAutomatic(server.id);
  const [text, setText] = useState("");
  const [tone, setTone] = useState<FkMessage["tone"]>("gold");
  const calendar = TIMELINE.some(({ rule }) => rule in view.rules);
  const offline = server.status !== "running";
  return (
    <div className="space-y-3">
      <Card>
        <CardHeader><CardTitle className="flex items-center gap-2"><Megaphone className="size-4 text-primary" />Annonces en jeu</CardTitle></CardHeader>
        <CardContent className="space-y-3 text-sm">
          <div className="flex flex-wrap gap-2">
            <Input placeholder="Message à tous les joueurs…" aria-label="Annonce à tous" maxLength={180} value={text}
              className="min-w-0 flex-1 basis-60" onChange={(e) => { setText(e.target.value); post.reset(); }} disabled={post.isPending} />
            <NativeSelect className="w-24" aria-label="Couleur du préfixe" value={tone}
              onChange={(e) => { setTone(e.target.value as FkMessage["tone"]); }}>
              {Object.entries(tones).map(([id, label]) => <option key={id} value={id}>{label}</option>)}
            </NativeSelect>
            <Button size="sm" disabled={offline || post.isPending || !validText(text)}
              onClick={() => { post.mutate({ text: text.trim(), tone }, { onSuccess: () => { setText(""); } }); }}>
              <Send />Envoyer l’annonce
            </Button>
          </div>
          {text && <p className="rounded-lg bg-black/70 p-3 font-mono text-white"><strong className={colors[tone]}>[FK]</strong> {text}</p>}
          {text && !validText(text) && <p className="text-warning">Utilisez du texte simple avec une ponctuation courante.</p>}
          {post.isSuccess && <p role="status" className="text-primary">Annonce envoyée à la console.</p>}
          {post.error && <ErrorState title="Annonce non envoyée" error={post.error} />}
          <div className="border-t pt-3">
            <label className="flex items-center gap-2 font-medium">
              <input type="checkbox" className="size-4 accent-primary" checked={automatic.isPending ? automatic.variables : view.automatic} aria-busy={automatic.isPending} disabled={offline || dirty || automatic.isPending || (!calendar && !view.automatic)}
                onChange={(e) => { automatic.mutate(e.target.checked); }} />
              Annoncer les étapes du calendrier
            </label>
            <p className="mt-1 text-xs text-muted-foreground">PvP, assauts, Nether et End selon les règles enregistrées et le jour observé. La sauvegarde du plugin peut retarder l’annonce. À réactiver après chaque démarrage du serveur.</p>
          </div>
          {!calendar && <p className="text-xs text-warning">Dans Règles, choisissez un modèle ou définissez les jours à annoncer.</p>}
          {automatic.error && <ErrorState title="Calendrier non modifié" error={automatic.error} />}
          {offline && <p className="text-xs text-warning">Démarrez le serveur pour diffuser des annonces.</p>}
        </CardContent>
      </Card>
    </div>
  );
}
