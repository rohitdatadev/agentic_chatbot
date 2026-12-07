import React from 'react';
import { PanelLeft, Trash2, Sun, Moon, Plug } from 'lucide-react';

export default function Header({
  onToggleSidebar,
  activeThreadTitle,
  onClearThread,
  onOpenExtensions,
  theme,
  onToggleTheme,
}) {
  return (
    <header className="top-nav">
      <div className="nav-left">
        <button
          className="icon-btn"
          onClick={onToggleSidebar}
          title="Toggle Sidebar"
        >
          <PanelLeft size={17} />
        </button>
        <div className="active-chat-title">
          {activeThreadTitle || 'New Thread'}
        </div>
      </div>

      <div className="nav-right">
        <button
          className="action-btn-subtle"
          onClick={onOpenExtensions}
          title="Manage MCP Extensions"
        >
          <Plug size={13} />
          <span>Extensions</span>
        </button>
        <button
          className="action-btn-subtle"
          onClick={onClearThread}
          title="Clear messages in this thread"
        >
          <Trash2 size={13} />
          <span>Clear</span>
        </button>
        <button
          className="icon-btn"
          onClick={onToggleTheme}
          title={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`}
        >
          {theme === 'dark' ? <Sun size={16} /> : <Moon size={16} />}
        </button>
      </div>
    </header>
  );
}
