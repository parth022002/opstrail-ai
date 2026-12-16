import { HttpInterceptorFn } from '@angular/common/http';
import { environment } from '../../../environments/environment';

export const authInterceptor: HttpInterceptorFn = (req, next) => {
  if (!req.url.includes('/api/v1')) {
    return next(req);
  }
  const headers: Record<string, string> = {};
  const sessionToken =
    typeof sessionStorage !== 'undefined' ? sessionStorage.getItem('opstrail_session_token') : null;
  if (!req.headers.has('Authorization')) {
    if (sessionToken) {
      headers['Authorization'] = `Bearer ${sessionToken}`;
    } else if (!environment.production && environment.devAuthToken) {
      headers['Authorization'] = `Bearer ${environment.devAuthToken}`;
    }
  }
  return next(
    req.clone({
      withCredentials: true,
      setHeaders: headers,
    })
  );
};
