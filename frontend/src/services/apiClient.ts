import axios, { AxiosError } from 'axios';

const envBaseUrl = import.meta.env.VITE_API_BASE_URL?.trim();

if (!envBaseUrl && import.meta.env.PROD) {
  // Surface configuration error explicitly instead of silently targeting localhost in production.
  console.error(
    'SupplyChainIQ configuration error: VITE_API_BASE_URL is not set for production build.',
  );
}

export const API_BASE_URL = envBaseUrl || (import.meta.env.DEV ? 'http://localhost:8000/api/v1' : '/api/v1');

export const TOKEN_STORAGE_KEY = 'supplychainiq_access_token';

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 25000,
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
  (error: AxiosError) => {
    const reqUrl = error.config?.url || '';
    if (
      error.response?.status === 401 &&
      !reqUrl.includes('/auth/login') &&
      !reqUrl.includes('/auth/register')
    ) {
      unauthorizedHandler?.();
    }
    return Promise.reject(error);
  },
);

export function extractApiError(error: unknown, fallback = 'Unexpected error occurred'): string {
  if (axios.isAxiosError(error)) {
    const data = error.response?.data as
      | { error?: { message?: string }; detail?: string | Array<{ msg?: string }> }
      | undefined;
    if (data?.error?.message) return data.error.message;
    if (typeof data?.detail === 'string') return data.detail;
    if (Array.isArray(data?.detail) && data.detail.length > 0) {
      return data.detail.map((d) => d.msg || 'Invalid input').join('; ');
    }
    if (error.message) return error.message;
  }
  if (error instanceof Error) return error.message;
  return fallback;
}
