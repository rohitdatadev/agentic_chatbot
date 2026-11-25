import React from 'react';

const STARTERS = [
  {
    tag: 'Architecture',
    prompt: 'Explain how LangGraph manages cyclic agent states compared to Linear DAGs',
  },
  {
    tag: 'Backend',
    prompt: 'Write an async Python streaming generator function for Server-Sent Events (SSE)',
  },
  {
    tag: 'LangGraph',
    prompt: 'Design a clean state schema for a multi-turn reasoning chatbot with tool calling',
  },
  {
    tag: 'FastAPI',
    prompt: 'Write a minimal FastAPI endpoint to serve chat completions with streaming',
  },
];

export default function EmptyState({ onSelectPrompt }) {
  return (
    <div className="empty-state">
      <div className="empty-badge">Workspace</div>
      <h1 className="empty-title">What are we building today?</h1>
      <p className="empty-subtitle">
        A clean, distraction-free interface for your Python & LangGraph workflows.
      </p>

      <div className="prompt-starters-grid">
        {STARTERS.map((s, idx) => (
          <button
            key={idx}
            className="starter-card"
            onClick={() => onSelectPrompt(s.prompt)}
          >
            <span className="starter-tag">{s.tag}</span>
            <span className="starter-text">{s.prompt}</span>
          </button>
        ))}
      </div>
    </div>
  );
}
