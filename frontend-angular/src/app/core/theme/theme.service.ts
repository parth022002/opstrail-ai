import { Injectable, PLATFORM_ID, inject, signal } from '@angular/core';
import { isPlatformBrowser } from '@angular/common';

export type OpsTrailTheme = 'signature';

@Injectable({ providedIn: 'root' })
export class OpsTrailThemeService {
  private readonly isBrowser = isPlatformBrowser(inject(PLATFORM_ID));
  readonly theme = signal<OpsTrailTheme>('signature');

  constructor() {
    if (this.isBrowser && typeof document !== 'undefined') {
      document.documentElement.setAttribute('data-theme', 'signature');
    }
  }
}
