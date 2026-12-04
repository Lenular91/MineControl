import type { components } from "@/api/schema";

type ErrorResponse = components["schemas"]["ErrorResponse"];

const UNREACHABLE = "Le backend MineControl est injoignable.";
const GATEWAY_ERRORS = new Set([502, 503, 504]);

/** An API failure, carrying the backend's stable error code. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

function isErrorResponse(body: unknown): body is ErrorResponse {
  if (typeof body !== "object" || body === null || !("error" in body)) return false;
  const error: unknown = body.error;
  return typeof error === "object" && error !== null && "code" in error && "message" in error;
}

type ApiPath = `/api/${string}`;

async function request(path: ApiPath, init: RequestInit): Promise<Response> {
  try {
    return await fetch(path, init);
  } catch (cause) {
    if (cause instanceof DOMException && cause.name === "AbortError") throw cause;
    throw new ApiError(0, "network_error", UNREACHABLE);
  }
}

/** GET a JSON resource from the backend (same origin, proxied by Vite in development). */
export async function getJson<T>(path: ApiPath, signal?: AbortSignal): Promise<T> {
  const response = await request(path, {
    headers: { Accept: "application/json" },
    signal: signal ?? null,
  });
  return readBody<T>(response);
}

/** POST or DELETE on the backend; resolves to undefined for 204 No Content. */
export async function sendJson<T = undefined>(
  method: "POST" | "DELETE",
  path: ApiPath,
  payload?: unknown,
): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" };
  if (payload !== undefined) headers["Content-Type"] = "application/json";
  const response = await request(path, {
    method,
    headers,
    body: payload === undefined ? null : JSON.stringify(payload),
  });
  if (response.status === 204) return undefined as T;
  return readBody<T>(response);
}

async function readBody<T>(response: Response): Promise<T> {
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    if (isErrorResponse(body)) {
      throw new ApiError(response.status, body.error.code, body.error.message);
    }
    if (GATEWAY_ERRORS.has(response.status)) {
      // The Vite proxy (development) answers by itself when the backend is down.
      throw new ApiError(response.status, "network_error", UNREACHABLE);
    }
    throw new ApiError(response.status, "http_error", `Erreur HTTP ${String(response.status)}`);
  }
  return body as T;
}

/** French messages for backend error codes whose message is meant for developers. */
const MESSAGES: Readonly<Record<string, string>> = {
  source_unreachable: "La source distante (Mojang, Paper ou Adoptium) est injoignable et aucune copie n'est en cache. Vérifiez la connexion.",
  source_invalid: "Une source distante a envoyé une réponse inattendue.",
  version_not_found: "Cette version de Minecraft n'existe pas ou n'a pas de serveur.",
  java_not_lts: "MineControl n'installe que les versions LTS de Java.",
  java_not_available: "Adoptium ne publie pas cette version de Java pour cette machine.",
  install_not_found: "Cette installation n'existe plus (le backend a peut-être redémarré).",
  install_failed: "L'installation a échoué de façon inattendue.",
  checksum_mismatch: "Le fichier téléchargé est corrompu (empreinte SHA-256 incorrecte).",
  package_invalid: "L'archive téléchargée est invalide.",
  not_enough_space: "Espace disque insuffisant pour installer Java.",
  runtime_not_found: "Ce Java n'est plus installé.",
  runtime_in_use: "Ce Java est en cours d'utilisation : arrêtez d'abord les serveurs qui l'utilisent.",
  confirmation_mismatch: "La confirmation ne correspond pas à ce Java.",
};

/** French message for a backend error code, or the backend's own message. */
export function codeMessage(code: string, fallback: string): string {
  return MESSAGES[code] ?? fallback;
}

/** User-facing message for any error thrown by a query. */
export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return codeMessage(error.code, error.message);
  return "Une erreur inattendue est survenue.";
}
