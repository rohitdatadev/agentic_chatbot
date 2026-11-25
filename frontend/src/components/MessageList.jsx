import React, { useState } from 'react';
import { Copy, Check, Sparkles } from 'lucide-react';
import MarkdownRenderer from './MarkdownRenderer';

function AssistantMessage({ msg, isStreaming }) {
  const [copied, setCopied] = useState(false);

  const handleCopy = () => {
    navigator.clipboard.writeText(msg.content);
    setCopied(true);
    setTimeout(() => setCopied(false), 1600);
  };

  return (
    <div className="message-row assistant">
      <div className="message-avatar">
        <Sparkles size={14} />
      </div>
      <div className="message-content-wrapper">
        <div className="message-bubble">
          <MarkdownRenderer content={msg.content} />
          {isStreaming && <span className="streaming-cursor" />}
        </div>
        {!isStreaming && (
          <div className="message-actions">
            <button className="msg-action-btn" onClick={handleCopy} title="Copy response">
              {copied ? <Check size={12} /> : <Copy size={12} />}
              <span>{copied ? 'Copied' : 'Copy'}</span>
            </button>
            {msg.latency && (
              <span className="message-latency">{msg.latency}</span>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

export default function MessageList({ messages, isStreaming, currentStreamingContent }) {
  return (
    <div className="messages-stream">
      {messages.map((msg, index) => {
        if (msg.role === 'user') {
          return (
            <div key={index} className="message-row user">
              <div className="message-content-wrapper">
                <div className="message-bubble">{msg.content}</div>
              </div>
            </div>
          );
        }

        return <AssistantMessage key={index} msg={msg} isStreaming={false} />;
      })}

      {isStreaming && (
        <AssistantMessage
          msg={{ role: 'assistant', content: currentStreamingContent }}
          isStreaming={true}
        />
      )}
    </div>
  );
}
