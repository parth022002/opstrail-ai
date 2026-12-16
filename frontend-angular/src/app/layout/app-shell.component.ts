import { CommonModule } from '@angular/common';
import { Component, OnInit, inject } from '@angular/core';
import { RouterModule } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { OpsTrailThemeService } from '../core/theme/theme.service';
import { OpsTrailLogoComponent } from '../shared/components/brand-logo.component';
import { OpsTrailIconComponent } from '../shared/components/ot-icon.component';
import { StatusBadgeComponent } from '../shared/components/status-badge.component';
import { ProjectRagChatbotComponent } from '../shared/components/project-rag-chatbot.component';
import { WorkspaceFacade } from '../state/workspace.facade';

@Component({
  selector: 'ot-app-shell',
  standalone: true,
  imports: [
    CommonModule,
    RouterModule,
    MatButtonModule,
    OpsTrailLogoComponent,
    OpsTrailIconComponent,
    StatusBadgeComponent,
    ProjectRagChatbotComponent,
  ],
  template: `
    <div class="ot-app-layout">
      <aside class="ot-sidebar" aria-label="OpsTrail workspace navigation">
        <a routerLink="/" class="ot-brand-link" aria-label="OpsTrail AI Home">
          <ot-brand-logo variant="dark" [compact]="true" />
        </a>

        <div class="ot-ws-picker">
          <label for="ws-select" class="ot-label">Active Workspace</label>
          <select
            id="ws-select"
            class="ot-select"
            [value]="facade.activeWorkspace()?.id ?? ''"
            (change)="onWorkspaceChange($event)"
          >
            @if (facade.workspaces().length === 0) {
              <option value="">No workspace yet</option>
            }
            @for (ws of facade.workspaces(); track ws.id) {
              <option [value]="ws.id">{{ ws.name }} ({{ ws.role }})</option>
            }
          </select>
          <div class="ot-meta-row">
            <ot-status-badge [status]="facade.currentRole()" />
            @if (facade.me()?.demo_role_switching_enabled) {
              <select
                aria-label="Switch development persona role"
                class="ot-role-select"
                [value]="facade.me()?.active_demo_role ?? 'owner'"
                (change)="onRoleChange($event)"
              >
                @for (r of facade.me()?.available_demo_roles ?? []; track r) {
                  <option [value]="r">{{ r }}</option>
                }
              </select>
            }
          </div>
        </div>

        <nav class="ot-nav">
          <a routerLink="/app" routerLinkActive="active" [routerLinkActiveOptions]="{ exact: true }">
            <span class="ot-nav-label"><ot-icon name="home-grid" [size]="17" /> Workspace Home</span>
          </a>
          <a routerLink="/app/analysis" routerLinkActive="active">
            <span class="ot-nav-label"><ot-icon name="compass" [size]="17" /> Analysis Runs</span>
          </a>
          <a routerLink="/app/improvements" routerLinkActive="active">
            <span class="ot-nav-label"><ot-icon name="target" [size]="17" /> Improvements Register</span>
          </a>
          <a routerLink="/app/reports" routerLinkActive="active">
            <span class="ot-nav-label"><ot-icon name="file-seal" [size]="17" /> Signed Reports</span>
          </a>
          <a routerLink="/app/settings" routerLinkActive="active">
            <span class="ot-nav-label"><ot-icon name="sliders" [size]="17" /> Settings &amp; Audit</span>
          </a>
          <a routerLink="/app/advanced/risk-scenarios" routerLinkActive="active" class="ot-nav-gated">
            <span class="ot-nav-label"><ot-icon name="flask" [size]="17" /> P1 Gates &amp; AI</span>
            <ot-status-badge [status]="facade.p1AnyEnabled() ? 'ready' : 'gated'" [customLabel]="facade.p1AnyEnabled() ? 'Active' : 'P1 Gated'" />
          </a>
        </nav>

        <div class="ot-sidebar-footer">
          <a routerLink="/resources/metrics-glossary">
            <ot-icon name="book-open" [size]="14" /> Metric Dictionary (M01–M17)
          </a>
          <a routerLink="/trust">
            <ot-icon name="shield-check" [size]="14" /> Security &amp; Trust
          </a>
        </div>
      </aside>

      <div class="ot-main-col">
        <header class="ot-topbar">
          <div>
            <strong>{{ facade.activeWorkspace()?.name ?? 'OpsTrail Process Intelligence' }}</strong>
            <span class="ot-topbar-sub">
              API v1 • Metric v{{ facade.systemGates()?.metric_version ?? '1.0.0' }} •
              Auth: {{ facade.me()?.auth_mode ?? 'dev_token' }}
            </span>
          </div>
          <div class="ot-topbar-actions">
            <button
              mat-stroked-button
              type="button"
              data-testid="theme-toggle"
              [attr.aria-label]="themeSvc.theme() === 'dark' ? 'Switch to Light theme' : 'Switch to Dark theme'"
              (click)="themeSvc.toggle()"
            >
              <ot-icon [name]="themeSvc.theme() === 'dark' ? 'sun' : 'moon'" [size]="16" />
              {{ themeSvc.theme() === 'dark' ? 'Light Canvas' : 'Dark Canvas' }}
            </button>
            <button mat-stroked-button type="button" (click)="facade.bootstrap()">Refresh</button>
            <a mat-flat-button color="primary" routerLink="/">Overview Site</a>
          </div>
        </header>

        @if (facade.errorMessage()) {
          <div class="ot-alert" role="alert">{{ facade.errorMessage() }}</div>
        }

        <main class="ot-content">
          <router-outlet />
        </main>

        <footer class="ot-app-footer">
          <div class="ot-app-footer-left">
            <span class="ot-status-dot" aria-hidden="true"></span>
            <span>Developed by <strong>Parth Ahuja</strong> &bull; All rights limited to the developer &bull; Proof of Concept (POC) only — not a final production project.</span>
          </div>
          <div class="ot-app-footer-links">
            <a routerLink="/resources/metrics-glossary">Metrics</a>
            <a routerLink="/trust">Trust</a>
            <a routerLink="/">Home</a>
          </div>
        </footer>
      </div>
      <ot-project-rag-chatbot />
    </div>
  `,
  styles: [`
    .ot-app-layout {
      display: grid;
      grid-template-columns: 282px 1fr;
      min-height: 100vh;
      color: var(--ot-ink-primary);
      background:
        radial-gradient(circle at 84% 5%, rgba(44, 234, 163, 0.08), transparent 36%),
        radial-gradient(circle at 26% 94%, rgba(157, 123, 255, 0.08), transparent 34%),
        var(--ot-canvas-light);
      transition: background 220ms ease, color 180ms ease;
    }
    .ot-sidebar {
      position: sticky;
      top: 0;
      height: 100vh;
      overflow-y: auto;
      background:
        radial-gradient(circle at 18% 0%, rgba(44, 234, 163, 0.16), transparent 44%),
        radial-gradient(circle at 92% 18%, rgba(157, 123, 255, 0.18), transparent 48%),
        linear-gradient(180deg, #050714 0%, #090E27 65%, #06091B 100%);
      color: #e9effa;
      padding: 1.25rem 1rem;
      display: flex;
      flex-direction: column;
      gap: 1.2rem;
      border-right: 1px solid rgba(44, 234, 163, 0.16);
    }
    .ot-brand-link { display: inline-flex; align-items: center; text-decoration: none; padding: 0.25rem 0.2rem; }
    .ot-ws-picker {
      background: rgba(255, 255, 255, 0.05);
      border: 1px solid rgba(148, 179, 255, 0.18);
      border-radius: 12px;
      padding: 0.78rem;
      display: flex;
      flex-direction: column;
      gap: 0.5rem;
    }
    .ot-label { font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.06em; color: #a7bce0; }
    .ot-select, .ot-role-select {
      width: 100%;
      padding: 0.45rem 0.55rem;
      border-radius: 8px;
      border: 1px solid rgba(148, 179, 255, 0.24);
      background: #0b1334;
      color: #ffffff;
      font-size: 0.84rem;
    }
    .ot-meta-row { display: flex; align-items: center; gap: 0.4rem; justify-content: space-between; }
    .ot-nav { display: flex; flex-direction: column; gap: 0.35rem; flex: 1; }
    .ot-nav a {
      color: #cedcf4;
      text-decoration: none;
      padding: 0.62rem 0.78rem;
      border-radius: 10px;
      font-size: 0.89rem;
      font-weight: 500;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 0.5rem;
      border: 1px solid transparent;
    }
    .ot-nav-label { display: inline-flex; align-items: center; gap: 0.55rem; }
    .ot-nav a:hover { background: rgba(255, 255, 255, 0.08); color: #ffffff; }
    .ot-nav a.active {
      background: linear-gradient(95deg, rgba(44, 234, 163, 0.18), rgba(157, 123, 255, 0.2));
      color: #ffffff;
      border-color: rgba(44, 234, 163, 0.42);
    }
    .ot-sidebar-footer {
      border-top: 1px solid rgba(148, 179, 255, 0.14);
      padding-top: 0.8rem;
      display: flex;
      flex-direction: column;
      gap: 0.4rem;
      font-size: 0.8rem;
    }
    .ot-sidebar-footer a {
      color: #a7bce0;
      text-decoration: none;
      display: inline-flex;
      align-items: center;
      gap: 0.4rem;
    }
    .ot-sidebar-footer a:hover { color: var(--ot-jade-400); }
    .ot-main-col { display: flex; flex-direction: column; min-width: 0; }
    .ot-topbar {
      position: sticky;
      top: 0;
      z-index: 15;
      background: var(--ot-surface-white);
      border-bottom: 1px solid var(--ot-border-light);
      padding: 0.85rem 1.75rem;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 0.75rem;
    }
    .ot-topbar-sub { display: block; font-size: 0.78rem; color: var(--ot-ink-secondary); }
    .ot-topbar-actions { display: flex; gap: 0.5rem; align-items: center; flex-wrap: wrap; }
    .ot-topbar-actions button { display: inline-flex; align-items: center; gap: 0.35rem; }
    .ot-content { padding: 1.75rem 2rem; max-width: 1400px; width: 100%; margin: 0 auto; flex: 1; }
    .ot-app-footer {
      border-top: 1px solid var(--ot-border-light);
      padding: 0.9rem 1.75rem;
      font-size: 0.78rem;
      color: var(--ot-ink-secondary);
      background: var(--ot-surface-white);
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 0.75rem;
    }
    .ot-app-footer-left { display: inline-flex; align-items: center; gap: 0.5rem; }
    .ot-status-dot { width: 8px; height: 8px; border-radius: 50%; background: #2CEAA3; flex-shrink: 0; }
    .ot-app-footer-links { display: inline-flex; gap: 1rem; }
    .ot-app-footer-links a { color: var(--ot-ink-secondary); text-decoration: none; font-weight: 500; }
    .ot-app-footer-links a:hover { color: var(--ot-jade-400); }
    .ot-alert {
      margin: 1rem 1.75rem 0;
      padding: 0.8rem 1rem;
      border-radius: 10px;
      background: var(--ot-status-bad-bg);
      color: var(--ot-status-bad-fg);
      font-weight: 500;
    }
    @media (max-width: 960px) {
      .ot-app-layout { grid-template-columns: 1fr; }
      .ot-sidebar { position: static; height: auto; }
      .ot-content { padding: 1.25rem; }
    }
  `],
})
export class AppShellComponent implements OnInit {
  protected readonly facade = inject(WorkspaceFacade);
  protected readonly themeSvc = inject(OpsTrailThemeService);

  ngOnInit(): void {
    void this.facade.bootstrap();
  }

  protected onWorkspaceChange(event: Event): void {
    const val = (event.target as HTMLSelectElement).value;
    if (val) {
      void this.facade.selectWorkspace(val);
    }
  }

  protected onRoleChange(event: Event): void {
    const val = (event.target as HTMLSelectElement).value as 'owner' | 'analyst' | 'operations_manager' | 'viewer';
    void this.facade.switchDemoRole(val);
  }
}
