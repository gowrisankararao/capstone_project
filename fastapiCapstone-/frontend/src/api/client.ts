const API_PREFIXES = ["/auth", "/devices", "/analytics", "/alerts"];

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

type ApiRequestOptions = RequestInit & {
  token?: string | null;
  onUnauthorized?: () => void;
};

function isApiPath(path: string): boolean {
  return API_PREFIXES.some(
    (prefix) => path === prefix || path.startsWith(`${prefix}/`) || path.startsWith(`${prefix}?`),
  );
}

async function errorMessage(response: Response): Promise<string> {
  try {
    const body: unknown = await response.json();
    if (typeof body === "object" && body !== null && "detail" in body) {
      const detail = body.detail;
      if (typeof detail === "string") {
        return detail;
      }
      if (Array.isArray(detail)) {
        return detail
          .map((item) =>
            typeof item === "object" && item !== null && "msg" in item
              ? String(item.msg)
              : "Invalid field",
          )
          .join(" ");
      }
    }
  } catch {
    return `Request failed with HTTP ${response.status}.`;
  }
  return `Request failed with HTTP ${response.status}.`;
}

export async function apiRequest(
  path: string,
  options: ApiRequestOptions = {},
): Promise<Response> {
  const { token, onUnauthorized, headers, ...requestOptions } = options;
  const url = new URL(path, window.location.origin);
  const requestHeaders = new Headers(headers);
  if (
    token &&
    isApiPath(url.pathname) &&
    url.origin === window.location.origin
  ) {
    requestHeaders.set("Authorization", `Bearer ${token}`);
  }

  let response: Response;
  try {
    response = await fetch(url, { ...requestOptions, headers: requestHeaders });
  } catch (error) {
    if (error instanceof Error && error.name === "AbortError") {
      throw error;
    }
    throw new ApiError(
      "Unable to reach the NetPulse API. Check the connection and try again.",
      0,
    );
  }

  if (response.status === 401 && token) {
    onUnauthorized?.();
  }
  if (!response.ok) {
    const message = await errorMessage(response);
    throw new ApiError(
      response.status === 403
        ? "You do not have permission to perform this action."
        : message,
      response.status,
    );
  }
  return response;
}

export async function apiJson<T>(
  path: string,
  options: ApiRequestOptions = {},
): Promise<T> {
  const response = await apiRequest(path, options);
  return (await response.json()) as T;
}
