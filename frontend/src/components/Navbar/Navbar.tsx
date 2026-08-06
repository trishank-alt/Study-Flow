import { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../../features/auth/AuthContext';
import { searchAll } from '../../services/search';
import type { SearchResults, SearchResultItem } from '../../services/search';
import './Navbar.css';

interface NavbarProps {
  title?: string;
}

export default function Navbar({ title }: NavbarProps) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const [query, setQuery] = useState('');
  const [results, setResults] = useState<SearchResults>({ subjects: [], topics: [], resources: [] });
  const [loading, setLoading] = useState(false);
  const [isOpen, setIsOpen] = useState(false);
  const searchRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  // Global Ctrl + K listener
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key === 'k') {
        e.preventDefault();
        inputRef.current?.focus();
        setIsOpen(true);
      } else if (e.key === 'Escape') {
        setIsOpen(false);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, []);

  // Close dropdown on outside click
  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (searchRef.current && !searchRef.current.contains(e.target as Node)) {
        setIsOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  // Debounced search query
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
        setIsOpen(true);
      } catch (err) {
        console.error('Navbar search error:', err);
      } finally {
        setLoading(false);
      }
    }, 200);

    return () => clearTimeout(timer);
  }, [query]);

  const handleSelect = (item: SearchResultItem) => {
    setIsOpen(false);
    setQuery('');
    if (item.type === 'subject') {
      navigate(`/subjects/${item.id}`);
    } else if (item.type === 'topic' && item.subject_id) {
      navigate(`/subjects/${item.subject_id}`);
    } else if (item.type === 'resource') {
      navigate('/resources');
    }
  };

  const handleClear = () => {
    setQuery('');
    setResults({ subjects: [], topics: [], resources: [] });
    setIsOpen(false);
    inputRef.current?.focus();
  };

  const totalResults = results.subjects.length + results.topics.length + results.resources.length;

  return (
    <header className="navbar">
      <div className="navbar-left">
        <h2 className="navbar-title">{title || 'Dashboard'}</h2>
      </div>

      {/* YouTube-Style Embedded Search Bar */}
      <div className="navbar-search-wrapper" ref={searchRef}>
        <div className={`yt-search-container ${isOpen ? 'active' : ''}`}>
          <div className="yt-search-input-box">
            <span className="yt-search-icon">🔍</span>
            <input
              ref={inputRef}
              type="text"
              className="yt-search-input"
              placeholder="Search subjects, topics, resources... (Ctrl + K)"
              value={query}
              onChange={(e) => {
                setQuery(e.target.value);
                setIsOpen(true);
              }}
              onFocus={() => {
                if (query.trim()) setIsOpen(true);
              }}
            />
            {query && (
              <button className="yt-search-clear-btn" onClick={handleClear} title="Clear">
                ✕
              </button>
            )}
          </div>
          <button className="yt-search-action-btn" title="Search">
            {loading ? <span className="yt-spinner" /> : '🔍'}
          </button>
        </div>

        {/* Floating YouTube-Style Results Dropdown */}
        {isOpen && query.trim() !== '' && (
          <div className="yt-search-dropdown animate-fade-in">
            {totalResults === 0 && !loading && (
              <div className="yt-search-empty">
                No matching results found for "<strong>{query}</strong>".
              </div>
            )}

            {results.subjects.length > 0 && (
              <div className="yt-dropdown-group">
                <div className="yt-group-title">Subjects</div>
                {results.subjects.map((item) => (
                  <div
                    key={`subj-${item.id}`}
                    className="yt-dropdown-item"
                    onClick={() => handleSelect(item)}
                  >
                    <span className="yt-item-badge subject">📚</span>
                    <div className="yt-item-text">
                      <div className="yt-item-title">{item.title}</div>
                      <div className="yt-item-sub">{item.subtitle}</div>
                    </div>
                  </div>
                ))}
              </div>
            )}

            {results.topics.length > 0 && (
              <div className="yt-dropdown-group">
                <div className="yt-group-title">Topics</div>
                {results.topics.map((item) => (
                  <div
                    key={`topic-${item.id}`}
                    className="yt-dropdown-item"
                    onClick={() => handleSelect(item)}
                  >
                    <span className="yt-item-badge topic">📌</span>
                    <div className="yt-item-text">
                      <div className="yt-item-title">{item.title}</div>
                      <div className="yt-item-sub">{item.subtitle}</div>
                    </div>
                  </div>
                ))}
              </div>
            )}

            {results.resources.length > 0 && (
              <div className="yt-dropdown-group">
                <div className="yt-group-title">Resources & Notes</div>
                {results.resources.map((item) => (
                  <div
                    key={`res-${item.id}`}
                    className="yt-dropdown-item"
                    onClick={() => handleSelect(item)}
                  >
                    <span className="yt-item-badge resource">📄</span>
                    <div className="yt-item-text">
                      <div className="yt-item-title">{item.title}</div>
                      <div className="yt-item-sub">{item.subtitle}</div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      <div className="navbar-right">
        <div className="navbar-user">
          <div className="navbar-avatar">
            {user?.email?.charAt(0).toUpperCase() || 'U'}
          </div>
          <span className="navbar-email">{user?.email}</span>
        </div>
        <button className="btn btn-ghost btn-sm" onClick={logout} id="logout-btn">
          Logout
        </button>
      </div>
    </header>
  );
}
