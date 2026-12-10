import { CheckCircle2, ImageIcon, Save, Trash2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router";

import { errorMessage } from "@/api/client";
import { serverIconUrl, useDeleteIcon, useUploadIcon, type ServerItem } from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { IconPicker } from "@/features/servers/identity/IconPicker";
import { TAB_PARAM } from "@/features/servers/serverTabs";

/** The icon friends see in Minecraft's multiplayer list (ADR 0040). */
export function ServerIconCard({ server }: { server: ServerItem }) {
  const [picture, setPicture] = useState<Blob | null>(null);
  const [picker, setPicker] = useState(0); // a new key empties the picker once saved
  const upload = useUploadIcon(server.id);
  const remove = useDeleteIcon(server.id);
  const current = serverIconUrl(server);

  return (
    <Card className="gap-4 py-5">
      <CardHeader className="px-5">
        <CardTitle className="flex items-center gap-2 text-base">
          <ImageIcon className="size-4 text-primary" aria-hidden />
          Icône du serveur
        </CardTitle>
        <CardDescription>
          Affichée à côté du nom dans la liste Multijoueur de Minecraft, et ici dans MineControl.
          {server.running && " Une nouvelle icône sera visible dans Minecraft au prochain démarrage du serveur."}
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4 px-5">
        {current && (
          <div className="flex items-center gap-3">
            <img src={current} alt="Icône actuelle" className="size-16 rounded-sm border [image-rendering:pixelated]" />
            <Button
              type="button"
              size="sm"
              variant="ghost"
              disabled={remove.isPending}
              onClick={() => {
                remove.mutate();
              }}
            >
              <Trash2 />
              Retirer l'icône
            </Button>
          </div>
        )}
        <IconPicker
          key={picker}
          onChange={(next) => {
            setPicture(next);
            upload.reset();
          }}
        />
        {picture && (
          <Button
            type="button"
            size="sm"
            disabled={upload.isPending}
            onClick={() => {
              upload.mutate(picture, {
                onSuccess: () => {
                  setPicture(null);
                  setPicker((value) => value + 1);
                },
              });
            }}
          >
            <Save />
            Enregistrer l'icône
          </Button>
        )}
        {upload.isSuccess && (
          <p role="status" className="flex items-center gap-2 text-sm">
            <CheckCircle2 className="size-4 text-success" aria-hidden />
            Icône enregistrée.
          </p>
        )}
        {upload.isError && <ErrorState title="Icône non enregistrée" error={upload.error} />}
        {remove.isError && <ErrorState title="Icône non retirée" error={remove.error} />}
      </CardContent>
    </Card>
  );
}

/** After the wizard's creation: the icon chosen is sent; a failure never undoes the server. */
export function PendingIcon({ server, picture }: { server: ServerItem; picture: Blob }) {
  const upload = useUploadIcon(server.id);
  const sent = useRef(false);
  const { mutate } = upload;
  useEffect(() => {
    if (sent.current) return; // once, even when React runs effects twice
    sent.current = true;
    mutate(picture);
  }, [mutate, picture]);
  if (!upload.isError) return null;
  return (
    <p role="alert" className="text-sm text-destructive">
      L'icône n'a pas pu être enregistrée ({errorMessage(upload.error)}). Vous pourrez la choisir dans les{" "}
      <Link className="underline underline-offset-2" to={`/servers/${server.id}?${TAB_PARAM}=reglages`}>
        Réglages du serveur
      </Link>
      .
    </p>
  );
}
