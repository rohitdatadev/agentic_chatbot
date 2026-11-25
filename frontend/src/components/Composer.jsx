import React, { useRef, useEffect } from 'react';
import { ArrowUp, Square } from 'lucide-react';

export default function Composer({
  input,
  setInput,
  onSubmit,
  isGenerating,
  onStop,
  backendType,
}) {
  const textareaRef = useRef(null);

  // Auto-resize textarea
  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
      textareaRef.current.style.height = `${Math.min(textareaRef.current.scrollHeight, 200)}px`;
    }
  }, [input]);

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      if (!isGenerating && input.trim()) {
        onSubmit();
      }
    }
  };

  const isApi = backendType === 'api';

  return (
    <div className="composer-outer">
      <div className="composer-container">
        <textarea
          ref={textareaRef}
          className="message-input"
          rows={1}
          placeholder="Send a message... (Shift + Enter for newline)"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          disabled={isGenerating}
          autoFocus
        />

        <div className="composer-toolbar">
          <div className="composer-left-actions">
            <span className="mode-badge">
              <span className={`mode-badge-indicator ${isApi ? 'active' : ''}`} />
              <span>{isApi ? 'Python Backend' : 'Local Sandbox'}</span>
            </span>
          </div>

          <div className="composer-right-actions">
            {isGenerating ? (
              <button className="stop-btn" onClick={onStop} title="Stop generating">
                <Square size={10} fill="currentColor" />
                <span>Stop</span>
              </button>
            ) : (
              <button
                className="send-btn"
                disabled={!input.trim() || isGenerating}
                onClick={onSubmit}
                title="Send message (Enter)"
              >
                <ArrowUp size={16} strokeWidth={2.5} />
              </button>
            )}
          </div>
        </div>
      </div>

      <div className="composer-hint">
        Enter to send &bull; Shift + Enter for newline &bull; Connects seamlessly to your Python / LangGraph backend
      </div>
    </div>
  );
}
