/** API Service */

import axios, { AxiosError, AxiosInstance, InternalAxiosRequestConfig } from 'axios';
import type {
  Document,
  DocumentChunk,
  PaginatedResponse,
  User,
  ChatSession,
  ChatMessage,
  ChatRequest,
  ChatResponse,
  RAGQueryRequest,
  RAGQueryResponse,
  AgentResult,
  HealthCheckResponse,
} from '../types/api';

const API_BASE_URL = import.meta.env.VITE_API_URL || '/api/v1';

class ApiService {
  private client: AxiosInstance;

  constructor() {
    this.client = axios.create({
      baseURL: API_BASE_URL,
      headers: {
        'Content-Type': 'application/json',
      },
      timeout: 60000,
    });

    this.client.interceptors.request.use(
      (config: InternalAxiosRequestConfig) => {
        const token = localStorage.getItem('access_token');
        if (token && config.headers) {
          config.headers.Authorization = `Bearer ${token}`;
        }
        return config;
      },
      (error) => Promise.reject(error)
    );

    this.client.interceptors.response.use(
      (response) => response,
      async (error: AxiosError) => {
        if (error.response?.status === 401) {
          localStorage.removeItem('access_token');
          localStorage.removeItem('refresh_token');
          window.location.href = '/login';
        }
        return Promise.reject(error);
      }
    );
  }

  /** Health Check */
  async healthCheck(): Promise<HealthCheckResponse> {
    const { data } = await this.client.get<HealthCheckResponse>('/health');
    return data;
  }

  /** Documents */
  async uploadDocument(file: File, onProgress?: (progress: number) => void): Promise<Document> {
    const formData = new FormData();
    formData.append('file', file);

    const { data } = await this.client.post<Document>('/documents', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      onUploadProgress: (progressEvent) => {
        if (progressEvent.total && onProgress) {
          onProgress(Math.round((progressEvent.loaded * 100) / progressEvent.total));
        }
      },
    });
    return data;
  }

  async listDocuments(
    page = 1,
    pageSize = 20,
    status?: string
  ): Promise<PaginatedResponse<Document>> {
    const params = new URLSearchParams({
      page: page.toString(),
      page_size: pageSize.toString(),
    });
    if (status) params.append('status', status);

    const { data } = await this.client.get<PaginatedResponse<Document>>(`/documents?${params}`);
    return data;
  }

  async getDocument(id: string): Promise<Document> {
    const { data } = await this.client.get<Document>(`/documents/${id}`);
    return data;
  }

  async updateDocument(id: string, updates: Partial<Document>): Promise<Document> {
    const { data } = await this.client.patch<Document>(`/documents/${id}`, updates);
    return data;
  }

  async deleteDocument(id: string): Promise<void> {
    await this.client.delete(`/documents/${id}`);
  }

  async getDocumentChunks(
    documentId: string,
    page = 1,
    pageSize = 20
  ): Promise<PaginatedResponse<DocumentChunk>> {
    const { data } = await this.client.get<PaginatedResponse<DocumentChunk>>(
      `/documents/${documentId}/chunks?page=${page}&page_size=${pageSize}`
    );
    return data;
  }

  async reprocessDocument(id: string): Promise<Document> {
    const { data } = await this.client.post<Document>(`/documents/${id}/reprocess`);
    return data;
  }

  /** Chat */
  async chat(request: ChatRequest): Promise<ChatResponse> {
    const { data } = await this.client.post<ChatResponse>('/chat', request);
    return data;
  }

  async chatStream(request: ChatRequest): Promise<ReadableStream<Uint8Array> | null> {
    const response = await fetch(`${API_BASE_URL}/chat/stream`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${localStorage.getItem('access_token')}`,
      },
      body: JSON.stringify(request),
    });
    return response.body;
  }

  async ragQuery(request: RAGQueryRequest): Promise<RAGQueryResponse> {
    const { data } = await this.client.post<RAGQueryResponse>('/chat/rag', request);
    return data;
  }

  async executeAgent(
    query: string,
    sessionId?: string,
    systemPrompt?: string,
    tools?: string[]
  ): Promise<AgentResult> {
    const { data } = await this.client.post<AgentResult>('/chat/agent', {
      query,
      session_id: sessionId,
      system_prompt: systemPrompt,
      tools,
    });
    return data;
  }

  async listSessions(page = 1, pageSize = 20): Promise<PaginatedResponse<ChatSession>> {
    const { data } = await this.client.get<PaginatedResponse<ChatSession>>(
      `/sessions?page=${page}&page_size=${pageSize}`
    );
    return data;
  }

  async createSession(title = 'New Chat', systemPrompt?: string): Promise<ChatSession> {
    const { data } = await this.client.post<ChatSession>('/sessions', {
      title,
      system_prompt: systemPrompt,
    });
    return data;
  }

  async getSession(id: string): Promise<ChatSession> {
    const { data } = await this.client.get<ChatSession>(`/sessions/${id}`);
    return data;
  }

  async updateSession(
    id: string,
    updates: { title?: string; system_prompt?: string }
  ): Promise<ChatSession> {
    const { data } = await this.client.patch<ChatSession>(`/sessions/${id}`, updates);
    return data;
  }

  async deleteSession(id: string): Promise<void> {
    await this.client.delete(`/sessions/${id}`);
  }

  async getSessionMessages(
    sessionId: string,
    page = 1,
    pageSize = 50
  ): Promise<PaginatedResponse<ChatMessage>> {
    const { data } = await this.client.get<PaginatedResponse<ChatMessage>>(
      `/sessions/${sessionId}/messages?page=${page}&page_size=${pageSize}`
    );
    return data;
  }

  /** Users */
  async register(email: string, username: string, password: string, fullName?: string): Promise<User> {
    const { data } = await this.client.post<User>('/users', {
      email,
      username,
      password,
      full_name: fullName,
    });
    return data;
  }

  async login(username: string, password: string): Promise<{ access_token: string; refresh_token: string }> {
    const formData = new FormData();
    formData.append('username', username);
    formData.append('password', password);

    const { data } = await this.client.post<{ access_token: string; refresh_token: string }>(
      '/users/login',
      formData,
      { headers: { 'Content-Type': 'multipart/form-data' } }
    );
    return data;
  }

  async getCurrentUser(): Promise<User> {
    const { data } = await this.client.get<User>('/users/me');
    return data;
  }

  async updateCurrentUser(updates: Partial<User>): Promise<User> {
    const { data } = await this.client.patch<User>('/users/me', updates);
    return data;
  }
}

export const api = new ApiService();