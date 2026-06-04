import apiClient from '@/lib/api';
import type {
  ReviewQueueReadViewResponse,
  ReviewQueueViewItem,
} from './reviewQueueModel';
import { toReviewQueueViewItemFromReadView } from './reviewQueueModel';

export async function fetchReviewQueueViewItems(): Promise<ReviewQueueViewItem[]> {
  const response = await apiClient.get<ReviewQueueReadViewResponse>('/api/governance/review-queue-v2');
  return response.data.items.map(toReviewQueueViewItemFromReadView);
}
