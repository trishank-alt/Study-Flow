import React, { useState, useEffect } from 'react';
import { searchAll } from '../../services/search';
import type { SearchResults, SearchResultItem } from '../../services/search';
import { useNavigate } from 'react-router-dom';
import './GlobalSearchModal.css';

interface SearchModalProps {
  isOpen: boolean;
  onClose: () => void;
}

export const GlobalSearchModal: React.FC<SearchModalProps> = ({ isOpen, onClose }) => {
  const [query, setQuery] = useState('');
  const [results, setResults] = useState<SearchResults>({ subjects: [], topics: [], resources: [] });
  const [loading, setLoading] = useState(false);
  const navigate = useNavigate();

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key === 'k') {
        e.preventDefault();
        if (isOpen) onClose();
        else setQuery('');
      } else if (e.key === 'Escape' && isOpen) {
        onClose();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose]);

  useEffect(() => {
    if (!query.trim()) {
      setResults({ subjects: [], topics: [], resources: [] });
      return;
    }
    const timer = setTimeout(async () => {
      setLoading(true);
      try {
        const data = await searchAll(query);
        setResults(data);
      } catch (err) {
        console.error('Search failed', err);
      } finally {
        setLoading(false);
      }
    }, 250);
    return () => clearTimeout(timer);
  }, [query]);

  if (!isOpen) return null;

  const handleSelect = (item: SearchResultItem) => {
    onClose();
    if (item.type === 'subject') {
      navigate(`/subjects/${item.id}`);
    } else if (item.type === 'topic' && item.subject_id) {
      navigate(`/subjects/${item.subject_id}`);
    } else if (item.type === 'resource') {
      navigate('/resources');
    }
  };

  const totalResults = results.subjects.length + results.topics.length + results.resources.length;

  return (
    <div className="search-overlay" onClick={onClose}>
      <div className="search-card" onClick={(e) => e.stopPropagation()}>
        <div className="search-input-wrapper">
          <span className="search-input-icon">🔍</span>
          <input
            type="text"
            placeholder="Search subjects, topics, notes, resources... (Esc to close)"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            autoFocus
            className="search-input"
          />
          {loading && <span className="search-spinner">⏳</span>}
        </div>

        <div className="search-results-container">
          {query.trim() !== '' && totalResults === 0 && !loading && (
            <div className="search-empty">No matching results found for "{query}".</div>
          )}

          {results.subjects.length > 0 && (
            <div className="search-group">
              <div className="search-group-title">Subjects</div>
              {results.subjects.map((item) => (
                <div key={`subj-${item.id}`} className="search-result-row" onClick={() => handleSelect(item)}>
                  <span className="search-item-badge subject">📚</span>
                  <div className="search-item-info">
                    <div className="search-item-title">{item.title}</div>
                    <div className="search-item-sub">{item.subtitle}</div>
                  </div>
                </div>
              ))}
            </div>
          )}

          {results.topics.length > 0 && (
            <div className="search-group">
              <div className="search-group-title">Topics</div>
              {results.topics.map((item) => (
                <div key={`topic-${item.id}`} className="search-result-row" onClick={() => handleSelect(item)}>
                  <span className="search-item-badge topic">📌</span>
                  <div className="search-item-info">
                    <div className="search-item-title">{item.title}</div>
                    <div className="search-item-sub">{item.subtitle}</div>
                  </div>
                </div>
              ))}
            </div>
          )}

          {results.resources.length > 0 && (
            <div className="search-group">
              <div className="search-group-title">Resources & Notes</div>
              {results.resources.map((item) => (
                <div key={`res-${item.id}`} className="search-result-row" onClick={() => handleSelect(item)}>
                  <span className="search-item-badge resource">📄</span>
                  <div className="search-item-info">
                    <div className="search-item-title">{item.title}</div>
                    <div className="search-item-sub">{item.subtitle}</div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="search-footer">
          <span>Press <strong>Esc</strong> to exit</span>
          <span><strong>Ctrl + K</strong> to launch anytime</span>
        </div>
      </div>
    </div>
  );
};
