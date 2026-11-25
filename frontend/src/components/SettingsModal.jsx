import React, { useState } from 'react';
import { X, CheckCircle2, AlertCircle } from 'lucide-react';

export default function SettingsModal({
  isOpen,
  onClose,
  settings,
  onSave,
}) {
  const [formData, setFormData] = useState({ ...settings });
  const [testStatus, setTestStatus] = useState(null); // { type: 'success'|'error'|'loading', message: '' }

  if (!isOpen) return null;

  const handleTestConnection = async () => {
    setTestStatus({ type: 'loading', message: 'Testing connection to ' + formData.endpoint + '...' });
    try {
      const response = await fetch(formData.endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          messages: [{ role: 'user', content: 'ping' }],
        }),
      });

      if (response.ok) {
        setTestStatus({
          type: 'success',
          message: `Connected successfully! Server returned HTTP ${response.status}`,
        });
      } else {
        setTestStatus({
          type: 'error',
          message: `Server responded with HTTP ${response.status}: ${response.statusText}`,
        });
      }
    } catch (err) {
      setTestStatus({
        type: 'error',
        message: `Connection failed: ${err.message}. Is your Python server running?`,
      });
    }
  };

  const handleSave = () => {
    onSave(formData);
    onClose();
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-dialog" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <div className="modal-title-group">
            <h3>Backend Settings</h3>
            <p>Configure your Python / LangGraph API endpoint</p>
          </div>
          <button className="icon-btn" onClick={onClose} title="Close">
            <X size={18} />
          </button>
        </div>

        <div className="modal-body">
          <div className="form-group">
            <label>Mode</label>
            <select
              className="form-select"
              value={formData.type}
              onChange={(e) => setFormData({ ...formData, type: e.target.value })}
            >
              <option value="mock">Simulated Local Responses (No server needed)</option>
              <option value="api">Python Backend API (FastAPI / LangGraph)</option>
            </select>
          </div>

          {formData.type === 'api' && (
            <div className="form-group">
              <label>API Endpoint URL</label>
              <div className="input-with-button">
                <input
                  type="text"
                  className="form-input"
                  value={formData.endpoint}
                  onChange={(e) => setFormData({ ...formData, endpoint: e.target.value })}
                  placeholder="http://localhost:8000/api/chat"
                />
                <button
                  className="action-btn"
                  onClick={handleTestConnection}
                  disabled={testStatus?.type === 'loading'}
                >
                  {testStatus?.type === 'loading' ? 'Testing...' : 'Test'}
                </button>
              </div>

              {testStatus && (
                <div className={`input-helper ${testStatus.type}`}>
                  {testStatus.type === 'success' && <CheckCircle2 size={12} style={{ display: 'inline', marginRight: 4 }} />}
                  {testStatus.type === 'error' && <AlertCircle size={12} style={{ display: 'inline', marginRight: 4 }} />}
                  {testStatus.message}
                </div>
              )}
            </div>
          )}

          <div className="form-group">
            <label>Response Format</label>
            <select
              className="form-select"
              value={formData.streamMode}
              onChange={(e) => setFormData({ ...formData, streamMode: e.target.value })}
            >
              <option value="stream">Server-Sent Events (SSE Streaming)</option>
              <option value="json">Standard JSON ({`{ "reply": "..." }`})</option>
            </select>
          </div>

          <div className="code-preview-box">
            <div className="preview-header">Expected Python / FastAPI Schema</div>
            <pre className="preview-code">
{`@app.post("/api/chat")
async def chat_endpoint(req: ChatRequest):
    # Returns SSE streaming chunks or JSON
    return StreamingResponse(event_stream(req.messages))`}</pre>
          </div>
        </div>

        <div className="modal-footer">
          <button className="action-btn-subtle" onClick={onClose}>
            Cancel
          </button>
          <button className="action-btn primary" onClick={handleSave}>
            Save Settings
          </button>
        </div>
      </div>
    </div>
  );
}
