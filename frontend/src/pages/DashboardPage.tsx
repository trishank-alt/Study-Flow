import React, { useCallback, useEffect, useState } from 'react';
import { getDashboardData } from '../services/dashboard';
import type { DashboardData } from '../services/dashboard';
import { TimerComponent } from '../components/Timer/TimerComponent';
import { subjectsService } from '../services/subjects';
import { topicsService } from '../services/topics';
import type { Subject, Topic } from '../types';
import './DashboardPage.css';

import { getSmartNotifications } from '../services/notifications';
import type { SmartNotification } from '../services/notifications';

import Sidebar from '../components/Sidebar/Sidebar';
import Navbar from '../components/Navbar/Navbar';

interface TimerTopicOption {
  id: number;
  title: string;
  subject_name: string;
}

export const DashboardPage: React.FC = () => {
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [allTopics, setAllTopics] = useState<TimerTopicOption[]>([]);
  const [notifications, setNotifications] = useState<SmartNotification[]>([]);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [res, notifs, subjs] = await Promise.all([
        getDashboardData(),
        getSmartNotifications(),
        subjectsService.list(),
      ]);
      setData(res);
      setNotifications(notifs);

      // Load topics for each subject for the Timer dropdown
      const topicsBySubject = await Promise.all(
        subjs.map(async (s: Subject) => {
          const topics: Topic[] = await topicsService.listBySubject(s.id);
          return topics.map((t: Topic) => ({
            id: t.id,
            title: t.title,
            subject_name: s.name,
          }));
        })
      );
      setAllTopics(topicsBySubject.flat());
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to load dashboard.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  if (loading) return <div className="loading-page"><div className="spinner" /></div>;
  if (error) return <div className="dashboard-error">{error}</div>;
  if (!data) return null;

  return (
    <div className="app-layout">
      <Sidebar />
      <Navbar title="Dashboard" />
      <main className="main-content">
        <div className="dashboard-container">

      {/* Header Greeting & Gamification Bar */}
      <div className="dashboard-header">
        <div>
          <h1 className="greeting-title">{data.greeting}</h1>
          <p className="greeting-subtitle">Here is your daily study overview & focus recommendations.</p>
        </div>
        <div className="gamification-badge">
          <div className="streak-box">
            <span className="fire-icon">🔥</span>
            <div>
              <div className="streak-val">{data.gamification.current_streak} Day Streak</div>
              <div className="streak-sub">Best: {data.gamification.longest_streak} days</div>
            </div>
          </div>
          <div className="level-box">
            <span className="level-icon">⚡</span>
            <div>
              <div className="level-val">Level {data.gamification.level}</div>
              <div className="xp-sub">{data.gamification.xp} XP</div>
            </div>
          </div>
        </div>
      </div>

      {/* Smart Behavioral Notifications Banner */}
      {notifications.length > 0 && (
        <div className="notifications-banner-list" style={{ marginBottom: '20px' }}>
          {notifications.map((n, idx) => (
            <div key={idx} className="notif-banner-item" style={{
              background: n.rule === 'EXAM_APPROACHING' ? '#fef2f2' : '#fffbeb',
              border: `1px solid ${n.rule === 'EXAM_APPROACHING' ? '#fecaca' : '#fef3c7'}`,
              borderRadius: '12px',
              padding: '12px 18px',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              marginBottom: '10px'
            }}>
              <div>
                <strong style={{ color: n.rule === 'EXAM_APPROACHING' ? '#991b1b' : '#92400e' }}>
                  {n.rule === 'EXAM_APPROACHING' ? '⏳ Exam Alert' : '🔔 Study Recommendation'}
                </strong>
                <p style={{ margin: '4px 0 0 0', fontSize: '0.9rem', color: '#334155' }}>{n.message}</p>
                {n.recommended_chunks && n.recommended_chunks.length > 0 && (
                  <div style={{ fontSize: '0.8rem', color: '#64748b', marginTop: '4px' }}>
                    Recommended: {n.recommended_chunks.map(c => `${c.title} (${c.recommended_minutes} min)`).join(', ')}
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
      <div className="dashboard-grid">
        {/* Today's Goal Progress Card */}
        <div className="dash-card goal-card">
          <div className="card-header-row">
            <h3>🎯 Today's Study Goal</h3>
            <span className="goal-pct">{data.today_goal.progress_pct}%</span>
          </div>
          <div className="goal-meter-container">
            <div
              className="goal-meter-fill"
              style={{ width: `${Math.min(100, data.today_goal.progress_pct)}%` }}
            />
          </div>
          <div className="goal-stats-row">
            <div>
              <span className="stat-num">{data.today_goal.hours_studied}</span> / {data.today_goal.target_hours} hours
            </div>
            <div className="goal-badge">
              Target: {data.today_goal.target_topics} topics / day
            </div>
          </div>
        </div>

        {/* Upcoming Exams Countdown */}
        <div className="dash-card exam-card">
          <h3>⏳ Upcoming Exams</h3>
          {data.upcoming_exams.length === 0 ? (
            <p className="empty-txt">No upcoming exams scheduled.</p>
          ) : (
            <div className="exam-list">
              {data.upcoming_exams.map((exam) => (
                <div key={exam.id} className="exam-item-row">
                  <div>
                    <div className="exam-subj-title">{exam.subject_name}</div>
                    <div className="exam-name">{exam.name} ({exam.exam_date})</div>
                  </div>
                  <div className={`countdown-chip ${exam.days_left <= 3 ? 'urgent' : ''}`}>
                    {exam.days_left === 0 ? 'Today!' : `${exam.days_left} days left`}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Weakest Topics */}
        <div className="dash-card weak-card">
          <h3>⚠️ Weakest Topics</h3>
          {data.weakest_topics.length === 0 ? (
            <p className="empty-txt">Great job! All topics are well understood.</p>
          ) : (
            <div className="weak-list">
              {data.weakest_topics.map((topic) => (
                <div key={topic.id} className="weak-item-row">
                  <div>
                    <div className="weak-topic-title">{topic.title}</div>
                    <div className="weak-subj-name">{topic.subject_name} • Difficulty: {topic.difficulty}</div>
                  </div>
                  <div className="weak-progress-badge">
                    {topic.completion_percentage}% done
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Today's Suggested Revision */}
        <div className="dash-card rev-card">
          <h3>💡 Suggested Revision Today</h3>
          {data.today_suggested_revision.length === 0 ? (
            <p className="empty-txt">No revision suggestions at this time.</p>
          ) : (
            <div className="rev-list">
              {data.today_suggested_revision.map((item) => (
                <div key={item.id} className="rev-item-row">
                  <span className="rev-bullet">•</span>
                  <div className="rev-info">
                    <div className="rev-title">{item.title}</div>
                    <div className="rev-sub">{item.subject_name} ({item.estimated_hours}h estimated)</div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Interactive Timer Dock */}
      <TimerComponent topics={allTopics} onSessionSaved={loadData} />
        </div>
      </main>
    </div>
  );
};

