import api from './api';

export interface DashboardData {
  greeting: string;
  today_goal: {
    hours_studied: number;
    target_hours: number;
    target_topics: number;
    progress_pct: number;
  };
  upcoming_exams: Array<{
    id: number;
    subject_name: string;
    name: string;
    exam_date: string;
    days_left: number;
  }>;
  weakest_topics: Array<{
    id: number;
    title: string;
    subject_name: string;
    completion_percentage: number;
    difficulty: string;
  }>;
  today_suggested_revision: Array<{
    id: number;
    title: string;
    subject_name: string;
    estimated_hours: number;
  }>;
  gamification: {
    xp: number;
    level: number;
    current_streak: number;
    longest_streak: number;
  };
}

export const getDashboardData = async (): Promise<DashboardData> => {
  const response = await api.get<DashboardData>('/dashboard');
  return response.data;
};
