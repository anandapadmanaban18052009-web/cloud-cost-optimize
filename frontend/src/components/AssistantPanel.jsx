import React, { useState } from 'react';
import { api } from '../api';
import { ChatIcon, SparklesIcon } from './Icons';

const STARTER_QUESTIONS = [
  'Why are my cloud costs high this month?',
  'Which servers are idle right now?',
  'How much can I save per year?',
  'When are high and low demand periods?',
  'Tell me about prod-auth-cluster',
  'How does administrator approval work?',
];

export default function AssistantPanel({ compact = false }) {
  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      text:
        'Hi! I am your **AI Cost Assistant**. Ask me in plain English why cloud expenses increased, which servers are idle, when peak traffic occurs, or how much you can save before approving changes.',
      highlights: ['Simulated Sandbox Active', 'ML Forecasts Ready'],
    },
  ]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);

  const sendQuestion = async (questionText) => {
    const q = questionText.trim();
    if (!q || loading) return;
    setInput('');
    setMessages((prev) => [...prev, { role: 'user', text: q }]);
    setLoading(true);
    try {
      const res = await api.askAssistant(q);
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          text: res.answer,
          highlights: res.highlights || [],
          followups: res.suggested_followups || [],
        },
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', text: `Unable to reach assistant API: ${err.message}` },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const formatLine = (line) => {
    // Simple bold + inline code formatter for clean readable assistant replies
    const parts = line.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
    return parts.map((part, idx) => {
      if (part.startsWith('**') && part.endsWith('**')) {
        return <strong key={idx}>{part.slice(2, -2)}</strong>;
      }
      if (part.startsWith('`') && part.endsWith('`')) {
        return <code key={idx} className="inline-code">{part.slice(1, -1)}</code>;
      }
      return <React.Fragment key={idx}>{part}</React.Fragment>;
    });
  };

  return (
    <section className={`card assistant-card ${compact ? 'assistant-compact' : ''}`}>
      <div className="card-header">
        <div>
          <h3>
            <ChatIcon size={17} /> AI Cost Assistant
          </h3>
          <p className="card-sub">
            Beginner-friendly explanations powered by live telemetry, ML predictions &amp; optimization analysis
          </p>
        </div>
        <span className="badge badge-green">
          <SparklesIcon size={12} /> Grounded in Live Fleet Data
        </span>
      </div>

      <div className="starter-chips">
        {STARTER_QUESTIONS.map((q) => (
          <button key={q} className="chip-btn" onClick={() => sendQuestion(q)}>
            {q}
          </button>
        ))}
      </div>

      <div className="chat-stream">
        {messages.map((m, idx) => (
          <div key={idx} className={`chat-msg ${m.role}`}>
            <div className="chat-bubble">
              {m.text.split('\n').map((line, lIdx) => (
                <p key={lIdx}>{formatLine(line)}</p>
              ))}
              {m.highlights && m.highlights.length > 0 && (
                <div className="chat-highlights">
                  {m.highlights.map((h) => (
                    <span key={h} className="badge badge-cyan">{h}</span>
                  ))}
                </div>
              )}
              {m.followups && m.followups.length > 0 && (
                <div className="chat-followups">
                  {m.followups.map((f) => (
                    <button key={f} className="chip-btn small" onClick={() => sendQuestion(f)}>
                      {f}
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>
        ))}
        {loading && <div className="chat-msg assistant"><div className="chat-bubble muted">Analyzing fleet metrics...</div></div>}
      </div>

      <form
        className="chat-input-row"
        onSubmit={(e) => {
          e.preventDefault();
          sendQuestion(input);
        }}
      >
        <input
          type="text"
          className="text-input full"
          placeholder="Ask e.g. 'Why did spend spike?' or 'Tell me about dev-sandbox-ml'..."
          value={input}
          onChange={(e) => setInput(e.target.value)}
        />
        <button type="submit" className="btn-primary" disabled={loading || !input.trim()}>
          Ask AI
        </button>
      </form>
    </section>
  );
}
