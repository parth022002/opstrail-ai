import { HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { catchError, throwError } from 'rxjs';

export interface ApiNormalizedError {
  status: number;
  code: string;
  message: string;
  requestId?: string;
  correlationId?: string;
  fieldErrors: ReadonlyArray<{ field: string; message: string; code: string }>;
}

export function normalizeHttpError(err: unknown): ApiNormalizedError {
  if (err instanceof HttpErrorResponse) {
    const body = err.error as Record<string, unknown> | null;
    if (body && typeof body === 'object') {
      const msg =
        (typeof body['message'] === 'string' && body['message']) ||
        (typeof body['detail'] === 'string' && body['detail']) ||
        `Request failed (${err.status})`;
      const fieldErrorsRaw = Array.isArray(body['field_errors']) ? body['field_errors'] : [];
      return {
        status: err.status,
        code: typeof body['code'] === 'string' ? body['code'] : `HTTP_${err.status}`,
        message: msg,
        requestId: typeof body['request_id'] === 'string' ? body['request_id'] : undefined,
        correlationId: typeof body['correlation_id'] === 'string' ? body['correlation_id'] : undefined,
        fieldErrors: fieldErrorsRaw.map((f) => {
          const item = (f ?? {}) as Record<string, unknown>;
          return {
            field: String(item['field'] ?? 'request'),
            message: String(item['message'] ?? 'Invalid value'),
            code: String(item['code'] ?? 'validation_error'),
          };
        }),
      };
    }
    return {
      status: err.status,
      code: `HTTP_${err.status}`,
      message: err.status === 0 ? 'Unable to reach OpsTrail API.' : `HTTP ${err.status} error`,
      fieldErrors: [],
    };
  }
  return {
    status: 500,
    code: 'UNKNOWN_ERROR',
    message: 'Unexpected client error occurred.',
    fieldErrors: [],
  };
}

export const errorInterceptor: HttpInterceptorFn = (req, next) =>
  next(req).pipe(catchError((err) => throwError(() => normalizeHttpError(err))));
