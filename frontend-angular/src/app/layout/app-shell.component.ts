import { CommonModule } from '@angular/common';
import { Component, OnInit, inject } from '@angular/core';
import { RouterModule } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { OpsTrailLogoComponent } from '../shared/components/brand-logo.component';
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
          <a routerLink="/app" routerLinkActive="active" [routerLinkActiveOptions]="{ exact: true }">Workspace Home</a>
          <a routerLink="/app/analysis" routerLinkActive="active">Analysis Runs</a>
          <a routerLink="/app/improvements" routerLinkActive="active">Improvements Register</a>
          <a routerLink="/app/reports" routerLinkActive="active">Signed Reports</a>
          <a routerLink="/app/settings" routerLinkActive="active">Settings &amp; Audit</a>
          <a routerLink="/app/advanced/risk-scenarios" routerLinkActive="active" class="ot-nav-gated">
            P1 Gates &amp; AI
            <ot-status-badge [status]="facade.p1AnyEnabled() ? 'ready' : 'gated'" [customLabel]="facade.p1AnyEnabled() ? 'Active' : 'P1 Gated'" />
          </a>
        </nav>

        <div class="ot-sidebar-footer">
          <a routerLink="/resources/metrics-glossary">Metric Dictionary (M01–M17)</a>
          <a routerLink="/trust">Security &amp; Trust</a>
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
          Developed by <strong>Parth Ahuja</strong> &bull; All rights limited to the developer &bull; Proof of Concept (POC) only — not a final production project.
        </footer>
      </div>
      <ot-project-rag-chatbot />
    </div>
  `,
  styles: [`
    .ot-app-layout {
      display: grid;
      grid-template-columns: 278px 1fr;
      min-height: 100vh;
      background:
        radial-gradient(circle at 82% 6%, rgba(58, 150, 255, 0.08), transparent 36%),
        radial-gradient(circle at 26% 92%, rgba(34, 230, 240, 0.07), transparent 34%),
        var(--ot-canvas-light);
    }
    .ot-sidebar {
      position: relative;
      overflow: hidden;
      background:
        radial-gradient(circle at 20% 0%, rgba(34, 230, 240, 0.16), transparent 42%),
        radial-gradient(circle at 90% 18%, rgba(130, 82, 255, 0.18), transparent 48%),
        linear-gradient(180deg, #04081c 0%, #07102f 65%, #050a22 100%);
      color: #e9effa;
      padding: 1.25rem 1rem;
      display: flex;
      flex-direction: column;
      gap: 1.2rem;
      border-right: 1px solid rgba(148, 179, 255, 0.14);
    }
    .ot-brand-link {
      display: inline-flex;
      align-items: center;
      text-decoration: none;
      padding: 0.25rem 0.2rem;
    }
    .ot-ws-picker {
      background: rgba(255, 255, 255, 0.05);
      border: 1px solid rgba(148, 179, 255, 0.16);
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
      background: #0a1436;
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
      transition: background-color 150ms ease, color 150ms ease, border-color 150ms ease;
    }
    .ot-nav a:hover { background: rgba(255, 255, 255, 0.08); color: #ffffff; }
    .ot-nav a.active {
      background: linear-gradient(95deg, rgba(34, 230, 240, 0.18), rgba(130, 82, 255, 0.2));
      color: #ffffff;
      border-color: rgba(34, 230, 240, 0.38);
    }
    .ot-sidebar-footer {
      border-top: 1px solid rgba(148, 179, 255, 0.14);
      padding-top: 0.8rem;
      display: flex;
      flex-direction: column;
      gap: 0.35rem;
      font-size: 0.8rem;
    }
    .ot-sidebar-footer a { color: #a7bce0; text-decoration: none; }
    .ot-sidebar-footer a:hover { color: var(--ot-cyan-400); }
    .ot-main-col { display: flex; flex-direction: column; min-width: 0; }
    .ot-topbar {
      background: rgba(255, 255, 255, 0.88);
      backdrop-filter: blur(10px);
      border-bottom: 1px solid var(--ot-border-light);
      padding: 0.85rem 1.5rem;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 0.75rem;
    }
    .ot-topbar-sub { display: block; font-size: 0.78rem; color: var(--ot-ink-secondary); }
    .ot-topbar-actions { display: flex; gap: 0.5rem; align-items: center; }
    .ot-content { padding: 1.5rem; max-width: 1380px; width: 100%; margin: 0 auto; flex: 1; }
    .ot-app-footer {
      border-top: 1px solid var(--ot-border-light);
      padding: 0.85rem 1.5rem;
      font-size: 0.78rem;
      color: var(--ot-ink-secondary);
      background: rgba(255, 255, 255, 0.9);
    }
    .ot-alert {
      margin: 1rem 1.5rem 0;
      padding: 0.8rem 1rem;
      border-radius: 10px;
      background: var(--ot-status-bad-bg);
      color: var(--ot-status-bad-fg);
      font-weight: 500;
    }
    @media (max-width: 960px) {
      .ot-app-layout { grid-template-columns: 1fr; }
    }
  `],
})
export class AppShellComponent implements OnInit {
  protected readonly facade = inject(WorkspaceFacade);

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
