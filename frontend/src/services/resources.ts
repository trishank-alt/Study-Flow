import api from './api';
import type {
  Resource,
  ResourceAskRequest,
  ResourceAskResponse,
  ReindexAllResponse,
  ResourceQuizRequest,
  ResourceQuizResponse,
} from '../types';

export const resourcesService = {
  async list(): Promise<Resource[]> {
    const { data } = await api.get<Resource[]>('/resources');
    return data;
  },

  async upload(
    file: File,
    title: string,
    subjectId?: number,
    topicId?: number
  ): Promise<Resource> {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('title', title);
    if (subjectId !== undefined && subjectId !== null) {
      formData.append('subject_id', subjectId.toString());
    }
    if (topicId !== undefined && topicId !== null) {
      formData.append('topic_id', topicId.toString());
    }

    const { data } = await api.post<{ message: string; resource: Resource }>(
      '/resources',
      formData,
      {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
      }
    );
    return data.resource;
  },

  async remove(id: number): Promise<void> {
    await api.delete(`/resources/${id}`);
  },

  async ask(payload: ResourceAskRequest): Promise<ResourceAskResponse> {
    const { data } = await api.post<ResourceAskResponse>('/resources/ask', payload);
    return data;
  },

  async reindex(id: number): Promise<Resource> {
    const { data } = await api.post<{ message: string; resource: Resource }>(
      `/resources/${id}/reindex`
    );
    return data.resource;
  },

  async reindexAll(onlyUnindexed = false): Promise<ReindexAllResponse> {
    const { data } = await api.post<ReindexAllResponse>(
      `/resources/reindex-all`,
      null,
      { params: { only_unindexed: onlyUnindexed } }
    );
    return data;
  },

  async generateQuiz(payload: ResourceQuizRequest): Promise<ResourceQuizResponse> {
    const { data } = await api.post<ResourceQuizResponse>('/resources/quiz', payload);
    return data;
  },
};
