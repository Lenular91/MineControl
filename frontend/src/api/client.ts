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

/** GET a JSON resource from the backend (same origin, proxied by Vite in development). */
export async function getJson<T>(path: `/api/${string}`, signal?: AbortSignal): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, { headers: { Accept: "application/json" }, signal: signal ?? null });
  } catch (cause) {
    if (cause instanceof DOMException && cause.name === "AbortError") throw cause;
    throw new ApiError(0, "network_error", UNREACHABLE);
  }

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
  source_unreachable: "Mojang ou Paper est injoignable et aucune copie n'est en cache. Vérifiez la connexion.",
  source_invalid: "Mojang ou Paper a envoyé une réponse inattendue.",
  version_not_found: "Cette version de Minecraft n'existe pas ou n'a pas de serveur.",
};

/** User-facing message for any error thrown by a query. */
export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return MESSAGES[error.code] ?? error.message;
  return "Une erreur inattendue est survenue.";
}
