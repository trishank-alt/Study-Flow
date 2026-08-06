import api from './api';

export interface GamificationProfile {
  xp: number;
  level: number;
  current_streak: number;
  longest_streak: number;
  xp_for_current_level: number;
  xp_for_next_level: number;
  level_progress_pct: number;
}

export const getGamificationProfile = async (): Promise<GamificationProfile> => {
  const res = await api.get<GamificationProfile>('/gamification/profile');
  return res.data;
};
