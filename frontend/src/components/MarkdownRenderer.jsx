import React, { useState } from 'react';
import { Copy, Check } from 'lucide-react';

function CodeBlock({ language, code }) {
  const [copied, setCopied] = useState(false);

  const handleCopy = () => {
    navigator.clipboard.writeText(code);
    setCopied(true);
    setTimeout(() => setCopied(false), 1600);
  };

  return (
    <div className="code-block-wrapper">
      <div className="code-block-header">
        <span>{language || 'code'}</span>
        <button className="code-copy-btn" onClick={handleCopy} title="Copy code">
          {copied ? <Check size={12} /> : <Copy size={12} />}
          <span>{copied ? 'Copied!' : 'Copy'}</span>
        </button>
      </div>
      <pre>
        <code>{code}</code>
      </pre>
    </div>
  );
}

export default function MarkdownRenderer({ content }) {
  if (!content) return null;

  // Split by code blocks ```lang ... ```
  const codeBlockRegex = /```([a-zA-Z0-9_-]*)\n([\s\S]*?)```/g;
  const elements = [];
  let lastIndex = 0;
  let match;

  const renderInlineFormattedText = (rawText, blockKey) => {
    const lines = rawText.split('\n');
    return lines.map((line, lIdx) => {
      // Headers
      if (line.startsWith('### ')) {
        return (
          <h4 key={`${blockKey}-h4-${lIdx}`} style={{ fontSize: '15px', fontWeight: 600, margin: '14px 0 6px' }}>
            {parseSpans(line.replace('### ', ''))}
          </h4>
        );
      }
      if (line.startsWith('## ')) {
        return (
          <h3 key={`${blockKey}-h3-${lIdx}`} style={{ fontSize: '16.5px', fontWeight: 600, margin: '16px 0 8px' }}>
            {parseSpans(line.replace('## ', ''))}
          </h3>
        );
      }
      if (line.startsWith('# ')) {
        return (
          <h2 key={`${blockKey}-h2-${lIdx}`} style={{ fontSize: '18px', fontWeight: 600, margin: '18px 0 8px' }}>
            {parseSpans(line.replace('# ', ''))}
          </h2>
        );
      }

      // Blockquotes
      if (line.startsWith('> ')) {
        return (
          <blockquote key={`${blockKey}-bq-${lIdx}`}>
            {parseSpans(line.replace('> ', ''))}
          </blockquote>
        );
      }

      // Unordered lists
      if (line.match(/^\s*-\s+/)) {
        return (
          <ul key={`${blockKey}-ul-${lIdx}`} style={{ margin: '4px 0 4px 20px' }}>
            <li>{parseSpans(line.replace(/^\s*-\s+/, ''))}</li>
          </ul>
        );
      }

      // Ordered lists
      if (line.match(/^\s*\d+\.\s+/)) {
        return (
          <ol key={`${blockKey}-ol-${lIdx}`} style={{ margin: '4px 0 4px 20px' }}>
            <li>{parseSpans(line.replace(/^\s*\d+\.\s+/, ''))}</li>
          </ol>
        );
      }

      // Empty line / paragraph break
      if (!line.trim()) {
        return <div key={`${blockKey}-sp-${lIdx}`} style={{ height: '8px' }} />;
      }

      // Regular paragraph line
      return (
        <p key={`${blockKey}-p-${lIdx}`} style={{ marginBottom: '6px' }}>
          {parseSpans(line)}
        </p>
      );
    });
  };

  const parseSpans = (text) => {
    // Splits by inline code `...`
    const parts = text.split(/(`[^`]+`)/g);
    return parts.map((part, pIdx) => {
      if (part.startsWith('`') && part.endsWith('`')) {
        return (
          <code key={pIdx} className="inline-code">
            {part.slice(1, -1)}
          </code>
        );
      }

      // Bold **...**
      const boldParts = part.split(/(\*\*[^*]+\*\*)/g);
      return boldParts.map((bPart, bIdx) => {
        if (bPart.startsWith('**') && bPart.endsWith('**')) {
          return <strong key={`${pIdx}-${bIdx}`}>{bPart.slice(2, -2)}</strong>;
        }
        // Italic *...*
        const italicParts = bPart.split(/(\*[^*]+\*)/g);
        return italicParts.map((iPart, iIdx) => {
          if (iPart.startsWith('*') && iPart.endsWith('*')) {
            return <em key={`${pIdx}-${bIdx}-${iIdx}`}>{iPart.slice(1, -1)}</em>;
          }
          return iPart;
        });
      });
    });
  };

  while ((match = codeBlockRegex.exec(content)) !== null) {
    const textBefore = content.substring(lastIndex, match.index);
    if (textBefore) {
      elements.push(
        <div key={`txt-${lastIndex}`}>
          {renderInlineFormattedText(textBefore, `pre-${lastIndex}`)}
        </div>
      );
    }

    const language = match[1];
    const code = match[2];
    elements.push(
      <CodeBlock key={`code-${match.index}`} language={language} code={code} />
    );

    lastIndex = match.index + match[0].length;
  }

  const remainingText = content.substring(lastIndex);
  if (remainingText) {
    elements.push(
      <div key={`txt-${lastIndex}`}>
        {renderInlineFormattedText(remainingText, `post-${lastIndex}`)}
      </div>
    );
  }

  return <>{elements}</>;
}
