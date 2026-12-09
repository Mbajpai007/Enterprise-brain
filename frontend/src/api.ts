// API Client for Enterprise Brain Backend

const BASE_URL = '/api/v1';

export interface User {
  id: string;
  name: string;
  email: string;
  role: 'ADMIN' | 'MANAGER' | 'EMPLOYEE';
  job_title?: string;
  department_id?: string;
  department_name?: string;
  manager_id?: string;
  manager_name?: string;
  is_active: boolean;
  created_at: string;
  monthly_income?: number;
  performance_rating?: number;
  attrition_risk?: string;
  hr_notes?: string;
  is_compensation_masked?: boolean;
}

export interface EmployeeSkill {
  skill_id: string;
  skill_name: string;
  category?: string;
  proficiency_level: number;
  years_experience: number;
}

export interface UserDetail extends User {
  skills: EmployeeSkill[];
  projects: {
    project_id: string;
    project_name: string;
    status: string;
    role_in_project: string;
    joined_at?: string;
  }[];
  direct_reports_count: number;
}

export interface Skill {
  id: string;
  name: string;
  category?: string;
  employee_count: number;
}

export interface SkillExpert {
  user_id: string;
  name: string;
  email: string;
  job_title?: string;
  department_name?: string;
  proficiency_level: number;
  years_experience: number;
}

export interface Department {
  id: string;
  name: string;
  description?: string;
  manager_id?: string;
  manager_name?: string;
  employee_count: number;
}

export interface Project {
  id: string;
  name: string;
  description?: string;
  status: 'PLANNING' | 'ACTIVE' | 'COMPLETED' | 'ON_HOLD';
  start_date?: string;
  end_date?: string;
  member_count: number;
}

export interface ProjectDetail extends Project {
  members: {
    user_id: string;
    name: string;
    email: string;
    job_title?: string;
    role_in_project: string;
    joined_at?: string;
  }[];
}

export interface GraphNode {
  id: string;
  name: string;
  type: 'User' | 'Skill' | 'Department' | 'Project';
  group: string;
  properties: Record<string, any>;
  x?: number;
  y?: number;
  vx?: number;
  vy?: number;
}

export interface GraphLink {
  source: string | GraphNode;
  target: string | GraphNode;
  type: string;
  properties?: Record<string, any>;
}

export interface GraphData {
  nodes: GraphNode[];
  links: GraphLink[];
  total_nodes: number;
  total_links: number;
}

export interface GraphStats {
  users: number;
  departments: number;
  skills: number;
  projects: number;
  relationships: number;
}

// Vector DB & Document RAG Types
export type DocumentType = 'PROJECT_SPEC' | 'MEETING_TRANSCRIPT' | 'POLICY' | 'TECHNICAL_DOC' | 'GENERAL';

export interface Document {
  id: string;
  title: string;
  doc_type: DocumentType;
  department_id?: string;
  department_name?: string;
  project_id?: string;
  project_name?: string;
  author_id?: string;
  author_name?: string;
  chunk_count: number;
  source_uri?: string;
  metadata_json?: string;
  access_tier?: 'PUBLIC' | 'INTERNAL' | 'RESTRICTED_HR_ONLY';
  created_at: string;
  updated_at: string;
}

export interface DocumentChunk {
  chunk_id: string;
  document_id: string;
  chunk_index: number;
  total_chunks: number;
  text: string;
  start_char: number;
  end_char: number;
  metadata?: Record<string, any>;
}

export interface DocumentDetail extends Document {
  content: string;
  chunks: DocumentChunk[];
}

export interface SemanticSearchResult {
  chunk_id: string;
  document_id: string;
  document_title: string;
  doc_type: DocumentType;
  text: string;
  score: number;
  chunk_index: number;
  total_chunks: number;
  department_id?: string;
  department_name?: string;
  project_id?: string;
  project_name?: string;
  author_name?: string;
}

export interface RAGResponse {
  query: string;
  answer: string;
  sources: SemanticSearchResult[];
  confidence: number;
  model: string;
  context_chunks_used: number;
  execution_time_ms: number;
}

export interface VectorStats {
  total_documents: number;
  total_chunks: number;
  vector_store_type: string;
  embedding_provider: string;
  embedding_dimension: number;
  storage_path: string;
}

export type EventType = 'DEEP_WORK' | 'MEETING' | 'SPRINT_REVIEW' | 'ONE_ON_ONE' | 'EMERGENCY_FIX';
export type EventPriority = 'P0_CRITICAL' | 'P1_HIGH' | 'P2_MEDIUM' | 'P3_LOW';
export type EventStatus = 'CONFIRMED' | 'RESCHEDULE_PROPOSED' | 'CANCELLED';

export interface CalendarEvent {
  id: string;
  user_id: string;
  title: string;
  description?: string;
  event_type: EventType;
  priority: EventPriority;
  status: EventStatus;
  start_time: string;
  end_time: string;
  organizer_id?: string;
  organizer_name?: string;
  project_id?: string;
  project_name?: string;
  user_name?: string;
  created_at: string;
  updated_at: string;
}

export interface ConflictDetectionResult {
  has_conflict: boolean;
  conflict_type: string;
  conflicting_event?: CalendarEvent;
  incoming_event: any;
  graph_priority_analysis: string;
  negotiation_dialogue: string;
  proposed_reschedule_slot?: {
    event_id: string;
    event_title: string;
    suggested_start: string;
    suggested_end: string;
  };
  can_auto_reschedule: boolean;
}

export interface PreMeetingPrepItem {
  meeting_title: string;
  start_time: string;
  end_time: string;
  attendees: string[];
  project_name?: string;
  context_brief: string;
  cited_sources: string[];
}

export interface DailyBriefingResponse {
  user_name: string;
  date_formatted: string;
  focus_hours_today: number;
  meetings_count: number;
  conflicts_detected: number;
  executive_summary: string;
  events_today: CalendarEvent[];
  pre_meeting_preps: PreMeetingPrepItem[];
}

function getToken(): string | null {
  return localStorage.getItem('eb_token');
}

export function setToken(token: string) {
  localStorage.setItem('eb_token', token);
}

export function clearToken() {
  localStorage.removeItem('eb_token');
}

async function request<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string>),
  };

  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const response = await fetch(`${BASE_URL}${endpoint}`, {
    ...options,
    headers,
  });

  if (!response.ok) {
    const errorBody = await response.text();
    let detail = errorBody;
    try {
      const parsed = JSON.parse(errorBody);
      detail = parsed.detail || errorBody;
    } catch {
      // keep raw text
    }
    throw new Error(typeof detail === 'string' ? detail : JSON.stringify(detail));
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return response.json();
}

async function requestFormData<T>(endpoint: string, formData: FormData): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {};
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const response = await fetch(`${BASE_URL}${endpoint}`, {
    method: 'POST',
    headers,
    body: formData,
  });

  if (!response.ok) {
    const errorBody = await response.text();
    let detail = errorBody;
    try {
      const parsed = JSON.parse(errorBody);
      detail = parsed.detail || errorBody;
    } catch {
      // keep raw text
    }
    throw new Error(typeof detail === 'string' ? detail : JSON.stringify(detail));
  }

  return response.json();
}

export const api = {
  // Auth
  login: async (email: string, password: string) => {
    const data = await request<{ access_token: string; user: any }>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
    setToken(data.access_token);
    return data;
  },

  getMe: () => request<User>('/auth/me'),

  // Users
  getUsers: (params?: { department_id?: string; q?: string; limit?: number }) => {
    const searchParams = new URLSearchParams();
    if (params?.department_id) searchParams.append('department_id', params.department_id);
    if (params?.q) searchParams.append('q', params.q);
    if (params?.limit) searchParams.append('limit', params.limit.toString());
    const query = searchParams.toString();
    return request<User[]>(`/users${query ? `?${query}` : ''}`);
  },

  getUserDetail: (id: string) => request<UserDetail>(`/users/${id}`),

  createUser: (data: {
    name: string;
    email: string;
    password?: string;
    role: 'ADMIN' | 'MANAGER' | 'EMPLOYEE';
    job_title?: string;
    department_id?: string;
    manager_id?: string;
    monthly_income?: number;
    performance_rating?: number;
    attrition_risk?: string;
    hr_notes?: string;
    skills?: { skill_id: string; proficiency_level: number; years_experience: number }[];
  }) =>
    request<User>('/users', {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  assignUserSkill: (userId: string, data: { skill_id: string; proficiency_level: number; years_experience: number }) =>
    request<EmployeeSkill>(`/users/${userId}/skills`, {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  importEmployeesCsv: (file: File) => {
    const fd = new FormData();
    fd.append('file', file);
    return requestFormData<{
      status: string;
      message: string;
      created_users: number;
      updated_users: number;
      created_departments: number;
      created_skills: number;
      created_projects: number;
      graph_stats: GraphStats;
    }>('/users/import-csv', fd);
  },

  // Skills
  getSkills: (category?: string) => {
    const query = category ? `?category=${encodeURIComponent(category)}` : '';
    return request<Skill[]>(`/skills${query}`);
  },

  createSkill: (data: { name: string; category?: string }) =>
    request<Skill>('/skills', {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  getSkillExperts: (skillId: string, minProficiency: number = 1) =>
    request<SkillExpert[]>(`/skills/${skillId}/experts?min_proficiency=${minProficiency}`),

  // Departments
  getDepartments: () => request<Department[]>('/departments'),
  createDepartment: (data: { name: string; description?: string; manager_id?: string }) =>
    request<Department>('/departments', {
      method: 'POST',
      body: JSON.stringify(data),
    }),
  getDepartmentMembers: (id: string) => request<User[]>(`/departments/${id}/members`),

  // Projects
  getProjects: (status?: string) => {
    const query = status ? `?status=${encodeURIComponent(status)}` : '';
    return request<Project[]>(`/projects${query}`);
  },

  createProject: (data: { name: string; description?: string; status?: 'PLANNING' | 'ACTIVE' | 'COMPLETED' | 'ON_HOLD' }) =>
    request<Project>('/projects', {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  assignProjectMember: (projectId: string, data: { user_id: string; role_in_project: string }) =>
    request<any>(`/projects/${projectId}/members`, {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  getProjectDetail: (id: string) => request<ProjectDetail>(`/projects/${id}`),

  // Graph
  getGraphStats: () => request<GraphStats>('/graph/stats'),
  syncGraph: (cleanFirst: boolean = false) =>
    request<{ status: string; message: string; stats: GraphStats }>(`/graph/sync?clean_first=${cleanFirst}`, {
      method: 'POST',
    }),
  getGraphOverview: (limitUsers: number = 30) =>
    request<GraphData>(`/graph/overview?limit_users=${limitUsers}`),
  getUserGraph: (userId: string) => request<GraphData>(`/graph/user/${userId}`),
  getSkillGraph: (skillId: string) => request<GraphData>(`/graph/skill/${skillId}`),

  // Documents & Vector RAG
  getDocuments: (params?: { doc_type?: string; department_id?: string; project_id?: string; q?: string }) => {
    const searchParams = new URLSearchParams();
    if (params?.doc_type) searchParams.append('doc_type', params.doc_type);
    if (params?.department_id) searchParams.append('department_id', params.department_id);
    if (params?.project_id) searchParams.append('project_id', params.project_id);
    if (params?.q) searchParams.append('q', params.q);
    const query = searchParams.toString();
    return request<Document[]>(`/documents${query ? `?${query}` : ''}`);
  },

  getDocument: (id: string) => request<DocumentDetail>(`/documents/${id}`),

  createDocument: (data: {
    title: string;
    content: string;
    doc_type: DocumentType;
    department_id?: string;
    project_id?: string;
    access_tier?: 'PUBLIC' | 'INTERNAL' | 'RESTRICTED_HR_ONLY';
  }) =>
    request<Document>('/documents', {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  uploadDocumentFile: (params: {
    file: File;
    title?: string;
    doc_type: DocumentType;
    department_id?: string;
    project_id?: string;
    access_tier?: 'PUBLIC' | 'INTERNAL' | 'RESTRICTED_HR_ONLY';
  }) => {
    const fd = new FormData();
    fd.append('file', params.file);
    if (params.title) fd.append('title', params.title);
    fd.append('doc_type', params.doc_type);
    if (params.department_id) fd.append('department_id', params.department_id);
    if (params.project_id) fd.append('project_id', params.project_id);
    if (params.access_tier) fd.append('access_tier', params.access_tier);
    return requestFormData<Document>('/documents/upload', fd);
  },

  deleteDocument: (id: string) =>
    request<void>(`/documents/${id}`, {
      method: 'DELETE',
    }),

  semanticSearch: (params: {
    query: string;
    top_k?: number;
    department_id?: string;
    project_id?: string;
    doc_type?: string;
    min_score?: number;
  }) =>
    request<SemanticSearchResult[]>('/documents/search', {
      method: 'POST',
      body: JSON.stringify(params),
    }),

  ragQuery: (params: {
    query: string;
    top_k?: number;
    department_id?: string;
    project_id?: string;
    doc_type?: string;
  }) =>
    request<RAGResponse>('/documents/rag', {
      method: 'POST',
      body: JSON.stringify(params),
    }),

  getVectorStats: () => request<VectorStats>('/documents/stats/summary'),

  seedSampleDocuments: () =>
    request<{ status: string; message: string; documents: any[] }>('/documents/seed/sample-data', {
      method: 'POST',
    }),

  // Calendar & Coordinator Agent
  getCalendarEvents: (params?: { user_id?: string; days_ahead?: number }) => {
    const searchParams = new URLSearchParams();
    if (params?.user_id) searchParams.append('user_id', params.user_id);
    if (params?.days_ahead) searchParams.append('days_ahead', params.days_ahead.toString());
    const query = searchParams.toString();
    return request<CalendarEvent[]>(`/calendar/events${query ? `?${query}` : ''}`);
  },

  createCalendarEvent: (data: any) =>
    request<CalendarEvent>('/calendar/events', {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  deleteCalendarEvent: (id: string) =>
    request<void>(`/calendar/events/${id}`, {
      method: 'DELETE',
    }),

  checkCalendarConflict: (data: any) =>
    request<ConflictDetectionResult>('/calendar/check-conflict', {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  resolveCalendarConflict: (data: any) =>
    request<any>('/calendar/resolve-conflict', {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  getDailyBriefing: (userId?: string) => {
    const query = userId ? `?user_id=${encodeURIComponent(userId)}` : '';
    return request<DailyBriefingResponse>(`/calendar/daily-briefing${query}`);
  },

  seedCalendarScenario: () =>
    request<{ status: string; message: string; seeded_user: string; incoming_conflict_scenario: any }>(
      '/calendar/seed-scenario',
      { method: 'POST' }
    ),

  // AI Agent Chat
  chatWithBrain: (params: { message: string; history?: any[]; user_id?: string }) =>
    request<ChatResponse>('/agent/chat', {
      method: 'POST',
      body: JSON.stringify(params),
    }),
};

export interface ChatSource {
  title: string;
  source_type: string;
  snippet?: string;
  url_or_tab?: string;
  score?: number;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  timestamp: string;
  agent_mode?: string;
  sources?: ChatSource[];
  suggested_actions?: string[];
  active_tab_suggestion?: string;
}

export interface ChatResponse {
  response: string;
  agent_mode: string;
  sources: ChatSource[];
  suggested_actions: string[];
  active_tab_suggestion?: string;
}

