import { useState, useEffect, useRef } from 'react';
import { aiService } from '../../services/ai';
import { resourcesService } from '../../services/resources';
import type { ChatHistoryItem, ResourceCitation } from '../../types';
import './ChatPanel.css';

interface ChatDisplayMessage extends ChatHistoryItem {
  citations?: ResourceCitation[];
}

function formatSafeChatHtml(text: string): string {
  const escaped = text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');
  const lines = escaped.split(/\r?\n/);
  const html: string[] = [];
  let inList = false;
  const inline = (s: string) =>
    s
      .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
      .replace(/\*(.*?)\*/g, '<em>$1</em>')
      .replace(/`([^`]+)`/g, '<code>$1</code>');

  for (const raw of lines) {
    const line = raw.trim();
    if (!line) {
      if (inList) {
        html.push('</ul>');
        inList = false;
      }
      continue;
    }
    if (/^[-*•]\s+/.test(line)) {
      if (!inList) {
        html.push('<ul style="margin:6px 0;padding-left:1.1rem;">');
        inList = true;
      }
      html.push(`<li>${inline(line.replace(/^[-*•]\s+/, ''))}</li>`);
    } else {
      if (inList) {
        html.push('</ul>');
        inList = false;
      }
      html.push(`<p style="margin:0 0 6px 0;">${inline(line)}</p>`);
    }
  }
  if (inList) html.push('</ul>');
  return html.join('');
}

export default function ChatPanel() {
  const [isOpen, setIsOpen] = useState(false);
  const [useMaterials, setUseMaterials] = useState(false);
  const [messages, setMessages] = useState<ChatDisplayMessage[]>([
    {
      role: 'assistant',
      content:
        'Hello! I am your AI study tutor. I can explain complex topics, review your schedule, or answer questions from your uploaded study materials.',
    },
  ]);
  const [inputValue, setInputValue] = useState('');
  const [isSending, setIsSending] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    if (isOpen) {
      scrollToBottom();
    }
  }, [messages, isOpen]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!inputValue.trim() || isSending) return;

    const queryText = inputValue.trim();
    const userMessage: ChatDisplayMessage = {
      role: 'user',
      content: queryText,
    };

    setMessages((prev) => [...prev, userMessage]);
    setInputValue('');
    setIsSending(true);

    try {
      const history: ChatHistoryItem[] = [...messages, userMessage].map(
        ({ role, content }) => ({ role, content })
      );

      if (useMaterials) {
        const ragData = await resourcesService.ask({
          query: queryText,
          history: history.slice(0, -1),
          top_k: 4,
        });
        setMessages((prev) => [
          ...prev,
          {
            role: 'assistant',
            content: ragData.answer,
            citations: ragData.citations,
          },
        ]);
      } else {
        const data = await aiService.chat(history);
        setMessages((prev) => [
          ...prev,
          {
            role: 'assistant',
            content: data.reply,
          },
        ]);
      }
    } catch (err: unknown) {
      console.error(err);
      const axiosError = err as { response?: { data?: { detail?: string } } };
      const detailMessage = axiosError.response?.data?.detail;
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          content: detailMessage
            ? `⚠️ ${detailMessage}`
            : '⚠️ Failed to connect to the AI tutor. Please check your settings and connection.',
        },
      ]);
    } finally {
      setIsSending(false);
    }
  };

  return (
    <>
      {/* Floating Toggle Button */}
      <button
        className={`chat-toggle-btn ${isOpen ? 'open' : ''}`}
        onClick={() => setIsOpen(!isOpen)}
        title="Chat with AI Tutor"
        id="ai-chat-toggle"
      >
        {isOpen ? '❌' : '🤖'}
      </button>

      {/* Slide-out Chat Panel */}
      <div className={`chat-panel-container ${isOpen ? 'visible' : ''}`}>
        <div className="chat-panel-header">
          <div className="chat-header-title">
            <span className="chat-avatar-icon">🤖</span>
            <div>
              <h4>AI Study Tutor</h4>
              <span className="chat-subtitle">
                {useMaterials ? 'Grounded in your materials' : 'Always here to help'}
              </span>
            </div>
          </div>
          <button className="chat-close-btn" onClick={() => setIsOpen(false)}>
            ✕
          </button>
        </div>

        <div className="chat-rag-toggle-bar">
          <label className="chat-rag-toggle-label">
            <input
              type="checkbox"
              checked={useMaterials}
              onChange={(e) => setUseMaterials(e.target.checked)}
            />
            <span>📚 Use my study materials (RAG)</span>
          </label>
        </div>

        <div className="chat-panel-messages">
          {messages.map((msg, index) => (
            <div key={index} className={`chat-message-row ${msg.role}`}>
              <div className="chat-message-bubble">
                <div
                  dangerouslySetInnerHTML={{
                    __html: formatSafeChatHtml(msg.content),
                  }}
                />
                {msg.citations && msg.citations.length > 0 && (
                  <div className="chat-citations-list">
                    {msg.citations.map((c) => (
                      <span
                        key={`${c.index}-${c.resource_id}-${c.chunk_index}`}
                        className="chat-citation-pill"
                        title={c.excerpt}
                      >
                        [{c.index}] {c.title}
                        {c.page_number ? ` p.${c.page_number}` : ''}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </div>
          ))}
          {isSending && (
            <div className="chat-message-row assistant">
              <div className="chat-message-bubble loading-bubble">
                <span className="dot" />
                <span className="dot" />
                <span className="dot" />
              </div>
            </div>
          )}
          <div ref={messagesEndRef} />
        </div>

        <form onSubmit={handleSubmit} className="chat-panel-input-form">
          <input
            className="chat-panel-input"
            value={inputValue}
            onChange={(e) => setInputValue(e.target.value)}
            placeholder={
              useMaterials
                ? 'Ask a question about your uploaded materials...'
                : 'Ask your study tutor a question...'
            }
            disabled={isSending}
            required
            autoComplete="off"
          />
          <button
            type="submit"
            className="chat-send-btn"
            disabled={isSending || !inputValue.trim()}
          >
            ➔
          </button>
        </form>
      </div>
    </>
  );
}
