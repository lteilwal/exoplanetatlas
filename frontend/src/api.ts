
/**
 * Typed API Client for Exoplanet Atlas.
 */
import {
  AIChatResponse,
  AIProviderId,
  AIProvidersResponse,
  CatalogFilterParams,
  PaginatedResponse,
  PlanetDetail,
  PlanetSummary,
  StatsResponse,
  SystemDetail,
  SystemSummary,
} from "./types";

const API_BASE = import.meta.env.VITE_API_URL || "/api/v1";

function buildQueryString(params: Record<string, any>): string {
  const query = new URLSearchParams();

  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") {
      query.append(key, String(value));
    }
  }

  const str = query.toString();
  return str ? `?${str}` : "";
}

async function request<T>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  const response = await fetch(`${API_BASE}${endpoint}`, {
    ...options,
    headers: {
      Accept: "application/json",
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
  });

  if (!response.ok) {
    const errorBody = await response.text();
    let message = `API request failed with status ${response.status}`;

    try {
      const parsed = JSON.parse(errorBody);
      if (parsed.detail) {
        message =
          typeof parsed.detail === "string"
            ? parsed.detail
            : JSON.stringify(parsed.detail);
      }
    } catch {
      // Keep the fallback message.
    }

    throw new Error(message);
  }

  return response.json() as Promise<T>;
}

export const api = {
  async getStats(): Promise<StatsResponse> {
    return request<StatsResponse>("/stats");
  },

  async getPlanets(
    params: CatalogFilterParams = {}
  ): Promise<PaginatedResponse<PlanetSummary>> {
    const qs = buildQueryString(params);
    return request<PaginatedResponse<PlanetSummary>>(`/planets${qs}`);
  },

  async getPlanet(idOrName: string): Promise<PlanetDetail> {
    const encoded = encodeURIComponent(idOrName.trim());
    return request<PlanetDetail>(`/planets/${encoded}`);
  },

  async chatAi(
    message: string,
    planetName: string,
    provider?: AIProviderId
  ): Promise<AIChatResponse> {
    return request<AIChatResponse>("/ai/chat", {
      method: "POST",
      body: JSON.stringify({
        message,
        planet_name: planetName,
        ...(provider ? { provider } : {}),
      }),
    });
  },

  async getAiProviders(): Promise<AIProvidersResponse> {
    return request<AIProvidersResponse>("/ai/providers");
  },

  async getSystems(
    params: {
      page?: number;
      page_size?: number;
      search?: string;
      min_planets?: number;
      max_distance_pc?: number;
      is_circumbinary?: boolean;
      sort_by?: string;
      order?: "asc" | "desc";
    } = {}
  ): Promise<PaginatedResponse<SystemSummary>> {
    const qs = buildQueryString(params);
    return request<PaginatedResponse<SystemSummary>>(`/systems${qs}`);
  },

  async getSystem(idOrName: string): Promise<SystemDetail> {
    const encoded = encodeURIComponent(idOrName.trim());
    return request<SystemDetail>(`/systems/${encoded}`);
  },

  // Uniformly random planet: pick a random position in the whole catalog (page_size=1).
  async randomPlanetName(): Promise<string | null> {
    const first = await this.getPlanets({ page: 1, page_size: 1 });
    if (first.total === 0) return null;
    const pick = Math.floor(Math.random() * first.total) + 1;
    const res = await this.getPlanets({ page: pick, page_size: 1 });
    return res.items[0]?.name ?? null;
  },
};
