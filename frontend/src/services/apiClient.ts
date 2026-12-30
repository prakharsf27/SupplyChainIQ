import axios, { AxiosError, type InternalAxiosRequestConfig } from 'axios';

const envBaseUrl = import.meta.env.VITE_API_BASE_URL?.trim();

if (!envBaseUrl && import.meta.env.PROD) {
  // Surface configuration error explicitly instead of silently targeting localhost in production.
  console.error(
    'SupplyChainIQ configuration error: VITE_API_BASE_URL is not set for production build.',
  );
}

export const API_BASE_URL =
  envBaseUrl || (import.meta.env.DEV ? 'http://localhost:8000/api/v1' : '/api/v1');

export const TOKEN_STORAGE_KEY = 'supplychainiq_access_token';

const TRANSIENT_STATUS_CODES = new Set([502, 503, 504]);
const MAX_GET_RETRIES = 1;

interface RetryableConfig extends InternalAxiosRequestConfig {
  __retryCount?: number;
}

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 35000,
  headers: {
    Accept: 'application/json',
  },
});

apiClient.interceptors.request.use((config) => {
  const token = window.localStorage.getItem(TOKEN_STORAGE_KEY);
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

let unauthorizedHandler: (() => void) | null = null;

export function registerUnauthorizedHandler(handler: () => void) {
  unauthorizedHandler = handler;
}

apiClient.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const config = error.config as RetryableConfig | undefined;
    const reqUrl = config?.url || '';
    const status = error.response?.status;

    if (
      status === 401 &&
      !reqUrl.includes('/auth/login') &&
      !reqUrl.includes('/auth/register')
    ) {
      unauthorizedHandler?.();
      return Promise.reject(error);
    }

    // Retry idempotent GET requests once on transient Render cold-start / gateway errors.
    const isIdempotentGet = config?.method?.toLowerCase() === 'get';
    const isTransient =
      (status !== undefined && TRANSIENT_STATUS_CODES.has(status)) ||
      error.code === 'ECONNABORTED' ||
      error.code === 'ERR_NETWORK';

    if (
      config &&
      isIdempotentGet &&
      isTransient &&
      (config.__retryCount ?? 0) < MAX_GET_RETRIES
    ) {
      config.__retryCount = (config.__retryCount ?? 0) + 1;
      await new Promise((resolve) => window.setTimeout(resolve, 1200));
      return apiClient.request(config);
    }

    return Promise.reject(error);
  },
);

export function extractApiError(error: unknown, fallback = 'Unexpected error occurred'): string {
  if (axios.isAxiosError(error)) {
    if (error.response?.status === 503) {
      const data = error.response?.data as { error?: { message?: string }; detail?: string } | undefined;
      const raw = data?.error?.message || (typeof data?.detail === 'string' ? data.detail : '');
      if (raw) return raw;
      return 'Service temporarily unavailable. The backend may be waking up — please retry in a moment.';
    }
    const data = error.response?.data as
      | { error?: { message?: string }; detail?: string | Array<{ msg?: string }> }
      | undefined;
    if (data?.error?.message) return data.error.message;
    if (typeof data?.detail === 'string') return data.detail;
    if (Array.isArray(data?.detail) && data.detail.length > 0) {
      return data.detail.map((d) => d.msg || 'Invalid input').join('; ');
    }
    if (error.code === 'ECONNABORTED') {
      return 'Request timed out while waiting for the server. Please retry.';
    }
    if (error.message) return error.message;
  }
  if (error instanceof Error) return error.message;
  return fallback;
}
