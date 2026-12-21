import { apiClient } from './apiClient';
import type { HealthCheckResult, HealthResponse } from '../types/health';

export async function fetchBackendHealth(): Promise<HealthCheckResult> {
  const start = performance.now();
  const response = await apiClient.get<HealthResponse>('/health');
  const roundTripMs = Math.round((performance.now() - start) * 10) / 10;
  return {
    data: response.data,
    roundTripMs,
  };
}
