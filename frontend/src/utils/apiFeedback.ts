import type { NotImplementedResponse } from '../types/domain';

export interface EndpointFeedback {
  title: string;
  statusCode: number;
  endpoint: string;
  stagePlanned?: string;
  message: string;
  tone?: 'info' | 'success' | 'error';
  details?: Record<string, unknown> | null;
}

export function fromApiErrorPayload(
  title: string,
  statusCode: number,
  endpoint: string,
  message: string,
  payload?: NotImplementedResponse | Record<string, unknown>,
): EndpointFeedback {
  const stagePlanned =
    payload && 'stage_planned' in payload && typeof payload.stage_planned === 'string'
      ? payload.stage_planned
      : undefined;
  const details =
    payload && 'details' in payload && payload.details && typeof payload.details === 'object'
      ? (payload.details as Record<string, unknown>)
      : null;

  return {
    title,
    statusCode,
    endpoint,
    stagePlanned,
    message,
    tone: statusCode === 501 ? 'info' : 'error',
    details,
  };
}
