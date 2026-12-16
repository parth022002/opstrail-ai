import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { ActivatedRoute, provideRouter } from '@angular/router';
import { TestBed } from '@angular/core/testing';
import { App } from './app';
import { routes } from './app.routes';
import { authInterceptor } from './core/interceptors/auth.interceptor';
import { correlationInterceptor } from './core/interceptors/correlation.interceptor';
import { errorInterceptor } from './core/interceptors/error.interceptor';
import { OpsTrailThemeService } from './core/theme/theme.service';
import { AppShellComponent } from './layout/app-shell.component';
import { MarketingShellComponent } from './layout/marketing-shell.component';
import { StaticInfoPageComponent } from './features/marketing/marketing-pages.component';
import { RiskScenariosComponent } from './features/dashboard/risk-scenarios.component';
import { StatusBadgeComponent } from './shared/components/status-badge.component';
import { ProcessMapComponent } from './shared/components/process-map.component';

describe('OpsTrail Angular App', () => {
  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [
        App,
        MarketingShellComponent,
        AppShellComponent,
        StaticInfoPageComponent,
        RiskScenariosComponent,
        StatusBadgeComponent,
        ProcessMapComponent,
      ],
      providers: [
        provideRouter(routes),
        provideHttpClient(withInterceptors([correlationInterceptor, authInterceptor, errorInterceptor])),
      ],
    }).compileComponents();
  });

  it('creates root shell cleanly', () => {
    const fixture = TestBed.createComponent(App);
    expect(fixture.componentInstance).toBeTruthy();
  });

  it('renders developer attribution and POC notice in both layout footers', () => {
    const mkt = TestBed.createComponent(MarketingShellComponent);
    mkt.detectChanges();
    const mktEl = mkt.nativeElement as HTMLElement;
    expect(mktEl.querySelector('ot-brand-logo svg')).toBeTruthy();
    const mktFooter = mktEl.querySelector('footer.ot-mkt-footer')?.textContent ?? '';
    expect(mktFooter).toContain('Parth Ahuja');
    expect(mktFooter).toContain('All rights limited to the developer');
    expect(mktFooter).toContain('Proof of Concept (POC) only');

    const app = TestBed.createComponent(AppShellComponent);
    app.detectChanges();
    const appEl = app.nativeElement as HTMLElement;
    expect(appEl.querySelector('ot-brand-logo svg')).toBeTruthy();
    const appFooter = appEl.querySelector('footer.ot-app-footer')?.textContent ?? '';
    expect(appFooter).toContain('Parth Ahuja');
    expect(appFooter).toContain('All rights limited to the developer');
    expect(appFooter).toContain('Proof of Concept (POC) only');
  });

  it('renders semantic status and epistemic badges correctly', () => {
    const fixture = TestBed.createComponent(StatusBadgeComponent);
    fixture.componentRef.setInput('status', 'succeeded_with_warnings');
    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent?.trim()).toContain('succeeded with warnings');
    expect(el.querySelector('.ot-pill--warn')).toBeTruthy();
  });

  it('renders accessible process map toggle between SVG and table', () => {
    const fixture = TestBed.createComponent(ProcessMapComponent);
    fixture.componentRef.setInput('nodes', [
      { id: 'Ticket Created', label: 'Ticket Created', event_count: 10, case_count: 10, start_count: 10, end_count: 0 },
      { id: 'Resolved', label: 'Resolved', event_count: 10, case_count: 10, start_count: 0, end_count: 10 },
    ]);
    fixture.componentRef.setInput('edges', [
      { source: 'Ticket Created', target: 'Resolved', count: 10, case_count: 10, median_wait_hours: 1.5, p90_wait_hours: 3.0, is_loop: false },
    ]);
    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('svg')).toBeTruthy();
    const tableBtn = el.querySelectorAll('button')[1];
    tableBtn.click();
    fixture.detectChanges();
    expect(el.querySelector('table.ot-table')).toBeTruthy();
  });

  it('displays zero-cost local AI optional notice in Copilot / Gates view', () => {
    const fixture = TestBed.createComponent(RiskScenariosComponent);
    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Local AI is optional. Analytics work without it. No cloud model is used.');
    expect(el.textContent).toContain('AI Analyst is currently disabled');
  });

  it('renders route-specific marketing copy on about route', () => {
    TestBed.overrideProvider(ActivatedRoute, {
      useValue: { snapshot: { routeConfig: { path: 'about' } } },
    });
    const fixture = TestBed.createComponent(StaticInfoPageComponent);
    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('About OpsTrail AI (Proof of Concept)');
    expect(el.textContent).toContain('Parth Ahuja');
  });

  it('applies the unified dual-shade signature theme with no theme toggle', () => {
    TestBed.inject(OpsTrailThemeService);
    const mkt = TestBed.createComponent(MarketingShellComponent);
    mkt.detectChanges();
    const el = mkt.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="theme-toggle"]')).toBeNull();
    const appShell = TestBed.createComponent(AppShellComponent);
    appShell.detectChanges();
    expect((appShell.nativeElement as HTMLElement).querySelector('[data-testid="theme-toggle"]')).toBeNull();
    expect(document.documentElement.getAttribute('data-theme')).toBe('signature');
  });
});
