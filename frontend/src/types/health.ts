export interface DatabaseHealth {
  status: 'connected' | 'disconnected';
  latency_ms: number | null;
  error: string | null;
}

export interface ServiceCapabilities {
  bedrock_configured: boolean;
  phase: string;
}

export interface HealthResponse {
  status: 'healthy' | 'degraded';
  service: string;
  version: string;
  environment: string;
  timestamp: string;
  uptime_seconds: number;
  database: DatabaseHealth;
  capabilities: ServiceCapabilities;
}

export interface HealthCheckResult {
  data: HealthResponse;
  roundTripMs: number;
}
