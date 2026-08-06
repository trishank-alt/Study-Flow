import api from './api';

export interface SmartNotification {
  rule: 'STALE_SUBJECT' | 'EXAM_APPROACHING';
  subject_id?: number;
  subject_name?: string;
  days_inactive?: number;
  exam_id?: number;
  exam_name?: string;
  days_left?: number;
  message: string;
  recommended_chunks?: Array<{ title: string; recommended_minutes: number }>;
}

export const getSmartNotifications = async (): Promise<SmartNotification[]> => {
  const res = await api.get<SmartNotification[]>('/notifications/recommendations');
  return res.data;
};
