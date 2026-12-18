import axios from 'axios';
import {
  BugSubmission,
  BugSubmissionCreate,
  BugAttachment,
  DiagnosisReport,
  UnifiedFindings,
  AgentExecutionLog,
  Dataset,
  KnowledgeBaseStats,
  IngestionJob,
  SearchResponse,
  EvaluationMetrics,
  SystemArchitecture,
} from '../types';


export interface AnalyticsItem { name: string; count: number; }
export interface DefectAnalytics {
  schema_version: string;
  generated_at: string;
  filters: Record<string, any>;
  summary: {
    total_submissions: number; diagnosed_submissions: number;
    historical_records_in_scope: number; recurring_components: number;
    recurring_error_patterns: number; known_root_cause_records: number;
    duplicate_submissions: number;
  };
  distributions: Record<string, AnalyticsItem[]>;
  recurring_patterns: Record<string, AnalyticsItem[]>;
  trends: {
    monthly_frequency: { month: string; count: number }[];
    component_monthly_frequency: { month: string; component: string; count: number }[];
    category_monthly_frequency: { month: string; category: string; count: number }[];
    component_directions: { component: string; direction: string; latest_month: string; latest_count: number; previous_month?: string | null; previous_count?: number | null }[];
    category_directions: { category: string; direction: string; latest_month: string; latest_count: number; previous_month?: string | null; previous_count?: number | null }[];
  };
  semantic_clusters: {
    cluster_id: string; label: string; member_count: number;
    similarity_threshold: number;
    members: { id: string; source: string; title: string }[];
  }[];
  semantic_clustering_status: string;
  records: Record<string, any>[];
  data_notes: string[];
}

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1';
const LONG_TIMEOUT = 300000; // Five-agent diagnosis may include first-time model/index initialization.

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 10000,
  headers: { 'Content-Type': 'application/json' },
});

// Important: API errors are intentionally allowed to reach the UI. TraceIQ must never
// pretend that a request succeeded by quietly returning local demo or mock data.
export const api = {
  getHealth: async () => {
    const res = await apiClient.get('/health');
    return res.data;
  },

  createSubmission: async (data: BugSubmissionCreate): Promise<BugSubmission> => {
    const res = await apiClient.post<BugSubmission>('/submissions', data, { timeout: LONG_TIMEOUT });
    return res.data;
  },

  listSubmissions: async (params?: {
    page?: number; page_size?: number; status?: string; severity?: string;
    priority?: string; language?: string; search?: string; sort_by?: string; sort_order?: string;
  }): Promise<{ total: number; page: number; page_size: number; items: BugSubmission[] }> => {
    const res = await apiClient.get('/submissions', { params });
    return res.data;
  },

  getSubmissionById: async (id: string): Promise<BugSubmission> => {
    const res = await apiClient.get<BugSubmission>(`/submissions/${id}`);
    return res.data;
  },

  getSubmissionAgentContext: async (id: string) => {
    const res = await apiClient.get(`/submissions/${id}/context`);
    return res.data;
  },

  uploadAttachment: async (submissionId: string, file: File): Promise<BugAttachment> => {
    const formData = new FormData();
    formData.append('file', file);
    const res = await apiClient.post<BugAttachment>(`/submissions/${submissionId}/attachments`, formData, {
      timeout: LONG_TIMEOUT,
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return res.data;
  },

  getUnifiedFindings: async (submissionId: string): Promise<UnifiedFindings> => {
    const res = await apiClient.get<UnifiedFindings>(`/diagnosis/${submissionId}/findings`);
    return res.data;
  },

  getDiagnosisReport: async (submissionId: string): Promise<DiagnosisReport> => {
    const res = await apiClient.get<DiagnosisReport>(`/diagnosis/${submissionId}`);
    return res.data;
  },

  triggerDiagnosis: async (submissionId: string, forceReanalysis = false): Promise<DiagnosisReport> => {
    const res = await apiClient.post<DiagnosisReport>('/diagnosis/trigger', {
      submission_id: submissionId,
      force_reanalysis: forceReanalysis,
    }, { timeout: LONG_TIMEOUT });
    return res.data;
  },

  getExecutionLogs: async (submissionId: string): Promise<AgentExecutionLog[]> => {
    const res = await apiClient.get<AgentExecutionLog[]>(`/diagnosis/${submissionId}/logs`);
    return res.data;
  },

  getKnowledgeStats: async (): Promise<KnowledgeBaseStats> => {
    const res = await apiClient.get<KnowledgeBaseStats>('/knowledge-base/stats');
    return res.data;
  },

  listDatasets: async (page = 1, pageSize = 50): Promise<Dataset[]> => {
    const res = await apiClient.get<Dataset[]>('/knowledge-base/datasets', {
      params: { page, page_size: pageSize },
    });
    return res.data;
  },

  uploadDataset: async (formData: FormData): Promise<Dataset> => {
    const res = await apiClient.post<Dataset>('/knowledge-base/datasets', formData, {
      timeout: LONG_TIMEOUT,
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return res.data;
  },

  importDefaultDatasets: async () => {
    const res = await apiClient.post('/knowledge-base/import-default', undefined, { timeout: LONG_TIMEOUT });
    return res.data;
  },

  listIngestionJobs: async (datasetId?: string): Promise<IngestionJob[]> => {
    const res = await apiClient.get<IngestionJob[]>('/knowledge-base/jobs', {
      params: { dataset_id: datasetId },
    });
    return res.data;
  },

  searchHistoricalDefects: async (payload: {
    query: string; method?: 'semantic' | 'bm25' | 'hybrid'; top_k?: number;
    source_filter?: string; language_filter?: string;
  }): Promise<SearchResponse> => {
    const res = await apiClient.post<SearchResponse>('/search/historical', payload);
    return res.data;
  },

  getRetrievalEvaluation: async (): Promise<EvaluationMetrics> => {
    const res = await apiClient.get<EvaluationMetrics>('/search/evaluate', { timeout: LONG_TIMEOUT });
    return res.data;
  },

  getDefectAnalytics: async (params?: {
    component?: string; severity?: string; priority?: string; exception_type?: string;
    category?: string; language?: string; start_date?: string; end_date?: string; source?: string; include_clusters?: boolean;
  }): Promise<DefectAnalytics> => {
    const res = await apiClient.get<DefectAnalytics>('/analytics', { params, timeout: LONG_TIMEOUT });
    return res.data;
  },

  getArchitecture: async (): Promise<SystemArchitecture> => {
    const res = await apiClient.get<SystemArchitecture>('/system/architecture');
    return res.data;
  },
};
