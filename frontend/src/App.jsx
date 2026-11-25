import React, { useState, useEffect, useRef } from 'react';
import Sidebar from './components/Sidebar';
import Header from './components/Header';
import EmptyState from './components/EmptyState';
import MessageList from './components/MessageList';
import Composer from './components/Composer';
import SettingsModal from './components/SettingsModal';

const SETTINGS_KEY = 'rohitp_react_settings_v1';
const THEME_KEY = 'rohitp_react_theme_v1';
const BACKEND_BASE = 'http://localhost:8000';

function createFallbackThread(id = null, title = 'New Thread') {
  return {
    id: id || ('thread_' + Date.now() + '_' + Math.random().toString(36).substr(2, 6)),
    title,
    messages: [],
    created_at: new Date().toISOString(),
  };
}

export default function App() {
  // Theme state
  const [theme, setTheme] = useState(() => {
    return localStorage.getItem(THEME_KEY) || 'dark';
  });

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem(THEME_KEY, theme);
  }, [theme]);

  const toggleTheme = () => {
    setTheme((prev) => (prev === 'dark' ? 'light' : 'dark'));
  };

  // Settings state
  const [settings, setSettings] = useState(() => {
    try {
      const saved = localStorage.getItem(SETTINGS_KEY);
      if (saved) return JSON.parse(saved);
    } catch (e) {
      console.error('Failed to load settings', e);
    }
    return {
      type: 'api',
      endpoint: `${BACKEND_BASE}/api/chat`,
      streamMode: 'stream',
    };
  });

  const handleSaveSettings = (newSettings) => {
    setSettings(newSettings);
    localStorage.setItem(SETTINGS_KEY, JSON.stringify(newSettings));
  };

  // Conversations / Threads state
  const [threads, setThreads] = useState([]);
  const [activeThreadId, setActiveThreadId] = useState(null);

  // UI state
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [settingsModalOpen, setSettingsModalOpen] = useState(false);
  const [input, setInput] = useState('');
  const [isGenerating, setIsGenerating] = useState(false);
  const [currentStreamingContent, setCurrentStreamingContent] = useState('');

  const abortControllerRef = useRef(null);
  const messagesEndRef = useRef(null);

  // Load conversations from PostgreSQL on mount
  useEffect(() => {
    async function fetchConversations() {
      if (settings.type === 'api') {
        try {
          const res = await fetch(`${BACKEND_BASE}/api/conversations`);
          if (res.ok) {
            const list = await res.json();
            if (Array.isArray(list) && list.length > 0) {
              setThreads(list);
              setActiveThreadId(list[0].id);
              await loadThreadMessages(list[0].id);
              return;
            }
          }
        } catch (err) {
          console.warn('Backend not yet reachable on startup, creating local thread:', err);
        }
      }
      // Fallback local thread
      const fresh = createFallbackThread();
      setThreads([fresh]);
      setActiveThreadId(fresh.id);
    }

    fetchConversations();
  }, []);

  // Fetch full message history for a conversation from PostgreSQL
  const loadThreadMessages = async (threadId) => {
    if (!threadId || settings.type !== 'api') return;
    try {
      const res = await fetch(`${BACKEND_BASE}/api/conversations/${threadId}`);
      if (res.ok) {
        const detail = await res.json();
        setThreads((prev) =>
          prev.map((t) =>
            t.id === threadId
              ? { ...t, messages: detail.messages || [], title: detail.title }
              : t
          )
        );
      }
    } catch (err) {
      console.error(`Failed to load messages for thread ${threadId}:`, err);
    }
  };

  const handleSelectThread = async (id) => {
    setActiveThreadId(id);
    await loadThreadMessages(id);
  };

  const activeThread = threads.find((t) => t.id === activeThreadId) || threads[0] || createFallbackThread();

  // Auto-scroll to bottom
  const scrollToBottom = () => {
    if (messagesEndRef.current) {
      messagesEndRef.current.scrollTop = messagesEndRef.current.scrollHeight;
    }
  };

  useEffect(() => {
    scrollToBottom();
  }, [activeThread?.messages, currentStreamingContent]);

  // Global shortcut: ⌘K or Ctrl+K for new chat
  useEffect(() => {
    const handleKeyDown = (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key === 'k') {
        e.preventDefault();
        handleNewThread();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [activeThreadId]);

  // Create new thread in PostgreSQL
  const handleNewThread = async () => {
    const newId = `thread_${Date.now()}_${Math.random().toString(36).substr(2, 6)}`;
    if (settings.type === 'api') {
      try {
        const res = await fetch(`${BACKEND_BASE}/api/conversations`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ id: newId, title: 'New Thread' })
        });
        if (res.ok) {
          const item = await res.json();
          setThreads((prev) => [{ ...item, messages: [] }, ...prev]);
          setActiveThreadId(item.id);
          return;
        }
      } catch (err) {
        console.warn('Backend failed to create conversation, falling back locally:', err);
      }
    }

    const localFresh = createFallbackThread(newId);
    setThreads((prev) => [localFresh, ...prev]);
    setActiveThreadId(localFresh.id);
  };

  // Delete conversation from PostgreSQL
  const handleDeleteThread = async (threadId) => {
    if (settings.type === 'api') {
      try {
        await fetch(`${BACKEND_BASE}/api/conversations/${threadId}`, { method: 'DELETE' });
      } catch (err) {
        console.warn('Failed to delete conversation on backend:', err);
      }
    }

    setThreads((prev) => {
      const filtered = prev.filter((t) => t.id !== threadId);
      if (filtered.length === 0) {
        handleNewThread();
        return [];
      }
      if (activeThreadId === threadId) {
        const nextActive = filtered[0].id;
        setActiveThreadId(nextActive);
        loadThreadMessages(nextActive);
      }
      return filtered;
    });
  };

  const handleClearThread = () => {
    setThreads((prev) =>
      prev.map((t) =>
        t.id === activeThreadId
          ? { ...t, messages: [], title: 'New Thread' }
          : t
      )
    );
  };

  // Message Submission & Incremental SSE Streaming
  const handleSubmitMessage = async (customText) => {
    const textToSend = (customText || input).trim();
    if (!textToSend || isGenerating) return;

    const currentThreadId = activeThreadId || activeThread.id;

    // Build optimistic user message
    const userMessage = {
      id: `msg_user_${Date.now()}`,
      conversation_id: currentThreadId,
      role: 'user',
      content: textToSend,
      created_at: new Date().toISOString(),
    };

    // Append to UI immediately with optimistic title if it was 'New Thread'
    setThreads((prev) =>
      prev.map((t) =>
        t.id === currentThreadId
          ? {
              ...t,
              title: (!t.title || t.title === 'New Thread') ? (textToSend.slice(0, 28) + (textToSend.length > 28 ? '...' : '')) : t.title,
              messages: [...(t.messages || []), userMessage]
            }
          : t
      )
    );

    setInput('');
    setIsGenerating(true);
    setCurrentStreamingContent('');

    const controller = new AbortController();
    abortControllerRef.current = controller;
    const startTime = performance.now();

    try {
      let finalContent = '';
      let generatedTitle = null;

      if (settings.type === 'api') {
        // Stream from FastAPI + LangGraph
        const streamResult = await streamFromApi(currentThreadId, textToSend, controller.signal);
        finalContent = streamResult.content;
        generatedTitle = streamResult.title;
      } else {
        // Local simulation fallback
        finalContent = await simulateLocalStream(textToSend, controller.signal);
      }

      const elapsed = ((performance.now() - startTime) / 1000).toFixed(1);
      const assistantMessage = {
        id: `msg_ast_${Date.now()}`,
        conversation_id: currentThreadId,
        role: 'assistant',
        content: finalContent,
        latency: `${elapsed}s`,
        created_at: new Date().toISOString(),
      };

      setThreads((prev) =>
        prev.map((t) =>
          t.id === currentThreadId
            ? {
                ...t,
                title: generatedTitle || t.title,
                messages: [...(t.messages || []), assistantMessage],
              }
            : t
        )
      );
    } catch (err) {
      if (err.name !== 'AbortError') {
        const errorMessage = {
          id: `msg_err_${Date.now()}`,
          conversation_id: currentThreadId,
          role: 'assistant',
          content: `⚠️ **Error**: ${err.message || 'Failed to connect to backend.'}`,
          created_at: new Date().toISOString(),
        };
        setThreads((prev) =>
          prev.map((t) =>
            t.id === currentThreadId
              ? { ...t, messages: [...(t.messages || []), errorMessage] }
              : t
          )
        );
      } else if (currentStreamingContent) {
        const partialMessage = {
          id: `msg_partial_${Date.now()}`,
          conversation_id: currentThreadId,
          role: 'assistant',
          content: currentStreamingContent + '\n\n*(Generation stopped)*',
          created_at: new Date().toISOString(),
        };
        setThreads((prev) =>
          prev.map((t) =>
            t.id === currentThreadId
              ? { ...t, messages: [...(t.messages || []), partialMessage] }
              : t
          )
        );
      }
    } finally {
      setIsGenerating(false);
      setCurrentStreamingContent('');
      abortControllerRef.current = null;
    }
  };

  const handleStopGeneration = () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
  };

  // SSE Stream Consumer for FastAPI + LangGraph Backend
  const streamFromApi = async (threadId, prompt, signal) => {
    // Single source of truth: send only thread_id and prompt
    const response = await fetch(settings.endpoint, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        thread_id: threadId,
        content: prompt,
      }),
      signal,
    });

    if (!response.ok) {
      throw new Error(`Server returned HTTP ${response.status}: ${response.statusText}`);
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let accumulated = '';
    let autoTitle = null;
    let partialChunk = '';

    readLoop: while (true) {
      const { done, value } = await reader.read();
      if (done) break readLoop;

      const chunk = decoder.decode(value, { stream: true });
      partialChunk += chunk;

      const lines = partialChunk.split('\n');
      partialChunk = lines.pop();

      for (const line of lines) {
        const trimmed = line.trim();
        if (!trimmed) continue;
        if (trimmed.startsWith('data:')) {
          const dataStr = trimmed.replace(/^data:\s*/, '');
          if (dataStr === '[DONE]') {
            break readLoop;
          }
          try {
            const parsed = JSON.parse(dataStr);
            if (parsed.delta) {
              accumulated += parsed.delta;
              setCurrentStreamingContent(accumulated);
            }
            if (parsed.title) {
              autoTitle = parsed.title;
              setThreads((prev) =>
                prev.map((t) =>
                  t.id === threadId ? { ...t, title: parsed.title } : t
                )
              );
            }
          } catch {
            accumulated += dataStr + ' ';
            setCurrentStreamingContent(accumulated);
          }
        }
      }
    }

    try {
      await reader.cancel();
    } catch (_) {}

    return { content: accumulated, title: autoTitle };
  };

  // Local simulated stream fallback
  const simulateLocalStream = async (prompt, signal) => {
    const responseText = `I've received your query: "${prompt}".\n\nPostgreSQL persistence is active on the backend!`;
    const words = responseText.split(/(\s+)/);
    let accumulated = '';

    for (let i = 0; i < words.length; i++) {
      if (signal.aborted) throw new DOMException('Aborted', 'AbortError');
      accumulated += words[i];
      setCurrentStreamingContent(accumulated);
      await new Promise((r) => setTimeout(r, 10));
    }

    return accumulated;
  };

  const hasMessages = activeThread && activeThread.messages && activeThread.messages.length > 0;

  return (
    <div className="app-layout">
      <Sidebar
        isOpen={sidebarOpen}
        threads={threads}
        activeThreadId={activeThreadId}
        onSelectThread={handleSelectThread}
        onNewThread={handleNewThread}
        onDeleteThread={handleDeleteThread}
        backendSettings={settings}
        onOpenSettings={() => setSettingsModalOpen(true)}
      />

      <main className="chat-main">
        <Header
          onToggleSidebar={() => setSidebarOpen((prev) => !prev)}
          activeThreadTitle={activeThread?.title}
          onClearThread={handleClearThread}
          theme={theme}
          onToggleTheme={toggleTheme}
        />

        <section className="messages-container" ref={messagesEndRef}>
          {!hasMessages && !isGenerating ? (
            <EmptyState onSelectPrompt={(p) => handleSubmitMessage(p)} />
          ) : (
            <MessageList
              messages={activeThread?.messages || []}
              isStreaming={isGenerating}
              currentStreamingContent={currentStreamingContent}
            />
          )}
        </section>

        <Composer
          input={input}
          setInput={setInput}
          onSubmit={() => handleSubmitMessage()}
          isGenerating={isGenerating}
          onStop={handleStopGeneration}
          backendType={settings.type}
        />
      </main>

      <SettingsModal
        isOpen={settingsModalOpen}
        onClose={() => setSettingsModalOpen(false)}
        settings={settings}
        onSave={handleSaveSettings}
      />
    </div>
  );
}
