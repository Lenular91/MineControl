import { Crown, Plus, X } from "lucide-react";
import { useId, useState } from "react";

import { useSaveTitles, type Evening, type ServerItem } from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

import { titlesProblem, withAdmin, type Titles } from "./titles";

/** Who carries « Fondateur » and « Admin » before their name in game (ADR 0072). */
export function TitlesCard({ server, view }: { server: ServerItem; view: Evening }) {
  const id = useId();
  const save = useSaveTitles(server.id);
  const [draft, setDraft] = useState<Titles | null>(null); // null: as saved
  const [admin, setAdmin] = useState("");
  const titles = draft ?? { founder: view.founder, admins: view.admins };
  const problem = titlesProblem(titles);
  const added = withAdmin(titles, admin);

  const change = (value: Titles) => {
    save.reset();
    setDraft(value);
  };
  const add = () => {
    if (!added) return;
    change(added);
    setAdmin("");
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Crown className="size-4 text-primary" aria-hidden />
          Titres
        </CardTitle>
      </CardHeader>
      <CardContent>
        <form
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            save.mutate(titles, { onSuccess: () => { setDraft(null); } });
          }}
        >
          <p className="text-sm text-muted-foreground">
            Affichés devant le pseudo dans le chat, au-dessus de la tête et dans la liste des joueurs. Visibles au hub et
            dans les jeux sans équipe ni rôle secret. Le fondateur a aussi un menu dans le jeu (<code>/fondateur</code>) pour
            mener la soirée ; le titre d’admin ne donne aucun droit.
          </p>
          <datalist id={`${id}-players`}>
            {view.known_players.map((name) => <option key={name} value={name} />)}
          </datalist>
          <div className="grid gap-4 @min-[34rem]/evening:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor={`${id}-founder`}>♛ Fondateur</Label>
              <Input
                id={`${id}-founder`}
                list={`${id}-players`}
                value={titles.founder ?? ""}
                maxLength={16}
                placeholder="Pseudo Minecraft"
                onChange={(event) => { change({ ...titles, founder: event.target.value.trim() || null }); }}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor={`${id}-admin`}>✿ Admins</Label>
              <div className="flex gap-2">
                <Input
                  id={`${id}-admin`}
                  list={`${id}-players`}
                  value={admin}
                  maxLength={16}
                  placeholder="Pseudo Minecraft"
                  onChange={(event) => { setAdmin(event.target.value.trim()); }}
                  onKeyDown={(event) => {
                    if (event.key !== "Enter" || !admin) return;
                    event.preventDefault();
                    add();
                  }}
                />
                <Button type="button" variant="outline" disabled={!added} onClick={add}>
                  <Plus aria-hidden />
                  Ajouter
                </Button>
              </div>
              {titles.admins.length > 0 && (
                <ul className="flex flex-wrap gap-2 pt-1" aria-label="Admins">
                  {titles.admins.map((name) => (
                    <li key={name} className="flex items-center gap-1 rounded-md border pl-2.5 text-sm">
                      {name}
                      <Button
                        type="button"
                        size="icon-sm"
                        variant="ghost"
                        aria-label={`Retirer ${name} des admins`}
                        onClick={() => { change({ ...titles, admins: titles.admins.filter((item) => item !== name) }); }}
                      >
                        <X aria-hidden />
                      </Button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
          {problem && <p role="alert" className="text-sm text-destructive">{problem}</p>}
          {!view.titles_ready && (
            <p className="text-sm text-muted-foreground">Mettez les mini-jeux à jour pour voir les titres en jeu.</p>
          )}
          {save.isError && <ErrorState title="Titres non enregistrés" error={save.error} />}
          <div className="flex flex-wrap items-center gap-3">
            <Button type="submit" disabled={draft === null || problem !== null || save.isPending}>
              {save.isPending ? "Enregistrement…" : "Enregistrer"}
            </Button>
            {save.isSuccess && draft === null && (
              <p role="status" className="text-sm text-muted-foreground">
                {server.running ? "Titres enregistrés." : "Titres enregistrés, visibles au prochain démarrage."}
              </p>
            )}
          </div>
        </form>
      </CardContent>
    </Card>
  );
}
