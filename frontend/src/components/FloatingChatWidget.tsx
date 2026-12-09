import React, { useState, useRef, useEffect } from 'react';
import {
  Bot,
  Sparkles,
  X,
  RotateCcw,
  Send,
  Database,
  Calendar,
  Network,
  BookOpen,
  ExternalLink,
  ChevronRight,
  Maximize2,
  Minimize2,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react';
import { api } from '../api';
import type { ChatMessage, ChatSource, User } from '../api';

interface FloatingChatWidgetProps {
  currentUser: User | null;
  onNavigateToTab?: (tabName: string) => void;
}

const DEFAULT_WELCOME_MESSAGE: ChatMessage = {
  id: 'welcome',
  role: 'assistant',
  content: `### 👋 Welcome to Enterprise Brain Assistant!

I am your omni-agent intelligence interface, connected live across our Tri-Database Architecture:
- 📊 **PostgreSQL**: 1,470 employee records, department rosters & projects
- 🕸️ **Neo4j Graph**: Skills ontology, peer networks & organizational hierarchy
- 📚 **Vector Store & RAG**: Architectural decision records (ADR-042) & company policies
- 🤖 **Coordinator Agent**: Calendar optimization & Deep Work focus protection

Ask me any cross-functional question below, or pick a starter query!`,
  timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
  agent_mode: 'ENTERPRISE_NAVIGATOR',
  suggested_actions: [
    'What are my meetings and Deep Work blocks today?',
    'Who knows Python and Neo4j skills?',
    'What was decided in ADR-042?',
    'What is our policy on remote work & home equipment?',
  ],
};

const STARTER_PROMPTS = [
  { label: '🔒 Dylan Salary (RBAC Check)', query: "What is Dylan Taylor's salary and HR notes?" },
  { label: '🔒 Executive Bands (RAG Guardrail)', query: 'What are executive and lead engineer compensation bands?' },
  { label: '📅 Meetings Today', query: 'What are my meetings and Deep Work blocks today?' },
  { label: '🐍 Python & Neo4j Experts', query: 'Who knows Python and Neo4j skills?' },
  { label: '📑 ADR-042 Decisions', query: 'What did we decide about the Tri-Database architecture in ADR-042?' },
  { label: '🏠 Remote Work Policy', query: 'What is our policy on remote work and home equipment reimbursement?' },
];

export function FloatingChatWidget({ currentUser, onNavigateToTab }: FloatingChatWidgetProps) {
  const [isOpen, setIsOpen] = useState<boolean>(false);
  const [isExpanded, setIsExpanded] = useState<boolean>(false);
  const [inputMessage, setInputMessage] = useState<string>('');
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [messages, setMessages] = useState<ChatMessage[]>([DEFAULT_WELCOME_MESSAGE]);
  const [hasUnread, setHasUnread] = useState<boolean>(false);

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    if (isOpen) {
      scrollToBottom();
      setHasUnread(false);
      setTimeout(() => inputRef.current?.focus(), 150);
    }
  }, [isOpen, messages]);

  const handleSendMessage = async (textToSend?: string) => {
    const query = (textToSend || inputMessage).trim();
    if (!query || isLoading) return;

    const userMsg: ChatMessage = {
      id: `user-${Date.now()}`,
      role: 'user',
      content: query,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    };

    setMessages((prev) => [...prev, userMsg]);
    setInputMessage('');
    setIsLoading(true);

    try {
      const response = await api.chatWithBrain({
        message: query,
        user_id: currentUser?.id,
      });

      const assistantMsg: ChatMessage = {
        id: `assistant-${Date.now()}`,
        role: 'assistant',
        content: response.response,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        agent_mode: response.agent_mode,
        sources: response.sources,
        suggested_actions: response.suggested_actions,
        active_tab_suggestion: response.active_tab_suggestion,
      };

      setMessages((prev) => [...prev, assistantMsg]);
      if (!isOpen) {
        setHasUnread(true);
      }
    } catch (err: any) {
      console.error('Chat error:', err);
      const errorMsg: ChatMessage = {
        id: `error-${Date.now()}`,
        role: 'assistant',
        content: `⚠️ **Unable to complete query**: ${err?.message || 'Server communication issue'}. Please check backend logs or try again.`,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        agent_mode: 'ENTERPRISE_NAVIGATOR',
      };
      setMessages((prev) => [...prev, errorMsg]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSendMessage();
    }
  };

  const handleClearHistory = () => {
    setMessages([DEFAULT_WELCOME_MESSAGE]);
  };

  const getAgentModeBadge = (mode?: string) => {
    switch (mode) {
      case 'RBAC_GUARDRAIL_BLOCKED':
        return {
          icon: <ShieldAlert size={13} />,
          label: 'RBAC Blocked (SEC-STD-409)',
          cssClass: 'coordinator',
        };
      case 'RBAC_AUTHORIZED_DISCLOSURE':
        return {
          icon: <ShieldCheck size={13} />,
          label: 'Authorized HR Clearance',
          cssClass: 'hybrid',
        };
      case 'COORDINATOR_CALENDAR':
        return {
          icon: <Calendar size={13} />,
          label: 'Coordinator Agent',
          cssClass: 'coordinator',
        };
      case 'KNOWLEDGE_GRAPH':
        return {
          icon: <Network size={13} />,
          label: 'Neo4j Graph',
          cssClass: 'graph',
        };
      case 'KNOWLEDGE_RAG':
        return {
          icon: <BookOpen size={13} />,
          label: 'Vector RAG',
          cssClass: 'rag',
        };
      case 'HYBRID_SYNTHESIS':
        return {
          icon: <Database size={13} />,
          label: 'Tri-DB Hybrid',
          cssClass: 'hybrid',
        };
      default:
        return {
          icon: <Sparkles size={13} />,
          label: 'Omni Agent',
          cssClass: 'default',
        };
    }
  };

  const parseInlineStyles = (text: string) => {
    const parts = text.split(/(\*\*.*?\*\*|`.*?`)/g);

    return parts.map((part, index) => {
      if (part.startsWith('**') && part.endsWith('**')) {
        return (
          <strong key={index} style={{ color: '#ffffff', fontWeight: 600 }}>
            {part.slice(2, -2)}
          </strong>
        );
      }
      if (part.startsWith('`') && part.endsWith('`')) {
        return (
          <code
            key={index}
            style={{
              padding: '1px 5px',
              borderRadius: '4px',
              fontSize: '0.78rem',
              fontFamily: 'var(--font-mono)',
              background: 'rgba(6, 182, 212, 0.15)',
              color: 'var(--accent-cyan)',
              border: '1px solid rgba(6, 182, 212, 0.3)',
            }}
          >
            {part.slice(1, -1)}
          </code>
        );
      }
      return part;
    });
  };

  const renderMessageContent = (content: string) => {
    const lines = content.split('\n');

    return (
      <div className="floating-chat-content">
        {lines.map((line, idx) => {
          const trimmed = line.trim();
          if (!trimmed) {
            return <div key={idx} style={{ height: '6px' }} />;
          }

          if (trimmed.startsWith('### ')) {
            return (
              <h4 key={idx}>
                {trimmed.replace('### ', '')}
              </h4>
            );
          }

          if (trimmed.startsWith('> ')) {
            const quoteText = trimmed.substring(2);
            return (
              <blockquote
                key={idx}
                style={{
                  borderLeft: '2px solid var(--accent-purple)',
                  paddingLeft: '8px',
                  margin: '4px 0',
                  color: '#94a3b8',
                  fontStyle: 'italic',
                }}
              >
                {parseInlineStyles(quoteText)}
              </blockquote>
            );
          }

          if (trimmed.startsWith('- ') || trimmed.startsWith('* ')) {
            const bulletText = trimmed.substring(2);
            return (
              <div key={idx} className="floating-chat-bullet-row">
                <span className="floating-chat-bullet-dot">•</span>
                <span style={{ flex: 1 }}>{parseInlineStyles(bulletText)}</span>
              </div>
            );
          }

          if (/^\d+\.\s/.test(trimmed)) {
            const match = trimmed.match(/^(\d+\.)\s(.*)$/);
            return (
              <div key={idx} className="floating-chat-bullet-row">
                <span className="floating-chat-bullet-dot">{match ? match[1] : '•'}</span>
                <span style={{ flex: 1 }}>{parseInlineStyles(match ? match[2] : trimmed)}</span>
              </div>
            );
          }

          return <p key={idx} style={{ margin: '3px 0' }}>{parseInlineStyles(line)}</p>;
        })}
      </div>
    );
  };

  return (
    <>
      {/* Floating Trigger Button */}
      {!isOpen && (
        <button
          onClick={() => setIsOpen(true)}
          className="floating-chat-trigger"
          title="Chat with Enterprise Brain AI"
        >
          <div className="floating-chat-trigger-icon">
            <Bot size={19} />
            {hasUnread && <span className="floating-chat-ping" />}
          </div>
          <span>Ask Brain</span>
          <Sparkles size={14} style={{ opacity: 0.8 }} />
        </button>
      )}

      {/* Floating Chat Drawer */}
      {isOpen && (
        <div className={`floating-chat-drawer ${isExpanded ? 'expanded' : ''}`}>
          {/* Header */}
          <div className="floating-chat-header">
            <div className="floating-chat-header-info">
              <div className="floating-chat-header-avatar">
                <Bot size={18} />
              </div>
              <div className="floating-chat-title-group">
                <div className="floating-chat-title-row">
                  <h3 className="floating-chat-title">Enterprise Brain</h3>
                  <span className="floating-chat-db-tag">Live Tri-DB</span>
                </div>
                <p className="floating-chat-subtitle">PostgreSQL • Neo4j Graph • Vector RAG • Coordinator</p>
              </div>
            </div>

            <div className="floating-chat-header-actions">
              <button
                onClick={handleClearHistory}
                className="floating-chat-icon-btn"
                title="Reset conversation"
              >
                <RotateCcw size={15} />
              </button>
              <button
                onClick={() => setIsExpanded(!isExpanded)}
                className="floating-chat-icon-btn"
                title={isExpanded ? 'Restore standard size' : 'Expand window'}
              >
                {isExpanded ? <Minimize2 size={15} /> : <Maximize2 size={15} />}
              </button>
              <button
                onClick={() => setIsOpen(false)}
                className="floating-chat-icon-btn"
                title="Close chat"
              >
                <X size={16} />
              </button>
            </div>
          </div>

          {/* Quick Starter Prompts Row */}
          {messages.length <= 1 && (
            <div className="floating-chat-starters">
              <div className="floating-chat-starters-label">
                <Sparkles size={11} />
                Quick Questions:
              </div>
              <div className="floating-chat-starters-chips">
                {STARTER_PROMPTS.map((item, i) => (
                  <button
                    key={i}
                    onClick={() => handleSendMessage(item.query)}
                    className="floating-chat-starter-chip"
                  >
                    {item.label}
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* Messages Thread */}
          <div className="floating-chat-messages">
            {messages.map((msg) => {
              const isUser = msg.role === 'user';
              const modeInfo = !isUser ? getAgentModeBadge(msg.agent_mode) : null;

              return (
                <div
                  key={msg.id}
                  className={`floating-chat-msg-row ${isUser ? 'user' : 'assistant'}`}
                >
                  {/* Mode Badge for Assistant */}
                  {!isUser && modeInfo && (
                    <div className="floating-chat-meta-row">
                      <span className={`floating-chat-mode-badge ${modeInfo.cssClass}`}>
                        {modeInfo.icon}
                        <span>{modeInfo.label}</span>
                      </span>
                      <span className="floating-chat-timestamp">{msg.timestamp}</span>
                    </div>
                  )}

                  {/* Message Bubble */}
                  <div className={isUser ? 'floating-chat-bubble-user' : 'floating-chat-bubble-assistant'}>
                    {isUser ? (
                      <p style={{ margin: 0, whiteSpace: 'pre-wrap' }}>{msg.content}</p>
                    ) : (
                      renderMessageContent(msg.content)
                    )}

                    {/* Citations & Sources */}
                    {!isUser && msg.sources && msg.sources.length > 0 && (
                      <div className="floating-chat-sources">
                        <div className="floating-chat-sources-label">
                          <Database size={11} /> Grounded Sources:
                        </div>
                        <div className="floating-chat-sources-chips">
                          {msg.sources.map((src: ChatSource, idx: number) => (
                            <button
                              key={idx}
                              onClick={() => {
                                if (src.url_or_tab && onNavigateToTab) {
                                  onNavigateToTab(src.url_or_tab);
                                }
                              }}
                              className="floating-chat-source-tag"
                              title={src.snippet || src.title}
                            >
                              <span>{src.title}</span>
                              {src.url_or_tab && <ExternalLink size={10} style={{ opacity: 0.8 }} />}
                            </button>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>

                  {/* Suggested Follow-up Actions */}
                  {!isUser && msg.suggested_actions && msg.suggested_actions.length > 0 && (
                    <div className="floating-chat-followups">
                      <span className="floating-chat-followups-label">Suggested follow-ups:</span>
                      <div className="floating-chat-followup-pills">
                        {msg.suggested_actions.map((act: string, idx: number) => (
                          <button
                            key={idx}
                            onClick={() => handleSendMessage(act)}
                            className="floating-chat-followup-pill"
                          >
                            <ChevronRight size={10} style={{ color: 'var(--accent-purple)' }} />
                            <span>{act}</span>
                          </button>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              );
            })}

            {/* Loading Indicator */}
            {isLoading && (
              <div className="floating-chat-loading-row">
                <div className="floating-chat-meta-row">
                  <span className="floating-chat-mode-badge default">
                    <Sparkles size={11} />
                    <span>Querying Tri-DB...</span>
                  </span>
                </div>
                <div className="floating-chat-loading-bubble">
                  <div className="floating-chat-dot" />
                  <div className="floating-chat-dot" />
                  <div className="floating-chat-dot" />
                  <span className="floating-chat-loading-text">
                    Searching PostgreSQL, Neo4j & Vector store...
                  </span>
                </div>
              </div>
            )}

            <div ref={messagesEndRef} />
          </div>

          {/* Input Bar */}
          <div className="floating-chat-input-bar">
            <div className="floating-chat-input-row">
              <input
                ref={inputRef}
                type="text"
                value={inputMessage}
                onChange={(e) => setInputMessage(e.target.value)}
                onKeyDown={handleKeyDown}
                placeholder="Ask about skills, calendar, ADRs, policies..."
                className="floating-chat-input"
                disabled={isLoading}
              />
              <button
                onClick={() => handleSendMessage()}
                disabled={!inputMessage.trim() || isLoading}
                className="floating-chat-send-btn"
                title="Send message"
              >
                <Send size={14} />
              </button>
            </div>
            <div className="floating-chat-footnote">
              <span>Tri-DB: PostgreSQL • Neo4j • ChromaDB</span>
              <span>Press Enter ↵</span>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
