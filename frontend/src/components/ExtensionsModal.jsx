import React, { useState, useEffect } from 'react';
import { X, Plug, Check, Trash2, Power, AlertCircle, Loader2 } from 'lucide-react';

export default function ExtensionsModal({ isOpen, onClose, backendBase }) {
  const [extensions, setExtensions] = useState([]);
  const [loading, setLoading] = useState(false);
  const [busyId, setBusyId] = useState(null);
  const [errorMsg, setErrorMsg] = useState('');
  const [envInputs, setEnvInputs] = useState({});

  const fetchExtensions = async () => {
    setLoading(true);
    setErrorMsg('');
    try {
      const res = await fetch(`${backendBase}/api/integrations`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      setExtensions(data);
    } catch (err) {
      setErrorMsg(`Failed to load extensions: ${err.message}`);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (isOpen) {
      fetchExtensions();
    }
  }, [isOpen]);

  useEffect(() => {
    const onMessage = (event) => {
      const data = event?.data;
      if (!data || typeof data !== 'object') return;
      if (data.type === 'oauth_success') {
        setBusyId(null);
        fetchExtensions();
      } else if (data.type === 'oauth_error') {
        setBusyId(null);
        setErrorMsg(data.error || 'OAuth authorization failed.');
      }
    };
    window.addEventListener('message', onMessage);
    return () => window.removeEventListener('message', onMessage);
  }, []);

  if (!isOpen) return null;

  const handleOAuthConnect = (ext) => {
    setBusyId(ext.id);
    setErrorMsg('');
    const popup = window.open(
      `${backendBase}/api/integrations/${ext.id}/oauth/start`,
      `oauth_${ext.id}`,
      'width=620,height=720'
    );
    if (!popup) {
      setBusyId(null);
      setErrorMsg('Popup was blocked by the browser. Please allow popups for this site.');
    }
  };

  const handleEnvChange = (extId, key, val) => {
    setEnvInputs((prev) => ({
      ...prev,
      [extId]: { ...(prev[extId] || {}), [key]: val },
    }));
  };

  const handleInstall = async (ext) => {
    setBusyId(ext.id);
    setErrorMsg('');
    try {
      const res = await fetch(`${backendBase}/api/integrations/${ext.id}/install`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ env_config: envInputs[ext.id] || {} }),
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || `HTTP ${res.status}`);
      }
      await fetchExtensions();
    } catch (err) {
      setErrorMsg(err.message);
    } finally {
      setBusyId(null);
    }
  };

  const handleToggle = async (ext) => {
    setBusyId(ext.id);
    setErrorMsg('');
    try {
      const res = await fetch(`${backendBase}/api/integrations/${ext.id}/toggle`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ enabled: !ext.enabled }),
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || `HTTP ${res.status}`);
      }
      await fetchExtensions();
    } catch (err) {
      setErrorMsg(err.message);
    } finally {
      setBusyId(null);
    }
  };

  const handleUninstall = async (ext) => {
    setBusyId(ext.id);
    setErrorMsg('');
    try {
      const res = await fetch(`${backendBase}/api/integrations/${ext.id}`, {
        method: 'DELETE',
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      await fetchExtensions();
    } catch (err) {
      setErrorMsg(err.message);
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div
        className="modal-card"
        style={{ maxWidth: '620px', width: '92%', maxHeight: '82vh', display: 'flex', flexDirection: 'column' }}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="modal-header">
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <Plug size={18} />
            <h3>MCP Extensions</h3>
          </div>
          <button className="icon-btn" onClick={onClose} title="Close">
            <X size={18} />
          </button>
        </div>

        <div className="modal-body" style={{ overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '12px' }}>
          <p style={{ fontSize: '0.85rem', opacity: 0.8, margin: 0 }}>
            Install backend-approved MCP extensions. Mutating tools automatically require your approval before running.
          </p>

          {errorMsg && (
            <div style={{ padding: '10px 12px', borderRadius: '8px', background: 'rgba(239,68,68,0.12)', color: '#ef4444', fontSize: '0.85rem', display: 'flex', alignItems: 'center', gap: '8px' }}>
              <AlertCircle size={15} />
              <span>{errorMsg}</span>
            </div>
          )}

          {loading && extensions.length === 0 ? (
            <div style={{ padding: '24px', textAlign: 'center', opacity: 0.7 }}>Loading approved extensions...</div>
          ) : (
            extensions.map((ext) => {
              const isBusy = busyId === ext.id;
              return (
                <div
                  key={ext.id}
                  style={{
                    border: '1px solid var(--border-color, rgba(255,255,255,0.12))',
                    borderRadius: '10px',
                    padding: '12px 14px',
                    display: 'flex',
                    flexDirection: 'column',
                    gap: '10px',
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '12px' }}>
                    <div>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                        <strong>{ext.name}</strong>
                        <span style={{ fontSize: '0.72rem', padding: '2px 7px', borderRadius: '999px', background: 'rgba(128,128,128,0.18)' }}>
                          {ext.category}
                        </span>
                        {ext.installed && ext.enabled && (
                          <span style={{ fontSize: '0.72rem', padding: '2px 7px', borderRadius: '999px', background: 'rgba(22,163,74,0.18)', color: '#22c55e', display: 'inline-flex', alignItems: 'center', gap: '4px' }}>
                            <Check size={11} /> Active ({ext.tool_count} tools)
                          </span>
                        )}
                      </div>
                      <p style={{ fontSize: '0.83rem', opacity: 0.8, margin: '4px 0 0' }}>{ext.description}</p>
                      {ext.error && (
                        <p style={{ fontSize: '0.78rem', color: '#ef4444', margin: '4px 0 0' }}>Error: {ext.error}</p>
                      )}
                    </div>

                    <div style={{ display: 'flex', gap: '6px', flexShrink: 0 }}>
                      {!ext.installed ? (
                        ext.oauth_configured ? (
                          <button
                            className="action-btn-subtle"
                            disabled={isBusy}
                            onClick={() => handleOAuthConnect(ext)}
                            style={{ padding: '6px 12px', fontWeight: 600, background: 'rgba(59,130,246,0.18)', color: '#60a5fa' }}
                          >
                            {isBusy ? <Loader2 size={14} /> : `Connect ${ext.name}`}
                          </button>
                        ) : (
                          <button
                            className="action-btn-subtle"
                            disabled={isBusy}
                            onClick={() => handleInstall(ext)}
                            style={{ padding: '6px 12px', fontWeight: 600 }}
                          >
                            {isBusy ? <Loader2 size={14} /> : 'Install'}
                          </button>
                        )
                      ) : (
                        <>
                          <button
                            className="action-btn-subtle"
                            disabled={isBusy}
                            onClick={() => handleToggle(ext)}
                            title={ext.enabled ? 'Disable' : 'Enable'}
                            style={{ padding: '6px 10px' }}
                          >
                            <Power size={14} />
                            <span>{ext.enabled ? 'Disable' : 'Enable'}</span>
                          </button>
                          <button
                            className="action-btn-subtle"
                            disabled={isBusy}
                            onClick={() => handleUninstall(ext)}
                            title="Uninstall"
                            style={{ padding: '6px 10px', color: '#ef4444' }}
                          >
                            <Trash2 size={14} />
                          </button>
                        </>
                      )}
                    </div>
                  </div>

                  {!ext.installed && !ext.oauth_configured && ext.required_env && ext.required_env.length > 0 && (
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
                      {ext.required_env.map((envKey) => (
                        <input
                          key={envKey}
                          type="password"
                          placeholder={`Enter ${envKey}`}
                          value={(envInputs[ext.id] || {})[envKey] || ''}
                          onChange={(e) => handleEnvChange(ext.id, envKey, e.target.value)}
                          style={{
                            padding: '7px 10px',
                            borderRadius: '6px',
                            border: '1px solid var(--border-color, rgba(255,255,255,0.15))',
                            background: 'transparent',
                            color: 'inherit',
                            fontSize: '0.82rem',
                          }}
                        />
                      ))}
                    </div>
                  )}
                </div>
              );
            })
          )}
        </div>
      </div>
    </div>
  );
}
