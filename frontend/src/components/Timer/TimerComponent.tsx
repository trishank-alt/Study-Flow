import React, { useState, useEffect } from 'react';
import { logStudySession } from '../../services/progress';
import './TimerComponent.css';

interface TopicOption {
  id: number;
  title: string;
  subject_name?: string;
}

interface TimerProps {
  topics?: TopicOption[];
  onSessionSaved?: () => void;
}

export const TimerComponent: React.FC<TimerProps> = ({ topics = [], onSessionSaved }) => {
  const [isOpen, setIsOpen] = useState(false);
  const [selectedTopicId, setSelectedTopicId] = useState<number | null>(null);
  const [seconds, setSeconds] = useState(0);
  const [isRunning, setIsRunning] = useState(false);
  const [startedAt, setStartedAt] = useState<Date | null>(null);
  const [notes, setNotes] = useState('');
  const [rating] = useState(5);
  const [isSaving, setIsSaving] = useState(false);

  useEffect(() => {
    let interval: any = null;
    if (isRunning) {
      interval = setInterval(() => {
        setSeconds((prev) => prev + 1);
      }, 1000);
    } else if (!isRunning && seconds !== 0) {
      clearInterval(interval);
    }
    return () => clearInterval(interval);
  }, [isRunning, seconds]);

  const handleStart = () => {
    if (!startedAt) {
      setStartedAt(new Date());
    }
    setIsRunning(true);
  };

  const handlePause = () => {
    setIsRunning(false);
  };

  const handleResume = () => {
    setIsRunning(true);
  };

  const handleFinish = async () => {
    setIsRunning(false);
    if (!selectedTopicId) {
      alert('Please select a topic for this study session.');
      return;
    }
    const durationMins = Math.max(1, Math.round(seconds / 60));
    setIsSaving(true);
    try {
      await logStudySession({
        topic_id: selectedTopicId,
        duration_minutes: durationMins,
        started_at: startedAt ? startedAt.toISOString() : new Date().toISOString(),
        ended_at: new Date().toISOString(),
        notes: notes,
        rating: rating,
      });
      alert(`🎉 Session saved! +${Math.max(5, Math.round(durationMins * 0.67))} XP earned!`);
      // Reset
      setSeconds(0);
      setStartedAt(null);
      setNotes('');
      setIsOpen(false);
      if (onSessionSaved) onSessionSaved();
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Failed to save study session.');
    } finally {
      setIsSaving(false);
    }
  };

  const formatTime = (secs: number) => {
    const hrs = Math.floor(secs / 3600);
    const mins = Math.floor((secs % 3600) / 60);
    const s = secs % 60;
    return `${hrs > 0 ? `${hrs}:` : ''}${mins.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`;
  };

  if (!isOpen) {
    return (
      <div className="timer-dock-button" onClick={() => setIsOpen(true)}>
        <span className="timer-icon">⏱️</span>
        <span className="timer-label">{seconds > 0 ? formatTime(seconds) : 'Study Session Timer'}</span>
      </div>
    );
  }

  return (
    <div className="timer-modal-overlay">
      <div className="timer-modal-card">
        <div className="timer-modal-header">
          <h3>⏱️ Interactive Study Session</h3>
          <button className="timer-close-btn" onClick={() => setIsOpen(false)}>✕</button>
        </div>

        <div className="timer-display-box">
          <div className="timer-digits">{formatTime(seconds)}</div>
          <div className="timer-status-badge">
            {isRunning ? '🟢 Running' : seconds > 0 ? '🟡 Paused' : '⚪ Ready'}
          </div>
        </div>

        <div className="timer-form-group">
          <label>Select Topic to Study</label>
          <select
            value={selectedTopicId || ''}
            onChange={(e) => setSelectedTopicId(Number(e.target.value))}
            className="timer-select"
          >
            <option value="">-- Choose Topic --</option>
            {topics.map((t) => (
              <option key={t.id} value={t.id}>
                {t.subject_name ? `[${t.subject_name}] ` : ''}{t.title}
              </option>
            ))}
          </select>
        </div>

        {seconds > 0 && (
          <div className="timer-form-group">
            <label>Session Notes & Takeaways</label>
            <textarea
              placeholder="What did you learn during this session?"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              className="timer-textarea"
              rows={2}
            />
          </div>
        )}

        <div className="timer-controls">
          {!isRunning && seconds === 0 && (
            <button className="btn-timer primary" onClick={handleStart}>▶ Start Session</button>
          )}

          {isRunning && (
            <button className="btn-timer warning" onClick={handlePause}>⏸ Pause</button>
          )}

          {!isRunning && seconds > 0 && (
            <button className="btn-timer primary" onClick={handleResume}>▶ Resume</button>
          )}

          {seconds > 0 && (
            <button className="btn-timer success" onClick={handleFinish} disabled={isSaving}>
              {isSaving ? 'Saving...' : '💾 Finish & Save'}
            </button>
          )}
        </div>
      </div>
    </div>
  );
};
