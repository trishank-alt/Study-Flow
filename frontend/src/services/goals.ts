import api from './api';

export interface DailyGoal {
  id: number;
  user_id: number;
  target_hours: number;
  target_topics: number;
  target_mcqs: number;
}

export const getDailyGoals = async (): Promise<DailyGoal> => {
  const res = await api.get<DailyGoal>('/goals');
  return res.data;
};

export const updateDailyGoals = async (data: Omit<DailyGoal, 'id' | 'user_id'>): Promise<DailyGoal> => {
  const res = await api.put<DailyGoal>('/goals', data);
  return res.data;
};
