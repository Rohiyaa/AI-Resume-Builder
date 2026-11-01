import {
  MasterProfileResponse,
  ApplicationRecord,
  AnalyticsSummary,
  StreakResponse,
  TemplateOption,
  GenerateResumeResponse,
  GitHubRepoItem,
} from "../types";
import { StructuredResume } from "../components/TemplateRenderer";

const API_BASE = (import.meta as any).env?.VITE_API_BASE || 
  (typeof window !== "undefined" && (window.location.port === "5173" || window.location.port === "3000")
    ? "/api" 
    : "http://127.0.0.1:8005/api");

function getStoredToken(): string | null {
  try {
    return localStorage.getItem("cf_token");
  } catch {
    return null;
  }
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const token = getStoredToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options?.headers as Record<string, string> || {}),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });
  if (!res.ok) {
    if (res.status === 401 && path !== "/auth/login" && path !== "/auth/register") {
      try {
        localStorage.removeItem("cf_token");
      } catch {}
    }
    const errBody = await res.json().catch(() => ({}));
    throw new Error(errBody.detail || `Request failed with status ${res.status}`);
  }
  return res.json();
}

export const api = {
  // Auth
  getToken: () => getStoredToken(),

  login: async (payload: { email: string; password: string }) => {
    const res = await request<{ token: string; user: { id: number; name: string; email: string } }>(
      "/auth/login",
      { method: "POST", body: JSON.stringify(payload) }
    );
    if (res.token) {
      localStorage.setItem("cf_token", res.token);
    }
    return res;
  },

  register: async (payload: { name: string; email: string; password: string }) => {
    const res = await request<{ token: string; user: { id: number; name: string; email: string } }>(
      "/auth/register",
      { method: "POST", body: JSON.stringify(payload) }
    );
    if (res.token) {
      localStorage.setItem("cf_token", res.token);
    }
    return res;
  },

  getMe: async () => {
    const token = getStoredToken();
    if (!token) {
      throw new Error("No active session");
    }
    return request<{ id: number; name: string; email: string }>("/auth/me");
  },

  logout: () => {
    localStorage.removeItem("cf_token");
  },

  // Profile
  getProfile: () => request<MasterProfileResponse>("/profile"),
  updateProfile: (payload: Partial<MasterProfileResponse>) =>
    request<MasterProfileResponse>("/profile", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  applyExtractedResume: (payload: Record<string, any>) =>
    request<MasterProfileResponse>("/profile/apply-extracted", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  generateProfileSummary: (payload?: Record<string, any>) =>
    request<{ summary: string }>("/profile/generate-summary", {
      method: "POST",
      body: JSON.stringify(payload || {}),
    }),

  uploadResumeForAutofill: async (file: File) => {
    const formData = new FormData();
    formData.append("file", file);
    const token = getStoredToken();
    const headers: Record<string, string> = {};
    if (token) headers["Authorization"] = `Bearer ${token}`;

    const res = await fetch(`${API_BASE}/profile/import-resume`, {
      method: "POST",
      headers,
      body: formData,
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || "Upload failed");
    }
    return res.json();
  },

  // GitHub Integration
  fetchGitHubRepos: (username: string, token?: string, includeForks: boolean = true) =>
    request<GitHubRepoItem[]>(
      `/github/repositories?username=${encodeURIComponent(username)}${token ? `&token=${encodeURIComponent(token)}` : ""}&include_forks=${includeForks}`
    ),

  // Resume Builder & Instant Template Switching
  generateResume: (payload: {
    company: string;
    position: string;
    job_description: string;
    application_date: string;
    job_url?: string;
    location?: string;
    employment_type?: string;
    notes?: string;
    template_key: string;
    include_ongoing_education_override?: boolean | null;
  }) =>
    request<GenerateResumeResponse>("/resumes/generate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getResume: (resumeId: number) =>
    request<{
      resume_id: number;
      template_key: string;
      structured_content: StructuredResume;
      selection_rationale: Record<string, string>;
    }>(`/resumes/${resumeId}`),

  // CRITICAL: Switches template on saved structured JSON with ZERO LLM inference
  switchTemplate: (resumeId: number, templateKey: string, layoutConfig?: Record<string, unknown>) =>
    request<{
      resume_id: number;
      template_key: string;
      structured_content: StructuredResume;
    }>(`/resumes/${resumeId}/template`, {
      method: "PATCH",
      body: JSON.stringify({ template_key: templateKey, layout_config: layoutConfig }),
    }),

  saveManualResumeEdits: (resumeId: number, content: StructuredResume) =>
    request<{ resume_id: number; version: number; structured_content: StructuredResume }>(
      `/resumes/${resumeId}`,
      {
        method: "PATCH",
        body: JSON.stringify(content),
      }
    ),

  aiReviseText: (
    resumeId: number,
    section: string,
    originalText: string,
    instruction: string,
    context?: {
      job_description?: string;
      company?: string;
      position?: string;
      profile_context?: any;
    }
  ) =>
    request<{ revised_text: string }>(`/resumes/${resumeId}/revise`, {
      method: "POST",
      body: JSON.stringify({
        section,
        original_text: originalText,
        instruction,
        job_description: context?.job_description,
        company: context?.company,
        position: context?.position,
        profile_context: context?.profile_context,
      }),
    }),

  getPdfDownloadUrl: (resumeId: number) => `${API_BASE}/resumes/${resumeId}/export/pdf`,
  getDocxDownloadUrl: (resumeId: number) => `${API_BASE}/resumes/${resumeId}/export/docx`,

  exportPdfBlob: async (resumeId: number) => {
    const token = getStoredToken();
    const res = await fetch(`${API_BASE}/resumes/${resumeId}/export/pdf`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) throw new Error("Failed to export PDF");
    return res.blob();
  },
  exportDocxBlob: async (resumeId: number) => {
    const token = getStoredToken();
    const res = await fetch(`${API_BASE}/resumes/${resumeId}/export/docx`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) throw new Error("Failed to export DOCX");
    return res.blob();
  },

  // Templates
  getTemplates: () => request<TemplateOption[]>("/templates"),

  // Applications & Analytics
  getApplications: () => request<ApplicationRecord[]>("/applications"),
  updateApplication: (appId: number, payload: { status?: string; notes?: string; application_date?: string }) =>
    request<{ id: number; status: string }>(`/applications/${appId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteApplication: (appId: number) =>
    request<{ deleted: boolean }>(`/applications/${appId}`, { method: "DELETE" }),

  getAnalyticsSummary: () => request<AnalyticsSummary>("/analytics/summary"),
  getStreaks: (mode: "applications" | "generations") =>
    request<StreakResponse>(`/analytics/streaks?mode=${mode}`),

  // Settings & Ollama Diagnostics
  getSettings: () => request<Record<string, any>>("/settings"),
  updateSettings: (payload: Record<string, any>) =>
    request<Record<string, any>>("/settings", {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  listOllamaModels: (baseUrl?: string) =>
    request<{ models: string[]; status: string }>(
      `/settings/ollama/models${baseUrl ? `?base_url=${encodeURIComponent(baseUrl)}` : ""}`
    ),
  testGeminiConnection: (payload: { api_key?: string; model?: string }) =>
    request<{ status: string; message: string; models: string[] }>("/settings/gemini/test-connection", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listGeminiModels: (apiKey?: string) =>
    request<{ models: string[]; status: string }>(
      `/settings/gemini/models${apiKey ? `?api_key=${encodeURIComponent(apiKey)}` : ""}`
    ),
  testDbConnection: (payload: { database_type: string; mysql_url?: string }) =>
    request<{ success: boolean; message: string }>("/settings/database/test-connection", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getBackupDownloadUrl: () => `${API_BASE}/settings/database/backup`,
  restoreDatabaseBackup: (payload: Record<string, any>) =>
    request<{ status: string; message: string }>("/settings/database/restore", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};
