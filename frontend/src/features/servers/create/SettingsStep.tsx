import { rosterIssue } from "./fkFormat";
import { FkLineup } from "./FkLineup";
import { useId } from "react";

import { Input, NativeSelect } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  FK_MAX_PLAYERS,
  FK_MIN_PLAYERS,
  fkBorderSide,
  MAX_NAME,
  MAX_PLAYERS,
  MAX_PORT,
  MEMORY_STEP_MB,
  MIN_MEMORY_MB,
  MIN_PORT,
  type Difficulty,
  type GameMode,
  type JvmProfile,
  type ServerForm,
  type SettingsErrors,
  type SettingsField,
} from "@/features/servers/create/form";
import { MotdEditor } from "@/features/servers/identity/MotdEditor";
import { formatMegabytes } from "@/lib/format";
import { DIFFICULTY_LABELS, GAMEMODE_LABELS, JVM_PROFILE_HINTS, JVM_PROFILE_LABELS } from "@/lib/labels";

interface FieldProps {
  label: string;
  hint?: string | undefined;
  error?: string | undefined;
  className?: string;
  children: (props: { id: string; "aria-invalid": boolean; "aria-describedby": string | undefined }) => React.ReactNode;
}

/** A labelled field whose hint, or error once shown, is announced with it. */
function Field({ label, hint, error, className, children }: FieldProps) {
  const id = useId();
  const noteId = `${id}-note`;
  const note = error ?? hint;
  return (
    <div className={className}>
      <Label htmlFor={id} className="mb-2">
        {label}
      </Label>
      {children({ id, "aria-invalid": error !== undefined, "aria-describedby": note ? noteId : undefined })}
      {note && (
        <p id={noteId} className={error ? "mt-1.5 text-xs text-destructive" : "mt-1.5 text-xs text-muted-foreground"}>
          {note}
        </p>
      )}
    </div>
  );
}

interface SettingsStepProps {
  form: ServerForm;
  errors: SettingsErrors;
  /** Errors are shown once the user tried to go on, or left the field. */
  shown: ReadonlySet<SettingsField>;
  systemMemoryMb: number;
  onChange: (changes: Partial<ServerForm>) => void;
  onBlur: (field: SettingsField) => void;
  /** The server's icon, shown in the MOTD's preview. */
  iconUrl?: string | null | undefined;
}

export function SettingsStep({ form, errors, shown, systemMemoryMb, onChange, onBlur, iconUrl }: SettingsStepProps) {
  const error = (field: SettingsField) => (shown.has(field) ? errors[field] : undefined);
  const number = (field: "memoryMinMb" | "memoryMaxMb" | "port" | "maxPlayers") => ({
    type: "number",
    inputMode: "numeric" as const,
    value: Number.isNaN(form[field]) ? "" : String(form[field]),
    onChange: (event: React.ChangeEvent<HTMLInputElement>) => {
      onChange({ [field]: event.target.value === "" ? Number.NaN : Number(event.target.value) });
    },
    onBlur: () => {
      onBlur(field);
    },
  });

  return (
    <div className="grid gap-5 sm:grid-cols-2">
      <Field label="Nom du serveur" error={error("name")} className="sm:col-span-2">
        {(props) => (
          <Input
            {...props}
            value={form.name}
            maxLength={MAX_NAME}
            autoComplete="off"
            placeholder="Ex. : Survie entre amis"
            onChange={(event) => {
              onChange({ name: event.target.value });
            }}
            onBlur={() => {
              onBlur("name");
            }}
          />
        )}
      </Field>

      <Field
        label="Mémoire minimale (Mo)"
        error={error("memoryMinMb")}
        hint={Number.isNaN(form.memoryMinMb) ? undefined : formatMegabytes(form.memoryMinMb)}
      >
        {(props) => <Input {...props} {...number("memoryMinMb")} min={MIN_MEMORY_MB} step={MEMORY_STEP_MB} />}
      </Field>
      <Field
        label="Mémoire maximale (Mo)"
        error={error("memoryMaxMb")}
        hint={`Mémoire de la machine : ${formatMegabytes(systemMemoryMb)}`}
      >
        {(props) => (
          <Input {...props} {...number("memoryMaxMb")} min={MIN_MEMORY_MB} max={systemMemoryMb} step={MEMORY_STEP_MB} />
        )}
      </Field>

      <Field
        label="Port"
        error={error("port")}
        hint="25565 est le port par défaut de Minecraft. Chaque serveur doit avoir le sien."
      >
        {(props) => <Input {...props} {...number("port")} min={MIN_PORT} max={MAX_PORT} />}
      </Field>
      {form.fk ? (
        <ExpectedPlayersField form={form} fk={form.fk} error={error("expectedPlayers") === rosterIssue(form.fk) ? undefined : error("expectedPlayers")} onChange={onChange} onBlur={onBlur} />
      ) : (
        <Field label="Joueurs maximum" error={error("maxPlayers")}>
          {(props) => <Input {...props} {...number("maxPlayers")} min={1} max={MAX_PLAYERS} />}
        </Field>
      )}

      {form.fk && <FkLineup fk={form.fk} version={form.minecraftVersion} change={(fk) => { onChange({ fk }); }} />}
      <Field label="Mode de jeu">
        {(props) => (
          <NativeSelect
            {...props}
            value={form.gamemode}
            onChange={(event) => {
              onChange({ gamemode: event.target.value as GameMode });
            }}
          >
            {Object.entries(GAMEMODE_LABELS).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </NativeSelect>
        )}
      </Field>
      <Field label="Difficulté">
        {(props) => (
          <NativeSelect
            {...props}
            value={form.difficulty}
            onChange={(event) => {
              onChange({ difficulty: event.target.value as Difficulty });
            }}
          >
            {Object.entries(DIFFICULTY_LABELS).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </NativeSelect>
        )}
      </Field>

      <Field label="Options Java" hint={JVM_PROFILE_HINTS[form.jvmProfile]} className="sm:col-span-2">
        {(props) => (
          <NativeSelect
            {...props}
            value={form.jvmProfile}
            onChange={(event) => {
              onChange({ jvmProfile: event.target.value as JvmProfile });
            }}
          >
            {Object.entries(JVM_PROFILE_LABELS).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </NativeSelect>
        )}
      </Field>

      <Field
        label="Message d'accueil (MOTD)"
        error={error("motd")}
        hint="Affiché sous le nom du serveur dans la liste Multijoueur du jeu."
        className="sm:col-span-2"
      >
        {(props) => (
          <MotdEditor
            inputProps={props}
            value={form.motd}
            serverName={form.name}
            maxPlayers={form.maxPlayers}
            iconUrl={iconUrl}
            onChange={(motd) => {
              onChange({ motd });
            }}
            onBlur={() => {
              onBlur("motd");
            }}
          />
        )}
      </Field>
    </div>
  );
}

interface ExpectedPlayersProps {
  form: ServerForm;
  fk: NonNullable<ServerForm["fk"]>;
  error: string | undefined;
  onChange: (changes: Partial<ServerForm>) => void;
  onBlur: (field: SettingsField) => void;
}

/** Fallen Kingdom: the expected players set the map's size and the server's slots. */
function ExpectedPlayersField({ form, fk, error, onChange, onBlur }: ExpectedPlayersProps) {
  const players = fk.expectedPlayers;
  const valid = Number.isInteger(players) && players >= FK_MIN_PLAYERS && players <= FK_MAX_PLAYERS;
  const side = fkBorderSide(players);
  return (
    <Field
      label="Joueurs prévus"
      error={error}
      hint={fk.map ? "La bordure sera réglée après import de la carte." : valid ? `Carte de ${String(side)} × ${String(side)} blocs. Modifiable à tout moment.` : undefined}
    >
      {(props) => (
        <Input
          {...props}
          type="number"
          inputMode="numeric"
          min={FK_MIN_PLAYERS}
          max={FK_MAX_PLAYERS}
          value={Number.isNaN(players) ? "" : String(players)}
          onChange={(event) => {
            const value = event.target.value === "" ? Number.NaN : Number(event.target.value);
            const count = Number.isInteger(value) && value >= 2 ? Math.min(value, fk.count) : fk.count;
            onChange({ fk: { ...fk, expectedPlayers: value, count, seats: count === fk.count ? fk.seats : [] }, maxPlayers: Number.isNaN(value) ? form.maxPlayers : value });
          }}
          onBlur={() => {
            onBlur("expectedPlayers");
          }}
        />
      )}
    </Field>
  );
}
