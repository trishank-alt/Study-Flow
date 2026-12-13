import React, { useEffect, useState } from 'react';
import { getBookmarks, createBookmark, deleteBookmark } from '../services/bookmarks';
import type { BookmarkItem } from '../services/bookmarks';
import './BookmarksPage.css';

import Sidebar from '../components/Sidebar/Sidebar';
import Navbar from '../components/Navbar/Navbar';

export const BookmarksPage: React.FC = () => {
  const [bookmarks, setBookmarks] = useState<BookmarkItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [showAddModal, setShowAddModal] = useState(false);
  const [title, setTitle] = useState('');
  const [entityType, setEntityType] = useState('topic');
  const [notes, setNotes] = useState('');

  const loadBookmarks = async () => {
    setLoading(true);
    try {
      const data = await getBookmarks();
      setBookmarks(data);
    } catch (err) {
      console.error('Failed to load bookmarks', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadBookmarks();
  }, []);

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim()) return;
    try {
      await createBookmark({
        title: title.trim(),
        entity_type: entityType,
        notes: notes.trim(),
      });
      setTitle('');
      setNotes('');
      setShowAddModal(false);
      loadBookmarks();
    } catch (err) {
      console.error('Failed to save bookmark:', err);
      alert('Failed to save bookmark.');
    }
  };

  const handleDelete = async (id: number) => {
    if (!confirm('Remove this bookmark?')) return;
    try {
      await deleteBookmark(id);
      loadBookmarks();
    } catch (err) {
      console.error('Failed to remove bookmark:', err);
      alert('Failed to remove bookmark.');
    }
  };

  return (
    <div className="app-layout">
      <Sidebar />
      <Navbar title="Bookmarks" />
      <main className="main-content">
        <div className="bookmarks-container">
          <div className="bookmarks-header">
            <div>
              <h1 className="page-title">⭐ Revision Bookmarks</h1>
              <p className="page-subtitle">Star key concepts, important AI explanations, and revision notes for rapid access.</p>
            </div>
            <button className="btn btn-primary" onClick={() => setShowAddModal(true)}>
              + Add Bookmark
            </button>
          </div>

      {loading ? (
        <div className="bookmarks-loading">Loading Bookmarks...</div>
      ) : bookmarks.length === 0 ? (
        <div className="bookmarks-empty">
          <p>No bookmarks saved yet. Star important topics or add key revision snippets here!</p>
        </div>
      ) : (
        <div className="bookmarks-grid">
          {bookmarks.map((bm) => (
            <div key={bm.id} className="bookmark-card">
              <div className="bookmark-card-top">
                <span className="bookmark-badge">{bm.entity_type.toUpperCase()}</span>
                <button className="btn-del-bm" onClick={() => handleDelete(bm.id)}>✕</button>
              </div>
              <h3 className="bookmark-title">{bm.title}</h3>
              {bm.notes && <p className="bookmark-notes">{bm.notes}</p>}
            </div>
          ))}
        </div>
      )}

      {showAddModal && (
        <div className="bm-modal-overlay" onClick={() => setShowAddModal(false)}>
          <div className="bm-modal-card" onClick={(e) => e.stopPropagation()}>
            <h3>⭐ New Revision Bookmark</h3>
            <form onSubmit={handleAdd}>
              <div className="bm-form-group">
                <label>Title</label>
                <input
                  type="text"
                  placeholder="e.g., Mutex vs Semaphore distinction"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  required
                />
              </div>
              <div className="bm-form-group">
                <label>Category</label>
                <select value={entityType} onChange={(e) => setEntityType(e.target.value)}>
                  <option value="topic">Topic Concept</option>
                  <option value="resource">Resource Note</option>
                  <option value="ai_explanation">AI Explanation</option>
                </select>
              </div>
              <div className="bm-form-group">
                <label>Key Takeaways & Notes</label>
                <textarea
                  rows={3}
                  placeholder="Summary notes..."
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                />
              </div>
              <div className="bm-modal-actions">
                <button type="button" className="btn-cancel" onClick={() => setShowAddModal(false)}>Cancel</button>
                <button type="submit" className="btn-save">Save Bookmark</button>
              </div>
            </form>
          </div>
        </div>
      )}
      </div>
    </main>
  </div>
);
};
