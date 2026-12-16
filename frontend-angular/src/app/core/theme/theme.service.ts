import { Injectable, PLATFORM_ID, inject, signal } from '@angular/core';
import { isPlatformBrowser } from '@angular/common';

export type OpsTrailTheme = 'dark' | 'light';

const STORAGE_KEY = 'opstrail_theme_v1';

@Injectable({ providedIn: 'root' })
export class OpsTrailThemeService {
  private readonly isBrowser = isPlatformBrowser(inject(PLATFORM_ID));
  readonly theme = signal<OpsTrailTheme>('dark');

  constructor() {
    if (this.isBrowser) {
      const saved = window.localStorage?.getItem(STORAGE_KEY);
      if (saved === 'light' || saved === 'dark') {
        this.applyTheme(saved);
      } else {
        this.applyTheme('dark');
      }
    }
  }

  toggle(): void {
    this.setTheme(this.theme() === 'dark' ? 'light' : 'dark');
  }

  setTheme(next: OpsTrailTheme): void {
    this.applyTheme(next);
    if (this.isBrowser) {
      try {
        window.localStorage?.setItem(STORAGE_KEY, next);
      } catch {
        // ignore storage restrictions in private browsing
      }
    }
  }

  private applyTheme(mode: OpsTrailTheme): void {
    this.theme.set(mode);
    if (this.isBrowser && typeof document !== 'undefined') {
      document.documentElement.setAttribute('data-theme', mode);
    }
  }
}
