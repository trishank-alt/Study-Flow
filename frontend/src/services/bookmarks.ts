import api from './api';

export interface BookmarkItem {
  id: number;
  user_id: number;
  entity_type: string;
  entity_id?: number;
  title: string;
  notes?: string;
  created_at?: string;
}

export const getBookmarks = async (): Promise<BookmarkItem[]> => {
  const res = await api.get<BookmarkItem[]>('/bookmarks');
  return res.data;
};

export const createBookmark = async (payload: Omit<BookmarkItem, 'id' | 'user_id'>): Promise<BookmarkItem> => {
  const res = await api.post<BookmarkItem>('/bookmarks', payload);
  return res.data;
};

export const deleteBookmark = async (id: number): Promise<void> => {
  await api.delete(`/bookmarks/${id}`);
};
