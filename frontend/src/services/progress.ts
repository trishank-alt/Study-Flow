import api from './api';

export interface LogSessionPayload {
  topic_id: number;
  duration_minutes: number;
  started_at?: string;
  ended_at?: string;
  notes?: string;
  rating?: number;
}

export interface HeatmapItem {
  date: string;
  minutes: number;
  intensity: number;
}

export interface ConsistencyScore {
  period_days: number;
  active_days: number;
  consistency_score: number;
  percentage: number;
}

export interface SubjectDistribution {
  subject_name: string;
  total_minutes: number;
  hours: number;
}

export interface HistoryItem {
  id: number;
  duration_minutes: number;
  completed_at: string;
  notes?: string;
  rating?: number;
  topic_title: string;
  subject_name: string;
}

export const logStudySession = async (payload: LogSessionPayload) => {
  const res = await api.post('/progress/sessions', payload);
  return res.data;
};

export const getHeatmap = async (days: number = 90): Promise<HeatmapItem[]> => {
  const res = await api.get<HeatmapItem[]>(`/progress/heatmap?days=${days}`);
  return res.data;
};

export const getConsistency = async (days: number = 30): Promise<ConsistencyScore> => {
  const res = await api.get<ConsistencyScore>(`/progress/consistency?days=${days}`);
  return res.data;
};

export const getDistribution = async (): Promise<SubjectDistribution[]> => {
  const res = await api.get<SubjectDistribution[]>('/progress/distribution');
  return res.data;
};

export const getStudyHistory = async (limit: number = 30): Promise<HistoryItem[]> => {
  const res = await api.get<HistoryItem[]>(`/progress/history?limit=${limit}`);
  return res.data;
};
