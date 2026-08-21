/** Custom Hooks */

import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '../services/api';
import type { Document, ChatSession, ChatMessage, ChatRequest, RAGQueryRequest } from '../types/api';

/** Document Hooks */

export function useDocuments(page = 1, pageSize = 20, status?: string) {
  return useQuery({
    queryKey: ['documents', page, pageSize, status],
    queryFn: () => api.listDocuments(page, pageSize, status),
    placeholderData: (previous) => previous,
  });
}

export function useDocument(id: string) {
  return useQuery({
    queryKey: ['document', id],
    queryFn: () => api.getDocument(id),
    enabled: !!id,
  });
}

export function useUploadDocument() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ file, onProgress }: { file: File; onProgress?: (progress: number) => void }) =>
      api.uploadDocument(file, onProgress),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['documents'] });
    },
  });
}

export function useDeleteDocument() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (id: string) => api.deleteDocument(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['documents'] });
    },
  });
}

export function useReprocessDocument() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (id: string) => api.reprocessDocument(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['documents'] });
      queryClient.invalidateQueries({ queryKey: ['document'] });
    },
  });
}

/** Chat Hooks */

export function useSessions(page = 1, pageSize = 20) {
  return useQuery({
    queryKey: ['sessions', page, pageSize],
    queryFn: () => api.listSessions(page, pageSize),
  });
}

export function useSession(id: string) {
  return useQuery({
    queryKey: ['session', id],
    queryFn: () => api.getSession(id),
    enabled: !!id,
  });
}

export function useCreateSession() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ title, systemPrompt }: { title?: string; systemPrompt?: string }) =>
      api.createSession(title, systemPrompt),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['sessions'] });
    },
  });
}

export function useUpdateSession() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ id, title, systemPrompt }: { id: string; title?: string; systemPrompt?: string }) =>
      api.updateSession(id, { title, system_prompt: systemPrompt }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['sessions'] });
    },
  });
}

export function useDeleteSession() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (id: string) => api.deleteSession(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['sessions'] });
    },
  });
}

export function useSessionMessages(sessionId: string, page = 1, pageSize = 50) {
  return useQuery({
    queryKey: ['sessionMessages', sessionId, page, pageSize],
    queryFn: () => api.getSessionMessages(sessionId, page, pageSize),
    enabled: !!sessionId,
  });
}

export function useChat() {
  return useMutation({
    mutationFn: (request: ChatRequest) => api.chat(request),
  });
}

export function useRAGQuery() {
  return useMutation({
    mutationFn: (request: RAGQueryRequest) => api.ragQuery(request),
  });
}

export function useAgent() {
  return useMutation({
    mutationFn: ({
      query,
      sessionId,
      systemPrompt,
      tools,
    }: {
      query: string;
      sessionId?: string;
      systemPrompt?: string;
      tools?: string[];
    }) => api.executeAgent(query, sessionId, systemPrompt, tools),
  });
}

/** Health Hook */

export function useHealthCheck() {
  return useQuery({
    queryKey: ['health'],
    queryFn: () => api.healthCheck(),
    refetchInterval: 30000,
  });
}