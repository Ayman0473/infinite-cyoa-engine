import type {
  LoginPayload,
  RegisterPayload,
  TokenResponse,
  User,
} from "@/types/auth";
import type { ApiErrorBody, HealthStatus } from "@/types/api";
import type { DashboardSummary } from "@/types/dashboard";
import type {
  DocumentDetail,
  DocumentSummary,
  DocumentTextCreatePayload,
} from "@/types/document";
import type {
  Entity,
  EntityDetail,
  GraphSlice,
  GraphStats,
  MergeCandidate,
  Relationship,
} from "@/types/graph";
import type { Note, NoteCreatePayload, NoteUpdatePayload } from "@/types/note";
import { useAuthStore } from "@/store/authStore";

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "/api/v1";

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function parseError(response: Response): Promise<ApiError> {
  try {
    const data = (await response.json()) as Partial<ApiErrorBody>;
    return new ApiError(
      data.detail || `Request failed with status ${response.status}`,
      response.status
    );
  } catch {
    return new ApiError(`Request failed with status ${response.status}`, response.status);
  }
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const { accessToken, logout } = useAuthStore.getState();
  const headers = new Headers(options.headers);

  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (accessToken && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${accessToken}`);
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
  });

  if (response.status === 401 && accessToken && !path.startsWith("/auth/")) {
    logout();
  }

  if (!response.ok) {
    throw await parseError(response);
  }

  return (await response.json()) as T;
}

export const authApi = {
  register: (payload: RegisterPayload) =>
    apiRequest<TokenResponse>("/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  login: (payload: LoginPayload) =>
    apiRequest<TokenResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getMe: () => apiRequest<User>("/auth/me"),

  updateMe: (fullName: string) =>
    apiRequest<User>("/auth/me", {
      method: "PATCH",
      body: JSON.stringify({ full_name: fullName }),
    }),
};

export const documentsApi = {
  list: () => apiRequest<DocumentSummary[]>("/documents"),

  get: (id: string) => apiRequest<DocumentDetail>(`/documents/${id}`),

  upload: (file: File, title?: string, sourceUrl?: string) => {
    const formData = new FormData();
    formData.append("file", file);
    if (title?.trim()) {
      formData.append("title", title.trim());
    }
    if (sourceUrl?.trim()) {
      formData.append("source_url", sourceUrl.trim());
    }
    return apiRequest<DocumentSummary>("/documents/upload", {
      method: "POST",
      body: formData,
    });
  },

  ingestText: (payload: DocumentTextCreatePayload) =>
    apiRequest<DocumentSummary>("/documents/text", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  retry: (id: string) =>
    apiRequest<DocumentSummary>(`/documents/${id}/retry`, {
      method: "POST",
    }),

  delete: (id: string) =>
    apiRequest<{ detail: string }>(`/documents/${id}`, {
      method: "DELETE",
    }),
};

export const notesApi = {
  list: () => apiRequest<Note[]>("/notes"),

  create: (payload: NoteCreatePayload) =>
    apiRequest<Note>("/notes", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  update: (id: string, payload: NoteUpdatePayload) =>
    apiRequest<Note>(`/notes/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  delete: (id: string) =>
    apiRequest<{ detail: string }>(`/notes/${id}`, {
      method: "DELETE",
    }),
};

export const dashboardApi = {
  summary: () => apiRequest<DashboardSummary>("/dashboard"),
};

export interface GraphQueryParams {
  entity_type?: string;
  document_id?: string;
  relationship_type?: string;
  extraction_method?: string;
  search?: string;
  limit?: number;
  offset?: number;
}

export const graphApi = {
  slice: (params: GraphQueryParams = {}) => {
    const query = new URLSearchParams();
    Object.entries(params).forEach(([key, value]) => {
      if (value !== undefined && value !== "") {
        query.set(key, String(value));
      }
    });
    const qs = query.toString();
    return apiRequest<GraphSlice>(`/graph${qs ? `?${qs}` : ""}`);
  },

  stats: () => apiRequest<GraphStats>("/graph/stats"),

  getEntity: (entityId: string) =>
    apiRequest<EntityDetail>(`/graph/entities/${entityId}`),

  getNeighbors: (entityId: string, depth = 1, limit = 50) =>
    apiRequest<GraphSlice>(
      `/graph/entities/${entityId}/neighbors?depth=${depth}&limit=${limit}`
    ),

  createEntity: (payload: {
    name: string;
    entity_type: string;
    description: string;
    aliases?: string[];
  }) =>
    apiRequest<Entity>("/graph/entities", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateEntity: (
    entityId: string,
    payload: {
      name?: string;
      entity_type?: string;
      description?: string;
      aliases?: string[];
    }
  ) =>
    apiRequest<Entity>(`/graph/entities/${entityId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  deleteEntity: (entityId: string) =>
    apiRequest<{ detail: string }>(`/graph/entities/${entityId}`, {
      method: "DELETE",
    }),

  createRelationship: (payload: {
    source_entity_id: string;
    target_entity_id: string;
    relationship_type: string;
    confidence: number;
    supporting_text: string;
    extraction_method?: string;
  }) =>
    apiRequest<Relationship>("/graph/relationships", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateRelationship: (
    relationshipId: string,
    payload: {
      relationship_type?: string;
      confidence?: number;
      supporting_text?: string;
      extraction_method?: string;
    }
  ) =>
    apiRequest<Relationship>(`/graph/relationships/${relationshipId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  deleteRelationship: (relationshipId: string) =>
    apiRequest<{ detail: string }>(`/graph/relationships/${relationshipId}`, {
      method: "DELETE",
    }),

  listMergeCandidates: () =>
    apiRequest<MergeCandidate[]>("/graph/merge-candidates"),

  approveMerge: (candidateId: string) =>
    apiRequest<Entity>(`/graph/merge-candidates/${candidateId}/approve`, {
      method: "POST",
    }),

  rejectMerge: (candidateId: string) =>
    apiRequest<{ detail: string }>(
      `/graph/merge-candidates/${candidateId}/reject`,
      { method: "POST" }
    ),
};

export const systemApi = {
  health: () => apiRequest<HealthStatus>("/health"),
};
