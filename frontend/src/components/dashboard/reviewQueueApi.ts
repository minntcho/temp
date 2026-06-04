import apiClient from '@/lib/api';
import {
  ReviewQueueItem,
  ReviewQueueViewItem,
  toReviewQueueViewItem,
} from './reviewQueueModel';

interface LegacyReviewQueueResponse {
  items: ReviewQueueItem[];
}

export async function fetchLegacyReviewQueueViewItems(): Promise<ReviewQueueViewItem[]> {
  const response = await apiClient.get<LegacyReviewQueueResponse>('/api/governance/review-queue');
  return response.data.items.map(toReviewQueueViewItem);
}

export async function fetchReviewQueueViewItems(): Promise<ReviewQueueViewItem[]> {
  return fetchLegacyReviewQueueViewItems();
}
