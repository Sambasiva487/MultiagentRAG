/** Chat Page */

import { useState, useRef, useEffect, useCallback } from 'react';
import { Send, Mic, MicOff, Copy, Check, Loader2, Sparkles, Bot, Zap, FileText } from 'lucide-react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import toast from 'react-hot-toast';
import { Button } from '../components/ui/Button';
import { Input, Textarea } from '../components/ui/Input';
import { Card, CardHeader, CardTitle, CardBody, CardFooter } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { Modal } from '../components/ui/Modal';
import { LoadingSpinner } from '../components/ui/LoadingSpinner';
import { useChat, useRAGQuery, useAgent, useCreateSession, useSessions } from '../hooks/useApi';
import { useChatStore } from '../stores/authStore';
import { formatDate, cn } from '../utils/helpers';
import type { ChatMessage, ChatSession } from '../types/api';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import rehypeRaw from 'rehype-raw';

const chatSchema = z.object({
  message: z.string().min(1, 'Message cannot be empty').max(10000),
});

type ChatForm = z.infer<typeof chatSchema>;

export function Chat() {
  const [mode, setMode] = useState<'chat' | 'rag' | 'agent'>('chat');
  const [streaming, setStreaming] = useState(false);
  const [showSessionModal, setShowSessionModal] = useState(false);
  const [newSessionTitle, setNewSessionTitle] = useState('');
  const [systemPrompt, setSystemPrompt] = useState('');
  const [temperature, setTemperature] = useState(0.7);
  const [topK, setTopK] = useState(5);
  const [useRAG, setUseRAG] = useState(true);
  const [showSettings, setShowSettings] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const { currentSession, sessions, messages, setCurrentSession, setMessages, addMessage, setStreaming: setChatStreaming } = useChatStore();
  const createSessionMutation = useCreateSession();
  const sessionsQuery = useSessions();
  const chatMutation = useChat();
  const ragMutation = useRAGQuery();
  const agentMutation = useAgent();

  // Load sessions on mount
  useEffect(() => {
    if (sessionsQuery.data?.items) {
      // Sessions are loaded via the hook
    }
  }, [sessionsQuery.data]);

  // Auto-scroll to bottom
  const scrollToBottom = useCallback(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, []);

  useEffect(() => {
    scrollToBottom();
  }, [messages, scrollToBottom]);

  // Handle form submit
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<ChatForm>({
    resolver: zodResolver(chatSchema),
  });

  const onSubmit = async (data: ChatForm) => {
    if (!currentSession) {
      // Create new session
      const session = await createSessionMutation.mutateAsync({
        title: data.message.slice(0, 50),
        systemPrompt: systemPrompt || undefined,
      });
      setCurrentSession(session);
    }

    const userMessage: ChatMessage = {
      id: `temp-${Date.now()}`,
      session_id: currentSession?.id || '',
      role: 'user',
      content: data.message,
      token_count: data.message.length / 4,
      metadata: {},
      created_at: new Date().toISOString(),
    };
    addMessage(userMessage);
    reset();
    setStreaming(true);
    setChatStreaming(true);

    try {
      if (mode === 'agent') {
        const result = await agentMutation.mutateAsync({
          query: data.message,
          sessionId: currentSession?.id,
          systemPrompt: systemPrompt || undefined,
        });
        const assistantMessage: ChatMessage = {
          id: `temp-${Date.now() + 1}`,
          session_id: currentSession?.id || '',
          role: 'assistant',
          content: result.answer,
          token_count: result.total_tokens,
          metadata: { steps: result.steps },
          created_at: new Date().toISOString(),
        };
        addMessage(assistantMessage);
      } else if (mode === 'rag' || (mode === 'chat' && useRAG)) {
        const response = await chatMutation.mutateAsync({
          message: data.message,
          session_id: currentSession?.id,
          system_prompt: systemPrompt || undefined,
          use_rag: true,
          top_k: topK,
          temperature,
          max_tokens: 2000,
          stream: false,
        });
        addMessage(response.message);
      } else {
        const response = await chatMutation.mutateAsync({
          message: data.message,
          session_id: currentSession?.id,
          system_prompt: systemPrompt || undefined,
          use_rag: false,
          temperature,
          max_tokens: 2000,
          stream: false,
        });
        addMessage(response.message);
      }
    } catch (error) {
      toast.error('Failed to send message');
    } finally {
      setStreaming(false);
      setChatStreaming(false);
    }
  };

  const handleNewSession = async () => {
    const session = await createSessionMutation.mutateAsync({
      title: newSessionTitle || 'New Chat',
      systemPrompt: systemPrompt || undefined,
    });
    setCurrentSession(session);
    setMessages([]);
    setShowSessionModal(false);
    setNewSessionTitle('');
  };

  const handleSessionSelect = (session: ChatSession) => {
    setCurrentSession(session);
    // In a real app, fetch messages for this session
    setMessages([]);
  };

  return (
    <div className="h-[calc(100vh-200px)] flex flex-col">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-4 pb-4 border-b border-dark-200 dark:border-dark-700">
        <div className="flex items-center gap-3">
          <div className="h-10 w-10 rounded-lg bg-primary-100 dark:bg-primary-900/30 flex items-center justify-center">
            {mode === 'agent' ? (
              <Zap className="h-5 w-5 text-primary-600" />
            ) : mode === 'rag' ? (
              <FileText className="h-5 w-5 text-primary-600" />
            ) : (
              <Bot className="h-5 w-5 text-primary-600" />
            )}
          </div>
          <div>
            <h1 className="text-xl font-bold text-dark-900 dark:text-dark-100">
              {mode === 'agent' ? 'Agent Mode' : mode === 'rag' ? 'RAG Chat' : 'Chat'}
            </h1>
            <p className="text-sm text-dark-500 dark:text-dark-400">
              {currentSession ? `Session: ${currentSession.title}` : 'No active session'}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          {/* Mode Toggle */}
          <div className="flex bg-dark-100 dark:bg-dark-800 rounded-lg p-1">
            {(['chat', 'rag', 'agent'] as const).map((m) => (
              <button
                key={m}
                onClick={() => {
                  setMode(m);
                  setCurrentSession(null);
                  setMessages([]);
                }}
                className={cn(
                  'px-3 py-1.5 rounded-md text-sm font-medium transition-colors',
                  mode === m
                    ? 'bg-white dark:bg-dark-900 shadow-sm text-primary-600'
                    : 'text-dark-600 dark:text-dark-400 hover:text-dark-900 dark:hover:text-dark-100'
                )}
              >
                {m === 'chat' && <Bot className="h-4 w-4 inline mr-1" />}
                {m === 'rag' && <FileText className="h-4 w-4 inline mr-1" />}
                {m === 'agent' && <Zap className="h-4 w-4 inline mr-1" />}
                {m.charAt(0).toUpperCase() + m.slice(1)}
              </button>
            ))}
          </div>

          {/* Session Button */}
          <Button variant="outline" size="sm" onClick={() => setShowSessionModal(true)}>
            <Sparkles className="h-4 w-4 mr-2" />
            Sessions
          </Button>

          {/* Settings Button */}
          <Button variant="ghost" size="sm" onClick={() => setShowSettings(true)}>
            <Bot className="h-4 w-4" />
          </Button>
        </div>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto space-y-4 pr-1 scrollbar-thin">
        {messages.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-full text-center text-dark-500 dark:text-dark-400">
            {mode === 'agent' ? (
              <Zap className="h-16 w-16 mb-4 opacity-30" />
            ) : mode === 'rag' ? (
              <FileText className="h-16 w-16 mb-4 opacity-30" />
            ) : (
              <Bot className="h-16 w-16 mb-4 opacity-30"
            )}
            <h3 className="text-lg font-medium text-dark-900 dark:text-dark-100 mb-2">
              {mode === 'agent' ? 'Start an agent workflow' : mode === 'rag' ? 'Ask a question with RAG' : 'Start a conversation'}
            </h3>
            <p className="text-sm max-w-md">
              {mode === 'agent' ? 'Describe a complex task and the agent will use tools to solve it step by step.' : mode === 'rag' ? 'Ask questions about your documents. The system will retrieve relevant context and generate answers.' : 'Send a message to start chatting.'}
            </p>
          </div>
        ) : (
          messages.map((message) => (
            <MessageBubble key={message.id} message={message} />
          ))
        )}
        {streaming && (
          <div className="flex items-start gap-3">
            <div className="h-8 w-8 rounded-full bg-primary-100 dark:bg-primary-900/30 flex items-center justify-center flex-shrink-0">
              <Bot className="h-4 w-4 text-primary-600" />
            </div>
            <div className="flex-1">
              <LoadingSpinner size="sm" />
            </div>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* Input Area */}
      <div className="border-t border-dark-200 dark:border-dark-700 pt-4">
        <form onSubmit={handleSubmit(onSubmit)} className="flex flex-col gap-3">
          {/* Mode-specific options */}
          {(mode === 'rag' || mode === 'chat') && (
            <div className="flex flex-wrap items-center gap-4 text-sm text-dark-600 dark:text-dark-400">
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={useRAG}
                  onChange={(e) => setUseRAG(e.target.checked)}
                  className="rounded border-dark-300 text-primary-600 focus:ring-primary-500"
                />
                Use RAG
              </label>
              <label className="flex items-center gap-2 cursor-pointer">
                <span>Top K:</span>
                <select
                  value={topK}
                  onChange={(e) => setTopK(Number(e.target.value))}
                  className="input w-auto px-2 py-1 text-sm"
                >
                  {[3, 5, 10, 15, 20].map((k) => (
                    <option key={k} value={k}>{k}</option>
                  ))}
                </select>
              </label>
              <label className="flex items-center gap-2 cursor-pointer">
                <span>Temp:</span>
                <input
                  type="range"
                  min="0"
                  max="2"
                  step="0.1"
                  value={temperature}
                  onChange={(e) => setTemperature(Number(e.target.value))}
                  className="w-24"
                />
                <span className="w-8 text-right">{temperature.toFixed(1)}</span>
              </label>
            </div>
          )}

          <div className="flex items-end gap-2">
            <Textarea
              ref={textareaRef}
              {...register('message')}
              placeholder={streaming ? 'Waiting for response...' : 'Type your message... (Shift+Enter for new line)'}
              rows={1}
              className="flex-1 min-h-[44px] max-h-[200px] resize-none"
              disabled={streaming}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault();
                  handleSubmit(onSubmit)();
                }
              }}
            />
            <Button
              type="submit"
              variant="primary"
              size="lg"
              disabled={streaming || !textareaRef.current?.value.trim()}
              aria-label="Send message"
            >
              {streaming ? <Loader2 className="h-5 w-5 animate-spin" /> : <Send className="h-5 w-5" />}
            </Button>
          </div>

          {errors.message && (
            <p className="text-sm text-red-600 dark:text-red-400">{errors.message.message}</p>
          )}
        </form>
      </div>
    </div>
  );
}

function MessageBubble({ message }: { message: ChatMessage }) {
  const isUser = message.role === 'user';

  return (
    <div className={cn('flex gap-3', isUser && 'flex-row-reverse')}>
      <div className={cn('h-8 w-8 rounded-full flex items-center justify-center flex-shrink-0', isUser ? 'bg-dark-100 dark:bg-dark-800' : 'bg-primary-100 dark:bg-primary-900/30')}>
        {isUser ? (
          <span className="text-sm font-medium text-dark-600 dark:text-dark-400">You</span>
        ) : (
          <Bot className="h-4 w-4 text-primary-600" />
        )}
      </div>
      <div className={cn('flex-1 max-w-[85%]', isUser ? 'text-right' : '')}>
        <div
          className={cn(
            'inline-block px-4 py-2 rounded-2xl text-sm',
            isUser
              ? 'bg-primary-600 text-white rounded-tr-sm'
              : 'bg-dark-100 dark:bg-dark-800 text-dark-900 dark:text-dark-100 rounded-tl-sm'
          )}
        >
          <ReactMarkdown remarkPlugins={[remarkGfm]} rehypePlugins={[rehypeRaw]}>
            {message.content}
          </ReactMarkdown>
        </div>
        <div className={cn('flex items-center gap-2 mt-1 text-xs text-dark-400 dark:text-dark-500', isUser && 'justify-end')}>
          <span>{formatDate(message.created_at)}</span>
          {message.metadata.sources && (
            <Badge variant="info" className="gap-1">
              <FileText className="h-3 w-3" />
              {message.metadata.sources.length} sources
            </Badge>
          )}
          {message.metadata.steps && (
            <Badge variant="primary" className="gap-1">
              <Zap className="h-3 w-3" />
              {message.metadata.steps.length} steps
            </Badge>
          )}
        </div>
      </div>
    </div>
  );
}