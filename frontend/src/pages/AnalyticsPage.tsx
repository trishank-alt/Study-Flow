import React, { useEffect, useState } from 'react';
import {
  getHeatmap,
  getConsistency,
  getDistribution,
  getStudyHistory,
} from '../services/progress';
import type {
  HeatmapItem,
  ConsistencyScore,
  SubjectDistribution,
  HistoryItem,
} from '../services/progress';
import { getLearningProfile } from '../services/personalization';
import type { LearningProfileData } from '../services/personalization';
import './AnalyticsPage.css';

import Sidebar from '../components/Sidebar/Sidebar';
import Navbar from '../components/Navbar/Navbar';

export const AnalyticsPage: React.FC = () => {
  const [heatmap, setHeatmap] = useState<HeatmapItem[]>([]);
  const [consistency, setConsistency] = useState<ConsistencyScore | null>(null);
  const [distribution, setDistribution] = useState<SubjectDistribution[]>([]);
  const [history, setHistory] = useState<HistoryItem[]>([]);
  const [profile, setProfile] = useState<LearningProfileData | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchData = async () => {
      setLoading(true);
      try {
        const [hData, cData, dData, histData, profData] = await Promise.all([
          getHeatmap(90),
          getConsistency(30),
          getDistribution(),
          getStudyHistory(30),
          getLearningProfile(),
        ]);
        setHeatmap(hData);
        setConsistency(cData);
        setDistribution(dData);
        setHistory(histData);
        setProfile(profData);
      } catch (err) {
        console.error('Analytics load error:', err);
      } finally {
        setLoading(false);
      }
    };
    fetchData();
  }, []);

  if (loading) return <div className="loading-page"><div className="spinner" /></div>;

  return (
    <div className="app-layout">
      <Sidebar />
      <Navbar title="Analytics" />
      <main className="main-content">
        <div className="analytics-container">
          <div className="analytics-header">
            <h1 className="page-title">📊 Study Analytics & Insights</h1>
            <p className="page-subtitle">Track your study intensity, consistency score, subject breakdown, and study history.</p>
          </div>

      {/* Top Cards: Consistency Score & Total Hours */}
      <div className="analytics-top-grid">
        <div className="analytics-card consistency-card">
          <h3>⚡ Consistency Score (Last 30 Days)</h3>
          {consistency && (
            <div className="consistency-content">
              <div className="consistency-score-circle">
                <span className="score-val">{consistency.percentage}%</span>
              </div>
              <div className="consistency-details">
                <div className="detail-line">
                  <strong>{consistency.active_days}</strong> active study days out of {consistency.period_days} days
                </div>
                <div className="detail-sub">
                  {consistency.percentage >= 75
                    ? '🔥 Outstanding consistency! Keep up the momentum.'
                    : consistency.percentage >= 50
                    ? '📈 Good steady progress. Aim for 5 study days a week.'
                    : '💡 Try to study at least 20 minutes every day to build a habit.'}
                </div>
              </div>
            </div>
          )}
        </div>

        <div className="analytics-card distribution-card">
          <h3>📚 Subject Time Distribution</h3>
          {distribution.length === 0 ? (
            <p className="empty-txt">No study time recorded yet.</p>
          ) : (
            <div className="dist-list">
              {distribution.map((item, idx) => (
                <div key={idx} className="dist-row">
                  <span className="dist-subj">{item.subject_name}</span>
                  <div className="dist-bar-wrapper">
                    <div
                      className="dist-bar-fill"
                      style={{
                        width: `${Math.min(
                          100,
                          (item.total_minutes / Math.max(1, distribution[0].total_minutes)) * 100
                        )}%`,
                      }}
                    />
                  </div>
                  <span className="dist-hours">{item.hours} hrs</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Derived LearningProfile Section */}
      {profile && (
        <div className="analytics-card profile-card" style={{ background: 'linear-gradient(135deg, #f8fafc, #edf2f7)', border: '1px solid #cbd5e1' }}>
          <h3>🧠 Computed Learning Profile (Derived Behavioral Insights)</h3>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '16px', marginTop: '12px' }}>
            <div>
              <span style={{ fontSize: '0.8rem', color: '#64748b', fontWeight: 600 }}>AVERAGE SESSION</span>
              <div style={{ fontSize: '1.2rem', fontWeight: 700, color: '#1e293b' }}>{profile.average_session_minutes} minutes</div>
            </div>
            <div>
              <span style={{ fontSize: '0.8rem', color: '#64748b', fontWeight: 600 }}>PREFERRED STUDY TIME</span>
              <div style={{ fontSize: '1.2rem', fontWeight: 700, color: '#4f46e5' }}>{profile.preferred_study_time}</div>
            </div>
            <div>
              <span style={{ fontSize: '0.8rem', color: '#64748b', fontWeight: 600 }}>CONSISTENCY SCORE</span>
              <div style={{ fontSize: '1.2rem', fontWeight: 700, color: '#10b981' }}>{profile.consistency_score}</div>
            </div>
            <div>
              <span style={{ fontSize: '0.8rem', color: '#64748b', fontWeight: 600 }}>WEAK TOPICS</span>
              <div style={{ fontSize: '0.9rem', fontWeight: 600, color: '#ef4444' }}>
                {profile.weak_topics.length > 0 ? profile.weak_topics.join(', ') : 'None detected'}
              </div>
            </div>
          </div>
        </div>
      )}
      <div className="analytics-card heatmap-card">
        <h3>🔥 Study Intensity Heatmap (Past 90 Days)</h3>
        <div className="heatmap-grid">
          {heatmap.map((item) => (
            <div
              key={item.date}
              className={`heatmap-cell intensity-${item.intensity}`}
              title={`${item.date}: ${item.minutes} minutes studied`}
            />
          ))}
        </div>
        <div className="heatmap-legend">
          <span>Less</span>
          <span className="heatmap-cell intensity-0" />
          <span className="heatmap-cell intensity-1" />
          <span className="heatmap-cell intensity-2" />
          <span className="heatmap-cell intensity-3" />
          <span>More</span>
        </div>
      </div>

      {/* Chronological Study History Feed */}
      <div className="analytics-card history-card">
        <h3>📜 Recent Study History</h3>
        {history.length === 0 ? (
          <p className="empty-txt">No study history recorded.</p>
        ) : (
          <div className="history-table-wrapper">
            <table className="history-table">
              <thead>
                <tr>
                  <th>Date & Time</th>
                  <th>Subject</th>
                  <th>Topic</th>
                  <th>Duration</th>
                  <th>Notes</th>
                </tr>
              </thead>
              <tbody>
                {history.map((item) => (
                  <tr key={item.id}>
                    <td>{new Date(item.completed_at).toLocaleString()}</td>
                    <td>
                      <span className="subj-tag">{item.subject_name}</span>
                    </td>
                    <td>{item.topic_title}</td>
                    <td>⏱️ {item.duration_minutes} mins</td>
                    <td className="notes-col">{item.notes || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
        </div>
      </main>
    </div>
  );
};


