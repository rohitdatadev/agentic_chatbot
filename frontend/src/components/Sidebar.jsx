import React from 'react';
import { MessageSquare, Plus, Settings, X } from 'lucide-react';

export default function Sidebar({
  isOpen,
  threads,
  activeThreadId,
  onSelectThread,
  onNewThread,
  onDeleteThread,
  backendSettings,
  onOpenSettings,
}) {
  const isApi = backendSettings.type === 'api';

  return (
    <aside className={`sidebar ${!isOpen ? 'collapsed' : ''}`}>
      <div className="sidebar-header">
        <div className="brand">
          <div className="brand-glyph">
            <MessageSquare size={16} />
          </div>
          <span className="brand-name">Chat</span>
        </div>
        <button
          className="icon-btn"
          onClick={onNewThread}
          title="New Thread (⌘K / Ctrl+K)"
        >
          <Plus size={16} />
        </button>
      </div>

      <div className="sidebar-section-title">Recent Conversations</div>

      <div className="chat-history-list">
        {threads.map((thread) => {
          const isActive = thread.id === activeThreadId;
          return (
            <div
              key={thread.id}
              className={`history-item ${isActive ? 'active' : ''}`}
              onClick={() => onSelectThread(thread.id)}
            >
              <span className="history-item-title">{thread.title || 'New Thread'}</span>
              <button
                className="history-item-del"
                title="Delete thread"
                onClick={(e) => {
                  e.stopPropagation();
                  onDeleteThread(thread.id);
                }}
              >
                <X size={13} />
              </button>
            </div>
          );
        })}
      </div>

      <div className="sidebar-footer">
        <div
          className="backend-status-pill"
          onClick={onOpenSettings}
          title="Click to configure Python backend"
        >
          <span className={`status-dot ${isApi ? 'connected' : ''}`} />
          <span className="status-label">
            {isApi ? 'Python API' : 'Demo Mode'}
          </span>
        </div>

        <button
          className="icon-btn"
          onClick={onOpenSettings}
          title="Backend Settings"
        >
          <Settings size={16} />
        </button>
      </div>
    </aside>
  );
}
