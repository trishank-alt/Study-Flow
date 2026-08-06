import api from './api';

export interface LearningProfileData {
  average_session_minutes: number;
  preferred_study_time: string;
  weak_topics: string[];
  consistency_score: number;
  preferred_session_length: string;
  subject_mastery: Record<string, number>;
  last_computed: string;
}

export const getLearningProfile = async (): Promise<LearningProfileData> => {
  const res = await api.get<LearningProfileData>('/personalization/profile');
  return res.data;
};
