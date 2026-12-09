import React, { useState, useEffect } from 'react';
import {
  Search,
  Database,
  Brain,
  FileText,
  Layers,
  Plus,
  Trash2,
  ExternalLink,
  Clock,
  Sparkles,
  Filter,
  CheckCircle,
  X,
  RefreshCw,
  FolderKanban,
  Building2,
  Cpu,
  Upload,
  ShieldAlert,
} from 'lucide-react';
import { api } from '../api';
import type {
  Document,
  DocumentDetail,
  DocumentType,
  SemanticSearchResult,
  RAGResponse,
  VectorStats,
  Department,
  Project,
} from '../api';

interface KnowledgeBaseViewProps {
  onSelectProject?: (projectId: string) => void;
  onSelectDepartment?: (deptId: string) => void;
}

export const KnowledgeBaseView: React.FC<KnowledgeBaseViewProps> = () => {
  // Query & Mode states
  const [query, setQuery] = useState('');
  const [searchMode, setSearchMode] = useState<'rag' | 'semantic'>('rag');
  const [loading, setLoading] = useState(false);
  const [statsLoading, setStatsLoading] = useState(false);

  // Filters
  const [selectedDocType, setSelectedDocType] = useState<string>('ALL');
  const [selectedDepartment, setSelectedDepartment] = useState<string>('');
  const [selectedProject, setSelectedProject] = useState<string>('');

  // Results & Documents
  const [ragResult, setRagResult] = useState<RAGResponse | null>(null);
  const [semanticResults, setSemanticResults] = useState<SemanticSearchResult[]>([]);
  const [documents, setDocuments] = useState<Document[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [vectorStats, setVectorStats] = useState<VectorStats | null>(null);

  // Modals
  const [selectedDocDetail, setSelectedDocDetail] = useState<DocumentDetail | null>(null);
  const [isAddModalOpen, setIsAddModalOpen] = useState(false);
  const [activeTab, setActiveTab] = useState<'search' | 'documents'>('search');

  // Ingest form state
  const [newTitle, setNewTitle] = useState('');
  const [newContent, setNewContent] = useState('');
  const [newDocType, setNewDocType] = useState<DocumentType>('TECHNICAL_DOC');
  const [newDeptId, setNewDeptId] = useState('');
  const [newProjectId, setNewProjectId] = useState('');
  const [newAccessTier, setNewAccessTier] = useState<'PUBLIC' | 'INTERNAL' | 'RESTRICTED_HR_ONLY'>('INTERNAL');
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [modalError, setModalError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [notification, setNotification] = useState<string | null>(null);

  // Sample prompt queries for 1-click test
  const sampleQueries = [
    'What did we decide about the Tri-Database architecture in ADR-042?',
    'How does the Coordinator Agent handle meetings during Deep Work blocks?',
    'What is our policy on home office equipment reimbursement?',
    'What are the role-based access control (RBAC) tiers for employee data?',
  ];

  useEffect(() => {
    loadInitialData();
  }, []);

  const loadInitialData = async () => {
    setStatsLoading(true);
    try {
      const [docsData, deptsData, projsData, statsData] = await Promise.all([
        api.getDocuments(),
        api.getDepartments(),
        api.getProjects(),
        api.getVectorStats().catch(() => null),
      ]);
      setDocuments(docsData);
      setDepartments(deptsData);
      setProjects(projsData);
      setVectorStats(statsData);
    } catch (err) {
      console.error('Failed to load initial data:', err);
    } finally {
      setStatsLoading(false);
    }
  };

  const handleExecuteSearch = async (overrideQuery?: string) => {
    const q = (overrideQuery ?? query).trim();
    if (!q) return;
    if (overrideQuery) setQuery(overrideQuery);

    setLoading(true);
    setRagResult(null);
    setSemanticResults([]);

    try {
      const filterParams = {
        query: q,
        department_id: selectedDepartment || undefined,
        project_id: selectedProject || undefined,
        doc_type: selectedDocType !== 'ALL' ? selectedDocType : undefined,
      };

      if (searchMode === 'rag') {
        const resp = await api.ragQuery({ ...filterParams, top_k: 4 });
        setRagResult(resp);
      } else {
        const resp = await api.semanticSearch({ ...filterParams, top_k: 6 });
        setSemanticResults(resp);
      }
    } catch (err: any) {
      console.error('Search error:', err);
      showNotice(`Search error: ${err.message || 'Failed to execute query'}`);
    } finally {
      setLoading(false);
    }
  };

  const handleSeedData = async () => {
    setStatsLoading(true);
    try {
      const resp = await api.seedSampleDocuments();
      showNotice(resp.message || 'Seeded sample enterprise documents!');
      await loadInitialData();
    } catch (err: any) {
      showNotice(`Seed failed: ${err.message}`);
    } finally {
      setStatsLoading(false);
    }
  };

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setSelectedFile(file);
    setModalError(null);

    // Auto-populate title from filename if blank
    if (!newTitle.trim()) {
      const cleanName = file.name.replace(/\.[^/.]+$/, '').replace(/[_-]+/g, ' ').trim();
      setNewTitle(cleanName);
    }

    // Auto-detect doc type hint from filename
    const lower = file.name.toLowerCase();
    if (lower.includes('transcript') || lower.includes('meeting') || lower.includes('sprint')) {
      setNewDocType('MEETING_TRANSCRIPT');
    } else if (lower.includes('policy') || lower.includes('hr') || lower.includes('security') || lower.includes('confidential')) {
      setNewDocType('POLICY');
      if (lower.includes('confidential') || lower.includes('salary') || lower.includes('compensation')) {
        setNewAccessTier('RESTRICTED_HR_ONLY');
      }
    } else if (lower.includes('spec') || lower.includes('prd')) {
      setNewDocType('PROJECT_SPEC');
    } else if (lower.includes('adr') || lower.includes('arch') || lower.includes('guide')) {
      setNewDocType('TECHNICAL_DOC');
    }

    // Preview text files directly in textarea
    const ext = file.name.split('.').pop()?.toLowerCase() || '';
    if (['txt', 'md', 'csv', 'json', 'log', 'yaml', 'yml'].includes(ext)) {
      try {
        const text = await file.text();
        setNewContent(text);
      } catch {
        // Fallback to server extraction
      }
    } else {
      setNewContent('');
    }
  };

  const resetIngestModal = () => {
    setNewTitle('');
    setNewContent('');
    setNewDeptId('');
    setNewProjectId('');
    setNewAccessTier('INTERNAL');
    setSelectedFile(null);
    setModalError(null);
    setIsAddModalOpen(false);
  };

  const handleCreateDocument = async (e: React.FormEvent) => {
    e.preventDefault();
    setModalError(null);

    if (!selectedFile && (!newTitle.trim() || newContent.trim().length < 10)) {
      setModalError('Please upload a file or provide a title and at least 10 characters of document content.');
      return;
    }

    setIsSubmitting(true);
    try {
      let createdDoc: Document;
      if (selectedFile) {
        createdDoc = await api.uploadDocumentFile({
          file: selectedFile,
          title: newTitle.trim() || undefined,
          doc_type: newDocType,
          department_id: newDeptId || undefined,
          project_id: newProjectId || undefined,
          access_tier: newAccessTier,
        });
      } else {
        createdDoc = await api.createDocument({
          title: newTitle.trim(),
          content: newContent.trim(),
          doc_type: newDocType,
          department_id: newDeptId || undefined,
          project_id: newProjectId || undefined,
          access_tier: newAccessTier,
        });
      }

      showNotice(`Successfully ingested & vectorized "${createdDoc.title}" (${createdDoc.chunk_count} chunks)!`);
      resetIngestModal();
      await loadInitialData();
    } catch (err: any) {
      setModalError(err.message || 'Document ingestion failed.');
      showNotice(`Ingestion error: ${err.message}`);
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleDeleteDocument = async (docId: string, title: string) => {
    if (!window.confirm(`Are you sure you want to delete "${title}" and remove its vector embeddings?`)) {
      return;
    }

    try {
      await api.deleteDocument(docId);
      showNotice(`Deleted document "${title}" and purged vectors.`);
      await loadInitialData();
      if (selectedDocDetail?.id === docId) {
        setSelectedDocDetail(null);
      }
    } catch (err: any) {
      showNotice(`Delete error: ${err.message}`);
    }
  };

  const handleViewDocument = async (docId: string) => {
    try {
      const detail = await api.getDocument(docId);
      setSelectedDocDetail(detail);
    } catch (err: any) {
      showNotice(`Could not load document: ${err.message}`);
    }
  };

  const showNotice = (msg: string) => {
    setNotification(msg);
    setTimeout(() => setNotification(null), 4000);
  };

  const getDocTypeBadgeClass = (type: DocumentType) => {
    switch (type) {
      case 'MEETING_TRANSCRIPT':
        return 'badge-purple';
      case 'PROJECT_SPEC':
        return 'badge-cyan';
      case 'POLICY':
        return 'badge-emerald';
      case 'TECHNICAL_DOC':
        return 'badge-blue';
      default:
        return 'badge-gray';
    }
  };

  const renderFormattedAnswer = (text: string) => {
    if (!text) return null;
    const lines = text.split('\n');

    return (
      <div className="rag-formatted-prose">
        {lines.map((line, idx) => {
          const trimmed = line.trim();
          if (!trimmed) {
            return <div key={idx} className="rag-prose-spacer" />;
          }

          if (trimmed.startsWith('### ')) {
            return (
              <h4 key={idx} className="rag-prose-h4">
                {trimmed.replace(/^###\s+/, '')}
              </h4>
            );
          }

          // Format inline bold and source tags
          const parts = trimmed.split(/(\*\*.*?\*\*|\[Source\s+\d+\])/g);
          const formattedContent = parts.map((part, pIdx) => {
            if (part.startsWith('**') && part.endsWith('**')) {
              return <strong key={pIdx}>{part.slice(2, -2)}</strong>;
            }
            if (part.startsWith('[Source') && part.endsWith(']')) {
              return (
                <span key={pIdx} className="source-tag inline-source-tag">
                  {part.slice(1, -1)}
                </span>
              );
            }
            return part;
          });

          if (trimmed.startsWith('• ') || trimmed.startsWith('- ')) {
            return (
              <div key={idx} className="rag-prose-bullet">
                <span className="rag-bullet-dot">▸</span>
                <span className="rag-bullet-text">{formattedContent}</span>
              </div>
            );
          }

          return (
            <p key={idx} className="rag-prose-p">
              {formattedContent}
            </p>
          );
        })}
      </div>
    );
  };

  return (
    <div className="knowledge-container">
      {/* Toast Notification */}
      {notification && (
        <div className="notification-toast">
          <CheckCircle size={16} className="text-emerald" />
          <span>{notification}</span>
        </div>
      )}

      {/* Header & Architecture Ribbon */}
      <div className="knowledge-header">
        <div>
          <div className="section-eyebrow">
            <Database size={15} />
            <span>TRI-DATABASE ARCHITECTURE LAYER 3</span>
          </div>
          <h1 className="knowledge-title">
            Enterprise <span className="text-gradient">Knowledge Base & RAG</span>
          </h1>
          <p className="knowledge-subtitle">
            Autonomous Retrieval-Augmented Generation over sprint transcripts, ADR specifications, and policies.
          </p>
        </div>

        <div className="header-actions">
          <button
            onClick={handleSeedData}
            disabled={statsLoading}
            className="btn-secondary"
            title="Seed realistic enterprise meeting transcripts, policies & ADRs"
          >
            <RefreshCw size={15} className={statsLoading ? 'spin-icon' : ''} />
            <span>Seed Sample Knowledge</span>
          </button>
          <button onClick={() => setIsAddModalOpen(true)} className="btn-primary">
            <Plus size={16} />
            <span>Ingest Document</span>
          </button>
        </div>
      </div>

      {/* Vector DB Stats Card */}
      {vectorStats && (
        <div className="vector-stats-strip">
          <div className="stat-pill">
            <Database size={14} className="text-cyan" />
            <span className="stat-label">Vector Store:</span>
            <span className="stat-value">{vectorStats.vector_store_type}</span>
          </div>
          <div className="stat-pill">
            <Layers size={14} className="text-purple" />
            <span className="stat-label">Indexed Chunks:</span>
            <span className="stat-value">{vectorStats.total_chunks}</span>
          </div>
          <div className="stat-pill">
            <FileText size={14} className="text-blue" />
            <span className="stat-label">Documents:</span>
            <span className="stat-value">{vectorStats.total_documents}</span>
          </div>
          <div className="stat-pill">
            <Cpu size={14} className="text-emerald" />
            <span className="stat-label">Embeddings:</span>
            <span className="stat-value">
              {vectorStats.embedding_provider} ({vectorStats.embedding_dimension}-d)
            </span>
          </div>
        </div>
      )}

      {/* Navigation Switch between Search & Catalog */}
      <div className="sub-tab-bar">
        <button
          onClick={() => setActiveTab('search')}
          className={`sub-tab-btn ${activeTab === 'search' ? 'sub-tab-active' : ''}`}
        >
          <Brain size={16} />
          <span>Ask AI Brain & Semantic Search</span>
        </button>
        <button
          onClick={() => setActiveTab('documents')}
          className={`sub-tab-btn ${activeTab === 'documents' ? 'sub-tab-active' : ''}`}
        >
          <FileText size={16} />
          <span>Document Catalog ({documents.length})</span>
        </button>
      </div>

      {activeTab === 'search' ? (
        <div className="search-rag-section">
          {/* Empty Knowledge Base Notification & Seed Banner */}
          {documents.length === 0 && (
            <div className="empty-index-banner">
              <div className="empty-banner-content">
                <div className="empty-banner-icon">
                  <Database size={24} className="text-cyan" />
                </div>
                <div>
                  <h4 className="empty-banner-title">Knowledge Base is Empty (0 Documents, 0 Chunks)</h4>
                  <p className="empty-banner-desc">
                    Chunking and vector embeddings are generated when enterprise documents are ingested into the database.
                    Click below to seed our suite of 7 realistic enterprise documents (ADRs, meeting transcripts, HR policies) so the AI Brain has text to chunk, embed, and search.
                  </p>
                </div>
              </div>
              <div className="empty-banner-actions">
                <button
                  onClick={handleSeedData}
                  disabled={statsLoading}
                  className="btn-seed-banner"
                >
                  <RefreshCw size={15} className={statsLoading ? 'spin-icon' : ''} />
                  <span>Seed 7 Enterprise Documents Now</span>
                </button>
                <button
                  onClick={() => setIsAddModalOpen(true)}
                  className="btn-ingest-banner"
                >
                  <Plus size={15} />
                  <span>Ingest Custom Document</span>
                </button>
              </div>
            </div>
          )}

          {/* Search Bar & Mode Selector */}
          <div className="search-control-card">
            <div className="search-input-wrapper">
              <Search size={20} className="search-input-icon" />
              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleExecuteSearch()}
                placeholder="Ask any question across company transcripts, ADRs, policies, and specifications..."
                className="rag-search-input"
              />
              <button
                onClick={() => handleExecuteSearch()}
                disabled={loading || !query.trim()}
                className="rag-submit-btn"
              >
                {loading ? <div className="spinner-small" /> : <Sparkles size={16} />}
                <span>{searchMode === 'rag' ? 'Ask Brain' : 'Search Chunks'}</span>
              </button>
            </div>

            {/* Mode & Filter Controls */}
            <div className="search-filter-row">
              <div className="mode-toggle-group">
                <button
                  type="button"
                  onClick={() => setSearchMode('rag')}
                  className={`mode-btn ${searchMode === 'rag' ? 'mode-btn-active' : ''}`}
                >
                  <Brain size={15} />
                  <span>AI Brain RAG (Synthesis)</span>
                </button>
                <button
                  type="button"
                  onClick={() => setSearchMode('semantic')}
                  className={`mode-btn ${searchMode === 'semantic' ? 'mode-btn-active' : ''}`}
                >
                  <Layers size={15} />
                  <span>Semantic Vector Match</span>
                </button>
              </div>

              <div className="filter-dropdowns">
                <div className="filter-select-wrapper">
                  <Filter size={13} className="filter-icon" />
                  <select
                    value={selectedDocType}
                    onChange={(e) => setSelectedDocType(e.target.value)}
                    className="filter-select"
                  >
                    <option value="ALL">All Document Types</option>
                    <option value="TECHNICAL_DOC">Technical Docs & ADRs</option>
                    <option value="MEETING_TRANSCRIPT">Meeting Transcripts</option>
                    <option value="POLICY">HR & Security Policies</option>
                    <option value="PROJECT_SPEC">Project Specs & PRDs</option>
                    <option value="GENERAL">General</option>
                  </select>
                </div>

                <div className="filter-select-wrapper">
                  <Building2 size={13} className="filter-icon" />
                  <select
                    value={selectedDepartment}
                    onChange={(e) => setSelectedDepartment(e.target.value)}
                    className="filter-select"
                  >
                    <option value="">All Departments</option>
                    {departments.map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.name}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="filter-select-wrapper">
                  <FolderKanban size={13} className="filter-icon" />
                  <select
                    value={selectedProject}
                    onChange={(e) => setSelectedProject(e.target.value)}
                    className="filter-select"
                  >
                    <option value="">All Projects</option>
                    {projects.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
            </div>

            {/* Quick Sample Queries */}
            <div className="quick-queries-bar">
              <span className="quick-label">Try Asking:</span>
              <div className="quick-chips">
                {sampleQueries.map((sq, i) => (
                  <button
                    key={i}
                    onClick={() => handleExecuteSearch(sq)}
                    className="quick-chip-btn"
                  >
                    {sq}
                  </button>
                ))}
              </div>
            </div>
          </div>

          {/* RAG Synthesis Result */}
          {ragResult && (
            <div className="rag-answer-card">
              <div className="rag-card-header">
                <div className="rag-badge">
                  <Brain size={16} className="text-cyan" />
                  <span>AI Knowledge Synthesis</span>
                </div>
                <div className="rag-meta-strip">
                  <span className="confidence-pill">
                    Confidence: {Math.round(ragResult.confidence * 100)}%
                  </span>
                  <span className="metric-pill">
                    <Clock size={12} />
                    {ragResult.execution_time_ms}ms
                  </span>
                  <span className="metric-pill">
                    Model: {ragResult.model}
                  </span>
                </div>
              </div>

              <div className="rag-answer-body">
                {renderFormattedAnswer(ragResult.answer)}
                {documents.length === 0 && (
                  <div className="empty-rag-action-row">
                    <button
                      onClick={handleSeedData}
                      disabled={statsLoading}
                      className="btn-seed-banner"
                    >
                      <RefreshCw size={14} className={statsLoading ? 'spin-icon' : ''} />
                      <span>Seed 7 Enterprise Documents (Auto Chunk & Embed)</span>
                    </button>
                  </div>
                )}
              </div>

              {/* Citations / Sources */}
              {ragResult.sources.length > 0 && (
                <div className="rag-sources-section">
                  <h4 className="sources-title">
                    <Layers size={14} />
                    <span>Cited Enterprise Sources ({ragResult.sources.length})</span>
                  </h4>
                  <div className="sources-grid">
                    {ragResult.sources.map((src, idx) => (
                      <div key={src.chunk_id} className="source-card">
                        <div className="source-card-top">
                          <span className="source-tag">Source {idx + 1}</span>
                          <span className={`type-badge ${getDocTypeBadgeClass(src.doc_type)}`}>
                            {src.doc_type}
                          </span>
                          <span className="match-score">
                            {Math.round(src.score * 100)}% Match
                          </span>
                        </div>
                        <h5 className="source-doc-title">{src.document_title}</h5>
                        <p className="source-snippet">"{src.text}"</p>
                        <div className="source-footer">
                          <span className="source-chunk-info">
                            Chunk {src.chunk_index + 1} of {src.total_chunks}
                          </span>
                          <button
                            onClick={() => handleViewDocument(src.document_id)}
                            className="view-doc-link"
                          >
                            <span>Inspect Doc</span>
                            <ExternalLink size={12} />
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Semantic Vector Search Results (when mode is semantic) */}
          {searchMode === 'semantic' && semanticResults.length > 0 && (
            <div className="semantic-results-section">
              <h3 className="section-heading">
                Top Vector Matches ({semanticResults.length})
              </h3>
              <div className="sources-grid">
                {semanticResults.map((src, idx) => (
                  <div key={src.chunk_id} className="source-card">
                    <div className="source-card-top">
                      <span className="source-tag">Match #{idx + 1}</span>
                      <span className={`type-badge ${getDocTypeBadgeClass(src.doc_type)}`}>
                        {src.doc_type}
                      </span>
                      <span className="match-score">
                        {Math.round(src.score * 100)}% Similarity
                      </span>
                    </div>
                    <h5 className="source-doc-title">{src.document_title}</h5>
                    <p className="source-snippet">"{src.text}"</p>
                    <div className="source-footer">
                      <span className="source-chunk-info">
                        Chunk {src.chunk_index + 1} of {src.total_chunks}
                      </span>
                      <button
                        onClick={() => handleViewDocument(src.document_id)}
                        className="view-doc-link"
                      >
                        <span>Full Document</span>
                        <ExternalLink size={12} />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      ) : (
        /* Document Catalog Tab */
        <div className="catalog-section">
          <div className="catalog-grid">
            {documents.length === 0 ? (
              <div className="empty-catalog-state">
                <FileText size={48} className="empty-icon" />
                <h3>No Documents Ingested Yet</h3>
                <p>Click "Seed Sample Knowledge" above to auto-populate meeting transcripts and ADRs, or ingest a new document.</p>
                <button onClick={handleSeedData} className="btn-primary mt-4">
                  <RefreshCw size={15} />
                  <span>Seed Enterprise Documents</span>
                </button>
              </div>
            ) : (
              documents.map((doc) => (
                <div key={doc.id} className="catalog-card">
                  <div className="catalog-card-header">
                    <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap' }}>
                      <span className={`type-badge ${getDocTypeBadgeClass(doc.doc_type)}`}>
                        {doc.doc_type}
                      </span>
                      {doc.access_tier === 'RESTRICTED_HR_ONLY' && (
                        <span className="type-badge badge-rose" style={{ display: 'inline-flex', alignItems: 'center', gap: '4px' }}>
                          <ShieldAlert size={11} />
                          HR RESTRICTED
                        </span>
                      )}
                    </div>
                    <button
                      onClick={() => handleDeleteDocument(doc.id, doc.title)}
                      className="delete-doc-btn"
                      title="Delete document and vector embeddings"
                    >
                      <Trash2 size={14} />
                    </button>
                  </div>
                  <h4 className="catalog-doc-title">{doc.title}</h4>
                  <div className="catalog-meta-row">
                    {doc.department_name && (
                      <span className="catalog-tag">
                        <Building2 size={12} />
                        {doc.department_name}
                      </span>
                    )}
                    {doc.project_name && (
                      <span className="catalog-tag">
                        <FolderKanban size={12} />
                        {doc.project_name}
                      </span>
                    )}
                    <span className="catalog-tag">
                      <Layers size={12} />
                      {doc.chunk_count} Chunks
                    </span>
                  </div>
                  <div className="catalog-card-footer">
                    <span className="date-text">
                      {new Date(doc.created_at).toLocaleDateString()}
                    </span>
                    <button
                      onClick={() => handleViewDocument(doc.id)}
                      className="btn-inspect"
                    >
                      <span>View & Chunks</span>
                      <ExternalLink size={13} />
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      )}

      {/* Ingest Document Modal */}
      {isAddModalOpen && (
        <div className="modal-backdrop">
          <div className="modal-box modal-lg">
            <div className="modal-header">
              <div className="modal-header-brand">
                <Upload className="text-cyan" size={20} />
                <h3>Ingest & Upload Enterprise Document</h3>
              </div>
              <button onClick={resetIngestModal} className="modal-close-btn">
                <X size={18} />
              </button>
            </div>

            <form onSubmit={handleCreateDocument} className="ingest-form">
              {modalError && (
                <div className="login-error-banner" style={{ marginBottom: '4px' }}>
                  {modalError}
                </div>
              )}

              {/* File Upload Zone */}
              <div className="form-group">
                <label className="form-label">Upload File (.md, .txt, .docx, .pdf, .csv, .json)</label>
                <label
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    gap: '12px',
                    padding: '14px 16px',
                    borderRadius: '8px',
                    border: '1px dashed rgba(56, 189, 248, 0.5)',
                    background: 'rgba(14, 165, 233, 0.08)',
                    cursor: 'pointer',
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                    <Upload size={18} className="text-cyan" />
                    <div>
                      <div style={{ fontSize: '0.86rem', fontWeight: 600, color: '#f1f5f9' }}>
                        {selectedFile ? selectedFile.name : 'Click to select a document file from your computer'}
                      </div>
                      <div style={{ fontSize: '0.74rem', color: '#94a3b8' }}>
                        {selectedFile
                          ? `${(selectedFile.size / 1024).toFixed(1)} KB — ready to extract, chunk & vectorize`
                          : 'Supports Markdown, Plain Text, Word (.docx), PDF, CSV, and JSON'}
                      </div>
                    </div>
                  </div>
                  <span className="btn-secondary" style={{ pointerEvents: 'none', padding: '6px 12px', fontSize: '0.78rem' }}>
                    {selectedFile ? 'Change File' : 'Browse File'}
                  </span>
                  <input
                    type="file"
                    accept=".md,.txt,.docx,.pdf,.csv,.json,.log,.yaml,.yml"
                    onChange={handleFileChange}
                    style={{ display: 'none' }}
                  />
                </label>
                {selectedFile && (
                  <button
                    type="button"
                    onClick={() => {
                      setSelectedFile(null);
                      setNewContent('');
                    }}
                    style={{
                      alignSelf: 'flex-start',
                      background: 'none',
                      border: 'none',
                      color: '#94a3b8',
                      fontSize: '0.75rem',
                      cursor: 'pointer',
                      padding: 0,
                    }}
                  >
                    Clear selected file
                  </button>
                )}
              </div>

              <div className="form-group">
                <label className="form-label">Document Title *</label>
                <input
                  type="text"
                  required={!selectedFile}
                  value={newTitle}
                  onChange={(e) => setNewTitle(e.target.value)}
                  placeholder="e.g. ADR-050: Tri-Database Architecture"
                  className="form-input"
                />
              </div>

              <div className="form-row-3">
                <div className="form-group">
                  <label className="form-label">Document Type *</label>
                  <select
                    value={newDocType}
                    onChange={(e) => setNewDocType(e.target.value as DocumentType)}
                    className="form-select"
                  >
                    <option value="TECHNICAL_DOC">Technical Doc / ADR</option>
                    <option value="MEETING_TRANSCRIPT">Meeting Transcript</option>
                    <option value="POLICY">Policy</option>
                    <option value="PROJECT_SPEC">Project Spec / PRD</option>
                    <option value="GENERAL">General</option>
                  </select>
                </div>

                <div className="form-group">
                  <label className="form-label">Access Tier (RBAC)</label>
                  <select
                    value={newAccessTier}
                    onChange={(e) => setNewAccessTier(e.target.value as 'PUBLIC' | 'INTERNAL' | 'RESTRICTED_HR_ONLY')}
                    className="form-select"
                  >
                    <option value="INTERNAL">INTERNAL (All Staff)</option>
                    <option value="PUBLIC">PUBLIC (Open)</option>
                    <option value="RESTRICTED_HR_ONLY">RESTRICTED_HR_ONLY (Admin Only)</option>
                  </select>
                </div>

                <div className="form-group">
                  <label className="form-label">Department (Optional)</label>
                  <select
                    value={newDeptId}
                    onChange={(e) => setNewDeptId(e.target.value)}
                    className="form-select"
                  >
                    <option value="">None / Enterprise-wide</option>
                    {departments.map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="form-group">
                <label className="form-label">Project (Optional)</label>
                <select
                  value={newProjectId}
                  onChange={(e) => setNewProjectId(e.target.value)}
                  className="form-select"
                >
                  <option value="">None / General</option>
                  {projects.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="form-group">
                <div className="content-label-row">
                  <label className="form-label">
                    {selectedFile ? 'Document Content Preview (Optional — extracted from file)' : 'Document Content / Transcript *'}
                  </label>
                  <span className="char-count">
                    {newContent.length} chars (approx {Math.max(1, Math.ceil(newContent.length / 500))} chunks)
                  </span>
                </div>
                <textarea
                  rows={6}
                  required={!selectedFile}
                  value={newContent}
                  onChange={(e) => setNewContent(e.target.value)}
                  placeholder={
                    selectedFile
                      ? 'Binary file (.docx/.pdf) will be extracted automatically on upload, or edit preview text here...'
                      : 'Or paste Markdown document, PRD requirements, meeting dialogue transcripts...'
                  }
                  className="form-textarea"
                />
              </div>

              <div className="modal-footer">
                <button
                  type="button"
                  onClick={resetIngestModal}
                  className="btn-cancel"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isSubmitting || (!selectedFile && (!newTitle.trim() || newContent.trim().length < 10))}
                  className="btn-primary"
                >
                  {isSubmitting ? (
                    <div className="spinner-small" />
                  ) : (
                    <Sparkles size={16} />
                  )}
                  <span>{selectedFile ? 'Upload, Chunk & Vectorize' : 'Chunk, Embed & Vectorize'}</span>
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* View Document & Chunks Inspector Modal */}
      {selectedDocDetail && (
        <div className="modal-backdrop">
          <div className="modal-box modal-xl">
            <div className="modal-header">
              <div>
                <span className={`type-badge ${getDocTypeBadgeClass(selectedDocDetail.doc_type)}`}>
                  {selectedDocDetail.doc_type}
                </span>
                <h3 className="modal-doc-title">{selectedDocDetail.title}</h3>
              </div>
              <button onClick={() => setSelectedDocDetail(null)} className="modal-close-btn">
                <X size={18} />
              </button>
            </div>

            <div className="modal-tabs-body">
              <div className="doc-inspector-grid">
                {/* Full Document Text */}
                <div className="doc-full-column">
                  <h4 className="column-heading">
                    <FileText size={15} />
                    <span>Raw Document Text</span>
                  </h4>
                  <div className="doc-raw-text whitespace-pre-wrap">
                    {selectedDocDetail.content}
                  </div>
                </div>

                {/* Vector Chunks Column */}
                <div className="doc-chunks-column">
                  <h4 className="column-heading">
                    <Layers size={15} />
                    <span>Vector DB Chunks ({selectedDocDetail.chunks.length})</span>
                  </h4>
                  <div className="chunks-scroll-list">
                    {selectedDocDetail.chunks.map((chk) => (
                      <div key={chk.chunk_id} className="chunk-inspect-card">
                        <div className="chunk-inspect-top">
                          <span className="chunk-number-badge">
                            Chunk #{chk.chunk_index + 1} of {chk.total_chunks}
                          </span>
                          <span className="char-span">
                            [{chk.start_char}..{chk.end_char}] ({chk.text.length} chars)
                          </span>
                        </div>
                        <p className="chunk-inspect-text">{chk.text}</p>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
