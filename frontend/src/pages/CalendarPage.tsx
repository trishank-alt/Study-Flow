import React, { useCallback, useEffect, useState } from 'react';
import { scheduleService, type CalendarEvent } from '../services/schedule';
import './CalendarPage.css';

import Sidebar from '../components/Sidebar/Sidebar';
import Navbar from '../components/Navbar/Navbar';

export const CalendarPage: React.FC = () => {
  const [currentDate, setCurrentDate] = useState(new Date());
  const [events, setEvents] = useState<CalendarEvent[]>([]);
  const [loading, setLoading] = useState(true);

  const year = currentDate.getFullYear();
  const month = currentDate.getMonth() + 1; // 1-indexed

  const loadEvents = useCallback(async () => {
    setLoading(true);
    try {
      const data = await scheduleService.getCalendarEvents(year, month);
      setEvents(data);
    } catch (err) {
      console.error('Failed to load calendar events', err);
    } finally {
      setLoading(false);
    }
  }, [year, month]);

  useEffect(() => {
    loadEvents();
  }, [loadEvents]);

  const daysInMonth = new Date(year, month, 0).getDate();
  const firstDayOfWeek = new Date(year, month - 1, 1).getDay(); // 0=Sun

  const monthNames = [
    'January', 'February', 'March', 'April', 'May', 'June',
    'July', 'August', 'September', 'October', 'November', 'December'
  ];

  const handlePrevMonth = () => {
    setCurrentDate(new Date(year, month - 2, 1));
  };

  const handleNextMonth = () => {
    setCurrentDate(new Date(year, month, 1));
  };

  // Group events by date string (YYYY-MM-DD)
  const eventsByDate: Record<string, CalendarEvent[]> = {};
  events.forEach((ev) => {
    if (!eventsByDate[ev.date]) {
      eventsByDate[ev.date] = [];
    }
    eventsByDate[ev.date].push(ev);
  });

  const cells = [];
  // Empty padding cells for start of month
  for (let i = 0; i < firstDayOfWeek; i++) {
    cells.push(<div key={`pad-${i}`} className="calendar-day-cell empty" />);
  }

  // Days of month
  for (let day = 1; day <= daysInMonth; day++) {
    const dateStr = `${year}-${month.toString().padStart(2, '0')}-${day.toString().padStart(2, '0')}`;
    const dayEvents = eventsByDate[dateStr] || [];
    const isToday =
      new Date().getFullYear() === year &&
      new Date().getMonth() + 1 === month &&
      new Date().getDate() === day;

    cells.push(
      <div key={`day-${day}`} className={`calendar-day-cell ${isToday ? 'today' : ''}`}>
        <div className="day-number">{day}</div>
        <div className="day-events">
          {dayEvents.map((ev) => (
            <div
              key={ev.id}
              className={`event-chip ${ev.type}`}
              style={{ borderLeftColor: ev.color || '#3b82f6' }}
              title={ev.title}
            >
              {ev.title}
            </div>
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className="app-layout">
      <Sidebar />
      <Navbar title="Calendar" />
      <main className="main-content">
        <div className="calendar-container">
          <div className="calendar-header">
            <div>
              <h1 className="page-title">📅 Monthly Study Calendar</h1>
              <p className="page-subtitle">Overview of scheduled study tasks, upcoming exams, and completed study logs.</p>
            </div>
        <div className="calendar-nav-controls">
          <button className="btn-cal-nav" onClick={handlePrevMonth}>◀ Prev</button>
          <span className="current-month-label">{monthNames[month - 1]} {year}</span>
          <button className="btn-cal-nav" onClick={handleNextMonth}>Next ▶</button>
        </div>
      </div>

      {loading ? (
        <div className="calendar-loading">Loading Calendar Events...</div>
      ) : (
        <div className="calendar-grid-wrapper">
          <div className="calendar-weekdays">
            <span>Sun</span>
            <span>Mon</span>
            <span>Tue</span>
            <span>Wed</span>
            <span>Thu</span>
            <span>Fri</span>
            <span>Sat</span>
          </div>
          <div className="calendar-days-grid">{cells}</div>
        </div>
      )}
        </div>
      </main>
    </div>
  );
};


