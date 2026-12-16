import { HttpInterceptorFn } from '@angular/common/http';

export const correlationInterceptor: HttpInterceptorFn = (req, next) => {
  if (!req.url.includes('/api/v1')) {
    return next(req);
  }
  const correlationId =
    typeof crypto !== 'undefined' && 'randomUUID' in crypto
      ? crypto.randomUUID()
      : `corr-${Date.now()}-${Math.random().toString(16).slice(2, 10)}`;

  return next(
    req.clone({
      setHeaders: {
        'X-Correlation-ID': req.headers.get('X-Correlation-ID') ?? correlationId,
      },
    })
  );
};
