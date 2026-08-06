import api from './api';

export interface SearchResultItem {
  id: number;
  title: string;
  type: 'subject' | 'topic' | 'resource';
  subtitle: string;
  subject_id?: number;
  file_path?: string;
}

export interface SearchResults {
  subjects: SearchResultItem[];
  topics: SearchResultItem[];
  resources: SearchResultItem[];
}

export const searchAll = async (q: string): Promise<SearchResults> => {
  const res = await api.get<SearchResults>(`/search?q=${encodeURIComponent(q)}`);
  return res.data;
};
