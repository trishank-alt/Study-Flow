import { useState, useEffect, useRef } from 'react';
import { Link } from 'react-router-dom';
import Navbar from '../components/Navbar/Navbar';
import Sidebar from '../components/Sidebar/Sidebar';
import Modal from '../components/Modal/Modal';
import { resourcesService } from '../services/resources';
import { subjectsService } from '../services/subjects';
import { settingsService } from '../services/settings';
import type {
  Resource,
  Subject,
  ChatHistoryItem,
  ResourceCitation,
  UserSettings,
  ResourceQuizResponse,
} from '../types';
import './ResourcesPage.css';

interface RagMessage {
  role: 'user' | 'assistant';
  content: string;
  citations?: ResourceCitation[];
  retrievalMode?: string;
  provider?: string;
}

function formatInlineMarkdown(escaped: string): string {
  return escaped
    .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
    .replace(/\*(.*?)\*/g, '<em>$1</em>')
    .replace(/`([^`]+)`/g, '<code>$1</code>');
}

function formatSafeMarkdown(text: string): string {
  const escaped = text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');

  const lines = escaped.split(/\r?\n/);
  const html: string[] = [];
  let inList = false;

  for (const rawLine of lines) {
    const line = rawLine.trim();
    if (!line) {
      if (inList) {
        html.push('</ul>');
        inList = false;
      }
      continue;
    }

    if (line.startsWith('#### ')) {
      if (inList) {
        html.push('</ul>');
        inList = false;
      }
      html.push(`<h4>${formatInlineMarkdown(line.slice(5))}</h4>`);
    } else if (line.startsWith('### ')) {
      if (inList) {
        html.push('</ul>');
        inList = false;
      }
      html.push(`<h3>${formatInlineMarkdown(line.slice(4))}</h3>`);
    } else if (/^[-*•]\s+/.test(line)) {
      if (!inList) {
        html.push('<ul class="rag-md-list">');
        inList = true;
      }
      html.push(`<li>${formatInlineMarkdown(line.replace(/^[-*•]\s+/, ''))}</li>`);
    } else {
      if (inList) {
        html.push('</ul>');
        inList = false;
      }
      html.push(`<p>${formatInlineMarkdown(line)}</p>`);
    }
  }

  if (inList) {
    html.push('</ul>');
  }
  return html.join('');
}

export default function ResourcesPage() {
  const [resources, setResources] = useState<Resource[]>([]);
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isUploading, setIsUploading] = useState(false);

  // Modal view state
  const [selectedResource, setSelectedResource] = useState<Resource | null>(null);

  // Form upload state
  const [title, setTitle] = useState('');
  const [selectedSubjectId, setSelectedSubjectId] = useState<number | ''>('');
  const [file, setFile] = useState<File | null>(null);
  const [dragActive, setDragActive] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');

  // RAG Q&A state
  const [ragMessages, setRagMessages] = useState<RagMessage[]>([
    {
      role: 'assistant',
      content:
        'Ask a question across your uploaded notes and past papers. Check specific materials below to narrow the search, or leave none checked to search everything.',
    },
  ]);
  const [ragInput, setRagInput] = useState('');
  const [isAsking, setIsAsking] = useState(false);
  const [ragSubjectFilter, setRagSubjectFilter] = useState<number | ''>('');
  const [scopedResourceIds, setScopedResourceIds] = useState<number[]>([]);
  const [expandedCitationKey, setExpandedCitationKey] = useState<string | null>(null);
  const [reindexingId, setReindexingId] = useState<number | null>(null);
  const [isReindexingAll, setIsReindexingAll] = useState(false);
  const [userSettings, setUserSettings] = useState<UserSettings | null>(null);
  const [isSwitchingProvider, setIsSwitchingProvider] = useState(false);

  // Resource-Grounded Interactive Quiz (Q&A) state
  const [activeToolTab, setActiveToolTab] = useState<'qa' | 'quiz'>('qa');
  const [quizFocusQuery, setQuizFocusQuery] = useState('');
  const [quizNumQuestions, setQuizNumQuestions] = useState(5);
  const [quizDifficulty, setQuizDifficulty] = useState('mixed');
  const [includeRelatedTopics, setIncludeRelatedTopics] = useState(false);
  const [isGeneratingQuiz, setIsGeneratingQuiz] = useState(false);
  const [quizError, setQuizError] = useState('');
  const [quizData, setQuizData] = useState<ResourceQuizResponse | null>(null);
  const [quizIndex, setQuizIndex] = useState(0);
  const [selectedOption, setSelectedOption] = useState<number | null>(null);
  const [quizScore, setQuizScore] = useState(0);
  const [inResourceScore, setInResourceScore] = useState({ correct: 0, total: 0 });
  const [relatedScore, setRelatedScore] = useState({ correct: 0, total: 0 });
  const [showQuizCitationExcerpt, setShowQuizCitationExcerpt] = useState(false);

  const ragInputRef = useRef<HTMLInputElement>(null);

  const loadData = async () => {
    try {
      const [resData, subData, settingsData] = await Promise.all([
        resourcesService.list(),
        subjectsService.list(),
        settingsService.get().catch(() => null),
      ]);
      setResources(resData);
      setSubjects(subData);
      if (settingsData) setUserSettings(settingsData);
      setSelectedResource((prev) =>
        prev ? resData.find((r) => r.id === prev.id) ?? null : null
      );
    } catch (err) {
      console.error('Failed to load resources page data:', err);
    } finally {
      setIsLoading(false);
    }
  };

  const handleSwitchToGemini = async () => {
    setIsSwitchingProvider(true);
    setError('');
    try {
      const updated = await settingsService.update({
        llm_provider: 'gemini',
        model_name: 'gemini-2.5-flash',
      });
      setUserSettings(updated);
      await resourcesService.reindexAll(false);
      setMessage('Switched AI provider to Gemini (gemini-2.5-flash) and queued materials for re-indexing.');
      await loadData();
    } catch (err) {
      console.error(err);
      setError('Failed to switch AI provider to Gemini.');
    } finally {
      setIsSwitchingProvider(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  // Poll lightly while any resource is still processing in the background
  useEffect(() => {
    const hasPending = resources.some((r) => r.embedding_status === 'pending');
    if (!hasPending) return;
    const timer = window.setInterval(() => {
      loadData();
    }, 3000);
    return () => window.clearInterval(timer);
  }, [resources]);

  const handleDrag = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === 'dragenter' || e.type === 'dragover') {
      setDragActive(true);
    } else if (e.type === 'dragleave') {
      setDragActive(false);
    }
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      const droppedFile = e.dataTransfer.files[0];
      setFile(droppedFile);
      if (!title) {
        setTitle(droppedFile.name.replace(/\.[^/.]+$/, ''));
      }
    }
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      const selectedFile = e.target.files[0];
      setFile(selectedFile);
      if (!title) {
        setTitle(selectedFile.name.replace(/\.[^/.]+$/, ''));
      }
    }
  };

  const handleUploadSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file || !title) return;

    setIsUploading(true);
    setMessage('');
    setError('');

    try {
      await resourcesService.upload(
        file,
        title,
        selectedSubjectId === '' ? undefined : selectedSubjectId,
        undefined
      );
      setMessage('Document uploaded! Summarization and RAG indexing have started in the background.');
      setTitle('');
      setFile(null);
      setSelectedSubjectId('');
      loadData();
    } catch (err) {
      console.error(err);
      setError('Failed to upload document.');
    } finally {
      setIsUploading(false);
    }
  };

  const handleDelete = async (id: number, e: React.MouseEvent) => {
    e.stopPropagation();
    if (confirm('Are you sure you want to delete this document?')) {
      try {
        await resourcesService.remove(id);
        setScopedResourceIds((prev) => prev.filter((rid) => rid !== id));
        loadData();
      } catch (err) {
        console.error(err);
        alert('Failed to delete resource.');
      }
    }
  };

  const handleReindex = async (id: number, e?: React.MouseEvent) => {
    e?.stopPropagation();
    setReindexingId(id);
    try {
      await resourcesService.reindex(id);
      await loadData();
    } catch (err) {
      console.error(err);
      setError('Failed to queue resource for re-indexing.');
    } finally {
      setReindexingId(null);
    }
  };

  const handleReindexUnindexed = async () => {
    setIsReindexingAll(true);
    setMessage('');
    setError('');
    try {
      const res = await resourcesService.reindexAll(true);
      setMessage(res.message);
      await loadData();
    } catch (err) {
      console.error(err);
      setError('Failed to queue unindexed resources.');
    } finally {
      setIsReindexingAll(false);
    }
  };

  const toggleResourceScope = (id: number, e: React.MouseEvent) => {
    e.stopPropagation();
    setScopedResourceIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  };

  const handleAskAboutResource = (resource: Resource) => {
    setScopedResourceIds([resource.id]);
    setRagSubjectFilter('');
    setSelectedResource(null);
    setActiveToolTab('qa');
    window.setTimeout(() => {
      ragInputRef.current?.focus();
    }, 50);
  };

  const handleQuizResource = (resource: Resource, e?: React.MouseEvent) => {
    e?.stopPropagation();
    setScopedResourceIds([resource.id]);
    setRagSubjectFilter('');
    setSelectedResource(null);
    setActiveToolTab('quiz');
    setQuizData(null);
    setQuizError('');
  };

  const handleGenerateQuiz = async (e?: React.FormEvent) => {
    e?.preventDefault();
    setIsGeneratingQuiz(true);
    setQuizError('');
    try {
      const data = await resourcesService.generateQuiz({
        subject_id: ragSubjectFilter === '' ? undefined : ragSubjectFilter,
        resource_ids: scopedResourceIds.length > 0 ? scopedResourceIds : undefined,
        focus_query: quizFocusQuery.trim() || undefined,
        num_questions: quizNumQuestions,
        difficulty: quizDifficulty,
        include_related_topics: includeRelatedTopics,
      });
      if (!data.questions || data.questions.length === 0) {
        setQuizError('No quiz questions could be generated from the selected scope.');
        setQuizData(null);
      } else {
        setQuizData(data);
        setQuizIndex(0);
        setSelectedOption(null);
        setQuizScore(0);
        setInResourceScore({ correct: 0, total: 0 });
        setRelatedScore({ correct: 0, total: 0 });
        setShowQuizCitationExcerpt(false);
      }
    } catch (err: unknown) {
      console.error(err);
      const axiosErr = err as { response?: { data?: { detail?: string } } };
      setQuizError(
        axiosErr.response?.data?.detail ||
          'Failed to generate quiz. Ensure at least one material is indexed.'
      );
    } finally {
      setIsGeneratingQuiz(false);
    }
  };

  const handleSelectQuizOption = (optIdx: number) => {
    if (selectedOption !== null || !quizData) return;
    const q = quizData.questions[quizIndex];
    setSelectedOption(optIdx);
    const isCorrect = optIdx === q.answer_index;
    if (isCorrect) {
      setQuizScore((prev) => prev + 1);
    }
    if (q.source_scope === 'related_topic') {
      setRelatedScore((prev) => ({
        correct: prev.correct + (isCorrect ? 1 : 0),
        total: prev.total + 1,
      }));
    } else {
      setInResourceScore((prev) => ({
        correct: prev.correct + (isCorrect ? 1 : 0),
        total: prev.total + 1,
      }));
    }
  };

  const handleNextQuizQuestion = () => {
    setSelectedOption(null);
    setShowQuizCitationExcerpt(false);
    setQuizIndex((prev) => prev + 1);
  };

  const handleRetryQuiz = () => {
    setQuizIndex(0);
    setSelectedOption(null);
    setQuizScore(0);
    setInResourceScore({ correct: 0, total: 0 });
    setRelatedScore({ correct: 0, total: 0 });
    setShowQuizCitationExcerpt(false);
  };

  const handleAskSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const query = ragInput.trim();
    if (!query || isAsking) return;

    const userMsg: RagMessage = { role: 'user', content: query };
    const history: ChatHistoryItem[] = ragMessages
      .filter((_, idx) => idx > 0)
      .map((m) => ({ role: m.role, content: m.content }));

    setRagMessages((prev) => [...prev, userMsg]);
    setRagInput('');
    setIsAsking(true);

    try {
      const data = await resourcesService.ask({
        query,
        history,
        subject_id: ragSubjectFilter === '' ? undefined : ragSubjectFilter,
        resource_ids: scopedResourceIds.length > 0 ? scopedResourceIds : undefined,
        top_k: 5,
      });

      setRagMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          content: data.answer,
          citations: data.citations,
          retrievalMode: data.retrieval_mode,
          provider: data.provider,
        },
      ]);
    } catch (err: unknown) {
      console.error(err);
      const axiosErr = err as { response?: { data?: { detail?: string } } };
      const detail = axiosErr.response?.data?.detail;
      setRagMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          content: detail
            ? `⚠️ ${detail}`
            : '⚠️ Failed to query your study materials. Check your AI provider settings and try again.',
        },
      ]);
    } finally {
      setIsAsking(false);
    }
  };

  const unindexedCount = resources.filter(
    (r) => r.embedding_status !== 'pending' && (r.chunk_count ?? 0) === 0
  ).length;

  return (
    <div className="app-layout">
      <Sidebar />
      <Navbar title="Study Materials" />
      <main className="main-content">
        <div className="page-header">
          <div>
            <h1 className="page-title">Study Materials</h1>
            <p className="page-subtitle">
              Upload lecture notes or past papers to generate AI summaries and ask cited questions
            </p>
          </div>
        </div>

        <div className="resources-layout">
          {/* Left Column: Upload Form */}
          <div className="resources-upload-col animate-fade-in">
            <div className="glass-card upload-card">
              <h3 className="section-title">📤 Upload Material</h3>
              <form onSubmit={handleUploadSubmit} className="upload-form">
                {message && <div className="form-alert success">{message}</div>}
                {error && <div className="form-alert error">{error}</div>}

                <div className="form-group">
                  <label className="form-label" htmlFor="doc-title">Document Title</label>
                  <input
                    id="doc-title"
                    className="form-input"
                    placeholder="e.g. Lecture 1 Notes"
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                    required
                  />
                </div>

                <div className="form-group">
                  <label className="form-label" htmlFor="doc-subject">Subject (Optional)</label>
                  <select
                    id="doc-subject"
                    className="form-select"
                    value={selectedSubjectId}
                    onChange={(e) => setSelectedSubjectId(e.target.value === '' ? '' : Number(e.target.value))}
                  >
                    <option value="">Unassigned</option>
                    {subjects.map((sub) => (
                      <option key={sub.id} value={sub.id}>{sub.name}</option>
                    ))}
                  </select>
                </div>

                <div
                  className={`drag-drop-area ${dragActive ? 'active' : ''} ${file ? 'has-file' : ''}`}
                  onDragEnter={handleDrag}
                  onDragOver={handleDrag}
                  onDragLeave={handleDrag}
                  onDrop={handleDrop}
                >
                  <input
                    type="file"
                    id="file-upload"
                    className="file-input-hidden"
                    accept=".pdf,.txt,.md"
                    onChange={handleFileChange}
                  />
                  <label htmlFor="file-upload" className="drag-drop-label">
                    <span className="upload-icon">📄</span>
                    {file ? (
                      <span className="file-info">
                        <strong>Selected file:</strong> {file.name} ({Math.round(file.size / 1024)} KB)
                      </span>
                    ) : (
                      <span>Drag & drop notes/PDF here or <strong>browse</strong></span>
                    )}
                  </label>
                </div>

                <button
                  type="submit"
                  className="btn btn-primary btn-block"
                  disabled={isUploading || !file}
                  style={{ marginTop: '1rem', width: '100%' }}
                >
                  {isUploading ? '⏳ Uploading...' : '🚀 Process & Upload Document'}
                </button>
              </form>
            </div>
          </div>

          {/* Right Column: RAG Q&A + Materials Repository */}
          <div className="resources-list-col animate-fade-in" style={{ animationDelay: '0.1s' }}>
            {/* Ask Your Materials & Practice Quiz (RAG) Card */}
            <div className="glass-card rag-qa-card">
              <div className="rag-qa-header">
                <div>
                  <div className="rag-mode-tabs" role="tablist">
                    <button
                      type="button"
                      role="tab"
                      aria-selected={activeToolTab === 'qa'}
                      className={`rag-mode-tab ${activeToolTab === 'qa' ? 'active' : ''}`}
                      onClick={() => setActiveToolTab('qa')}
                    >
                      🔎 Ask Your Materials
                    </button>
                    <button
                      type="button"
                      role="tab"
                      aria-selected={activeToolTab === 'quiz'}
                      className={`rag-mode-tab ${activeToolTab === 'quiz' ? 'active' : ''}`}
                      onClick={() => setActiveToolTab('quiz')}
                    >
                      ⚔️ Practice Quiz (Q&A)
                    </button>
                  </div>
                  <p className="rag-qa-subtitle">
                    {activeToolTab === 'qa'
                      ? 'Answers are grounded in indexed chunks with page & document citations'
                      : 'Interactive quiz grounded in your materials — optionally include related concepts'}
                  </p>
                  {userSettings?.llm_provider === 'mock' && (
                    <div className="rag-mock-banner">
                      <span>Using Mock AI (extractive snippets only).</span>
                      {userSettings.gemini_configured ? (
                        <button
                          type="button"
                          className="rag-switch-provider-btn"
                          onClick={handleSwitchToGemini}
                          disabled={isSwitchingProvider}
                        >
                          {isSwitchingProvider ? 'Switching...' : '⚡ Switch to Gemini AI'}
                        </button>
                      ) : (
                        <Link to="/settings" className="rag-switch-provider-btn">
                          Configure AI Provider in Settings →
                        </Link>
                      )}
                    </div>
                  )}
                </div>
                <div className="rag-scope-controls">
                  <select
                    className="form-select rag-subject-select"
                    aria-label="Filter RAG by subject"
                    value={ragSubjectFilter}
                    onChange={(e) =>
                      setRagSubjectFilter(e.target.value === '' ? '' : Number(e.target.value))
                    }
                  >
                    <option value="">All Subjects</option>
                    {subjects.map((sub) => (
                      <option key={sub.id} value={sub.id}>{sub.name}</option>
                    ))}
                  </select>
                  {scopedResourceIds.length > 0 && (
                    <button
                      type="button"
                      className="btn btn-ghost btn-sm rag-clear-scope-btn"
                      onClick={() => setScopedResourceIds([])}
                    >
                      {scopedResourceIds.length} selected ✕
                    </button>
                  )}
                </div>
              </div>

              {activeToolTab === 'qa' ? (
                <>
                  <div className="rag-messages">
                {ragMessages.map((msg, mIdx) => (
                  <div key={mIdx} className={`rag-message ${msg.role}`}>
                    <div
                      className="rag-bubble"
                      dangerouslySetInnerHTML={{ __html: formatSafeMarkdown(msg.content) }}
                    />
                    {msg.citations && msg.citations.length > 0 && (
                      <div className="rag-citations">
                        <div className="rag-citations-label">
                          Sources ({msg.retrievalMode || 'hybrid'}
                          {msg.provider ? ` · ${msg.provider}` : ''}):
                          {msg.provider === 'mock' && (
                            <span> — Mock AI active; switch provider in Settings for full synthesis</span>
                          )}
                        </div>
                        <div className="rag-citation-chips">
                          {msg.citations.map((cit) => {
                            const key = `${mIdx}-${cit.index}-${cit.resource_id}-${cit.chunk_index}`;
                            const isExpanded = expandedCitationKey === key;
                            return (
                              <div key={key} className="rag-citation-item">
                                <button
                                  type="button"
                                  className={`rag-citation-chip ${isExpanded ? 'active' : ''}`}
                                  onClick={() =>
                                    setExpandedCitationKey(isExpanded ? null : key)
                                  }
                                >
                                  [{cit.index}] {cit.title}
                                  {cit.page_number ? ` · p.${cit.page_number}` : ''}
                                </button>
                                {isExpanded && (
                                  <div className="rag-citation-excerpt">
                                    <p>{cit.excerpt}</p>
                                    <button
                                      type="button"
                                      className="rag-open-doc-link"
                                      onClick={() => {
                                        const target = resources.find(
                                          (r) => r.id === cit.resource_id
                                        );
                                        if (target) setSelectedResource(target);
                                      }}
                                    >
                                      Open material summary →
                                    </button>
                                  </div>
                                )}
                              </div>
                            );
                          })}
                        </div>
                      </div>
                    )}
                  </div>
                ))}
                {isAsking && (
                  <div className="rag-message assistant">
                    <div className="rag-bubble rag-thinking">Searching your materials...</div>
                  </div>
                )}
              </div>

              <form onSubmit={handleAskSubmit} className="rag-input-form">
                <input
                  ref={ragInputRef}
                  className="form-input rag-input"
                  value={ragInput}
                  onChange={(e) => setRagInput(e.target.value)}
                  placeholder={
                    scopedResourceIds.length > 0
                      ? `Ask across ${scopedResourceIds.length} selected material(s)...`
                      : 'Ask a question about your uploaded notes or exam papers...'
                  }
                  disabled={isAsking}
                />
                <button
                  type="submit"
                  className="btn btn-primary"
                  disabled={isAsking || !ragInput.trim()}
                >
                  {isAsking ? 'Asking...' : 'Ask'}
                </button>
              </form>
                </>
              ) : (
                <div className="resource-quiz-panel">
                  <form onSubmit={handleGenerateQuiz} className="resource-quiz-controls">
                    <div className="resource-quiz-row">
                      <input
                        className="form-input"
                        value={quizFocusQuery}
                        onChange={(e) => setQuizFocusQuery(e.target.value)}
                        placeholder="Optional focus topic (e.g. KillSwitch, IAM policies, risk mitigation)..."
                      />
                      <select
                        className="form-select quiz-compact-select"
                        aria-label="Number of questions"
                        value={quizNumQuestions}
                        onChange={(e) => setQuizNumQuestions(Number(e.target.value))}
                      >
                        <option value={3}>3 Qs</option>
                        <option value={5}>5 Qs</option>
                        <option value={8}>8 Qs</option>
                      </select>
                      <select
                        className="form-select quiz-compact-select"
                        aria-label="Quiz difficulty"
                        value={quizDifficulty}
                        onChange={(e) => setQuizDifficulty(e.target.value)}
                      >
                        <option value="mixed">Mixed</option>
                        <option value="easy">Easy</option>
                        <option value="medium">Medium</option>
                        <option value="hard">Hard</option>
                      </select>
                    </div>

                    <div className="resource-quiz-actions-row">
                      <label className="quiz-related-toggle">
                        <input
                          type="checkbox"
                          checked={includeRelatedTopics}
                          onChange={(e) => setIncludeRelatedTopics(e.target.checked)}
                        />
                        <span>🌐 Include related concepts beyond the uploaded material</span>
                      </label>
                      <button
                        type="submit"
                        className="btn btn-primary"
                        disabled={isGeneratingQuiz}
                      >
                        {isGeneratingQuiz ? '⏳ Generating Quiz...' : '⚔️ Generate Quiz'}
                      </button>
                    </div>
                  </form>

                  {quizError && <div className="form-alert error">{quizError}</div>}

                  {quizData && quizData.questions.length > 0 && (
                    <div className="resource-quiz-runner">
                      {quizIndex < quizData.questions.length ? (
                        (() => {
                          const currentQ = quizData.questions[quizIndex];
                          const hasAnswered = selectedOption !== null;
                          return (
                            <>
                              <div className="quiz-runner-header">
                                <span>
                                  Question {quizIndex + 1} of {quizData.questions.length}
                                </span>
                                <span
                                  className={`quiz-scope-badge ${
                                    currentQ.source_scope === 'related_topic'
                                      ? 'related'
                                      : 'grounded'
                                  }`}
                                >
                                  {currentQ.source_scope === 'related_topic'
                                    ? `🌐 Related Beyond Resource${currentQ.topic_tag ? ` · ${currentQ.topic_tag}` : ''}`
                                    : `📄 From Resource${currentQ.citation?.page_number ? ` · p.${currentQ.citation.page_number}` : ''}`}
                                </span>
                                <span>Score: {quizScore}/{quizData.questions.length}</span>
                              </div>

                              <h4 className="quiz-runner-question">{currentQ.question}</h4>

                              <div className="quiz-runner-options">
                                {currentQ.options.map((opt, optIdx) => {
                                  const isSelected = selectedOption === optIdx;
                                  const isCorrect = currentQ.answer_index === optIdx;
                                  let stateClass = '';
                                  if (hasAnswered) {
                                    if (isCorrect) stateClass = 'correct';
                                    else if (isSelected) stateClass = 'incorrect';
                                    else stateClass = 'disabled';
                                  }
                                  return (
                                    <button
                                      key={optIdx}
                                      type="button"
                                      className={`quiz-runner-option ${stateClass}`}
                                      onClick={() => handleSelectQuizOption(optIdx)}
                                      disabled={hasAnswered}
                                    >
                                      <span className="quiz-option-letter">
                                        {String.fromCharCode(65 + optIdx)}
                                      </span>
                                      <span>{opt}</span>
                                    </button>
                                  );
                                })}
                              </div>

                              {hasAnswered && (
                                <div className="quiz-runner-feedback">
                                  <div className="quiz-feedback-title">
                                    {selectedOption === currentQ.answer_index
                                      ? '✅ Correct!'
                                      : '❌ Incorrect'}
                                  </div>
                                  <p>{currentQ.explanation}</p>
                                  {currentQ.citation && (
                                    <div className="quiz-citation-row">
                                      <button
                                        type="button"
                                        className="rag-citation-chip"
                                        onClick={() =>
                                          setShowQuizCitationExcerpt((prev) => !prev)
                                        }
                                      >
                                        📄 Source: {currentQ.citation.title}
                                        {currentQ.citation.page_number
                                          ? ` · p.${currentQ.citation.page_number}`
                                          : ''}
                                      </button>
                                      {showQuizCitationExcerpt && (
                                        <div className="rag-citation-excerpt">
                                          <p>{currentQ.citation.excerpt}</p>
                                        </div>
                                      )}
                                    </div>
                                  )}
                                  <div className="quiz-next-row">
                                    <button
                                      type="button"
                                      className="btn btn-primary btn-sm"
                                      onClick={handleNextQuizQuestion}
                                    >
                                      {quizIndex === quizData.questions.length - 1
                                        ? 'Finish Quiz'
                                        : 'Next Question ➔'}
                                    </button>
                                  </div>
                                </div>
                              )}
                            </>
                          );
                        })()
                      ) : (
                        <div className="quiz-runner-results">
                          <div className="quiz-results-score">
                            🏆 Final Score: <strong>{quizScore}</strong> /{' '}
                            {quizData.questions.length}
                          </div>
                          <div className="quiz-results-breakdown">
                            {inResourceScore.total > 0 && (
                              <span>
                                📄 From Resource: {inResourceScore.correct}/{inResourceScore.total}
                              </span>
                            )}
                            {relatedScore.total > 0 && (
                              <span>
                                🌐 Related Concepts: {relatedScore.correct}/{relatedScore.total}
                              </span>
                            )}
                          </div>
                          <div className="quiz-results-actions">
                            <button
                              type="button"
                              className="btn btn-ghost btn-sm"
                              onClick={handleRetryQuiz}
                            >
                              🔄 Retry
                            </button>
                            <button
                              type="button"
                              className="btn btn-primary btn-sm"
                              onClick={() => handleGenerateQuiz()}
                              disabled={isGeneratingQuiz}
                            >
                              ✨ New Quiz
                            </button>
                          </div>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              )}
            </div>

            {/* Materials Repository */}
            <div className="repository-header">
              <h3 className="section-title" style={{ marginBottom: 0 }}>📚 Materials Repository</h3>
              {unindexedCount > 0 && (
                <button
                  type="button"
                  className="btn btn-ghost btn-sm reindex-all-btn"
                  onClick={handleReindexUnindexed}
                  disabled={isReindexingAll}
                >
                  {isReindexingAll
                    ? '⏳ Indexing...'
                    : `🔄 Index ${unindexedCount} Existing File${unindexedCount > 1 ? 's' : ''}`}
                </button>
              )}
            </div>

            {isLoading ? (
              <div className="loading-page"><div className="spinner" /></div>
            ) : resources.length === 0 ? (
              <div className="empty-state">
                <div className="empty-state-icon">📚</div>
                <h3>No materials uploaded</h3>
                <p>Upload PDFs or text files to generate structured AI notes summaries and RAG Q&A.</p>
              </div>
            ) : (
              <div className="resources-grid stagger-children">
                {resources.map((res) => {
                  const subject = subjects.find((s) => s.id === res.subject_id);
                  const isScoped = scopedResourceIds.includes(res.id);
                  const chunkCount = res.chunk_count ?? 0;
                  return (
                    <div
                      key={res.id}
                      className={`glass-card resource-card ${isScoped ? 'scoped-for-rag' : ''}`}
                      onClick={() => setSelectedResource(res)}
                    >
                      <div className="resource-card-header">
                        <input
                          type="checkbox"
                          className="resource-scope-checkbox"
                          checked={isScoped}
                          onChange={() => {}}
                          onClick={(e) => toggleResourceScope(res.id, e)}
                          title="Include this material in Ask Your Materials scope"
                          aria-label={`Select ${res.title} for RAG Q&A`}
                        />
                        <div className="resource-icon-wrapper">
                          <span className="resource-file-icon">
                            {res.content_type === 'application/pdf' ? '🟥' : '📄'}
                          </span>
                        </div>
                        <div className="resource-meta-info">
                          <h4 className="resource-title">{res.title}</h4>
                          <span className="resource-date">
                            {res.created_at ? new Date(res.created_at).toLocaleDateString() : ''}
                          </span>
                        </div>
                        <button
                          className="btn btn-ghost btn-icon btn-sm reindex-resource-btn"
                          onClick={(e) => handleQuizResource(res, e)}
                          disabled={res.embedding_status === 'pending' || chunkCount === 0}
                          title="Generate practice quiz from this material"
                        >
                          ⚔️
                        </button>
                        <button
                          className="btn btn-ghost btn-icon btn-sm reindex-resource-btn"
                          onClick={(e) => handleReindex(res.id, e)}
                          disabled={reindexingId === res.id || res.embedding_status === 'pending'}
                          title="Re-index chunks & embeddings"
                        >
                          {reindexingId === res.id ? '⏳' : '🔄'}
                        </button>
                        <button
                          className="btn btn-ghost btn-icon btn-sm delete-resource-btn"
                          onClick={(e) => handleDelete(res.id, e)}
                          title="Delete material"
                        >
                          🗑️
                        </button>
                      </div>

                      <div className="resource-card-body">
                        <div className="resource-tags-left">
                          {subject && (
                            <span className="badge badge-medium subject-tag">{subject.name}</span>
                          )}
                          {res.resource_type === 'EXAM_PAPER' && (
                            <span className="badge badge-easy subject-tag">Exam Paper</span>
                          )}
                        </div>
                        <span className={`status-tag status-${res.embedding_status}`}>
                          {res.embedding_status === 'pending'
                            ? '⏳ Processing AI...'
                            : res.embedding_status === 'processed'
                              ? chunkCount > 0
                                ? `✨ Indexed · ${chunkCount} chunks`
                                : '✨ Summary Ready (0 chunks)'
                              : '⚠️ AI Failed'}
                        </span>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>

        {/* View Document Summary Modal */}
        <Modal
          isOpen={selectedResource !== null}
          onClose={() => setSelectedResource(null)}
          title={selectedResource?.title || 'Document Summary'}
        >
          {selectedResource && (
            <div className="resource-summary-view">
              <div className="summary-meta">
                <span className="summary-filename">📁 File: {selectedResource.filename}</span>
                <div className="summary-meta-actions">
                  <span className={`status-tag status-${selectedResource.embedding_status}`}>
                    {selectedResource.embedding_status}
                    {(selectedResource.chunk_count ?? 0) > 0
                      ? ` (${selectedResource.chunk_count} chunks)`
                      : ''}
                  </span>
                  <button
                    type="button"
                    className="btn btn-ghost btn-sm"
                    onClick={() => handleReindex(selectedResource.id)}
                    disabled={
                      reindexingId === selectedResource.id ||
                      selectedResource.embedding_status === 'pending'
                    }
                  >
                    🔄 Re-index
                  </button>
                  <button
                    type="button"
                    className="btn btn-primary btn-sm"
                    onClick={() => handleAskAboutResource(selectedResource)}
                  >
                    🔎 Ask about this
                  </button>
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => handleQuizResource(selectedResource)}
                    disabled={(selectedResource.chunk_count ?? 0) === 0}
                  >
                    ⚔️ Quiz me
                  </button>
                </div>
              </div>
              <hr className="divider" />
              {selectedResource.embedding_status === 'pending' ? (
                <div className="processing-state">
                  <div className="spinner" />
                  <p>AI is generating note summary and indexing chunks in the background...</p>
                </div>
              ) : selectedResource.embedding_status === 'failed' ? (
                <div className="error-state">
                  <p>Processing failed. Here is the log info:</p>
                  <pre className="error-box">{selectedResource.summary}</pre>
                </div>
              ) : (
                <div className="summary-content markdown-body">
                  <div
                    dangerouslySetInnerHTML={{
                      __html: selectedResource.summary
                        ? selectedResource.summary
                            .replace(/&/g, '&amp;')
                            .replace(/</g, '&lt;')
                            .replace(/>/g, '&gt;')
                            .replace(/^### (.*$)/gim, '<h3>$1</h3>')
                            .replace(/^#### (.*$)/gim, '<h4>$1</h4>')
                            .replace(/^- (.*$)/gim, '<li>$1</li>')
                            .replace(/\n\n/g, '<br />')
                        : 'No summary available.',
                    }}
                  />
                </div>
              )}
            </div>
          )}
        </Modal>
      </main>
    </div>
  );
}
