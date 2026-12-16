import { CommonModule } from '@angular/common';
import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { RouterModule } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { firstValueFrom } from 'rxjs';
import { OpsTrailApiService } from '../../api/opstrail-api.service';
import { StatusBadgeComponent } from '../../shared/components/status-badge.component';
import { WorkspaceFacade } from '../../state/workspace.facade';

@Component({
  selector: 'ot-analysis-runs-list',
  standalone: true,
  imports: [CommonModule, RouterModule, MatButtonModule, StatusBadgeComponent],
  template: `
    <div class="ot-head">
      <div>
        <h1>Analysis Runs &amp; Job Orchestration</h1>
        <p class="ot-muted">Authoritative PostgreSQL job states: queued, validating, processing, succeeded, succeeded_with_warnings, failed, cancelled.</p>
      </div>
      <button mat-stroked-button type="button" [disabled]="busy() || !facade.activeWorkspace()" (click)="recoverStale()">
        Recover Stale Jobs
      </button>
    </div>

    @if (statusMsg()) { <div class="ot-banner">{{ statusMsg() }}</div> }

    <section class="ot-card">
      @if (runs().length === 0) {
        <p class="ot-muted">No runs found in the active workspace yet. Upload and validate a dataset first.</p>
      } @else {
        <div class="ot-table-wrap">
          <table class="ot-table">
            <thead>
              <tr><th>Run</th><th>Status</th><th>Progress</th><th>Cases</th><th>Actions</th></tr>
            </thead>
            <tbody>
              @for (r of runs(); track r['id']) {
                <tr>
                  <td class="ot-mono">{{ String(r['id']).slice(0, 8) }}</td>
                  <td><ot-status-badge [status]="String(r['status'])" /></td>
                  <td>{{ r['stage_label'] }} ({{ r['progress_pct'] }}%)</td>
                  <td class="ot-mono">{{ r['case_count'] ?? '—' }}</td>
                  <td class="ot-actions">
                    <a mat-stroked-button [routerLink]="['/app/analysis', r['id'], 'overview']">Overview</a>
                    <a mat-stroked-button [routerLink]="['/app/analysis', r['id'], 'operations']">KPIs</a>
                    @if (r['status'] === 'failed' || r['status'] === 'cancelled') {
                      <button mat-button type="button" (click)="retry(String(r['id']))">Retry</button>
                    }
                    @if (r['status'] === 'queued' || r['status'] === 'validating' || r['status'] === 'processing') {
                      <button mat-button type="button" (click)="cancel(String(r['id']))">Cancel</button>
                    }
                  </td>
                </tr>
              }
            </tbody>
          </table>
        </div>
      }
    </section>
  `,
  styles: [`
    .ot-head { display: flex; justify-content: space-between; align-items: center; gap: 1rem; margin-bottom: 1rem; flex-wrap: wrap; }
    .ot-head h1 { margin: 0 0 0.2rem; }
    .ot-muted { color: var(--ot-ink-secondary); margin: 0; font-size: 0.9rem; }
    .ot-actions { display: flex; gap: 0.45rem; flex-wrap: wrap; align-items: center; }
    .ot-banner { background: var(--ot-status-info-bg); color: var(--ot-status-info-fg); padding: 0.7rem 1rem; border-radius: 10px; margin-bottom: 1rem; }
  `],
})
export class AnalysisRunsListComponent implements OnInit {
  protected readonly facade = inject(WorkspaceFacade);
  private readonly api = inject(OpsTrailApiService);
  protected readonly String = String;
  protected readonly busy = signal(false);
  protected readonly statusMsg = signal<string | null>(null);

  protected readonly runs = computed(
    () => (this.facade.overview()?.['runs'] as Record<string, unknown>[] | undefined) ?? []
  );

  ngOnInit(): void {
    void this.facade.refreshOverview();
  }

  protected async recoverStale(): Promise<void> {
    const ws = this.facade.activeWorkspace();
    if (!ws) return;
    this.busy.set(true);
    try {
      const res = await firstValueFrom(this.api.recoverStaleRuns(ws.id));
      await this.facade.refreshOverview();
      this.statusMsg.set(`Stale run recovery checked: ${res['recovered_count']} run(s) marked failed.`);
    } finally {
      this.busy.set(false);
    }
  }

  protected async retry(runId: string): Promise<void> {
    await firstValueFrom(this.api.retryAnalysisRun(runId));
    await this.facade.refreshOverview();
  }

  protected async cancel(runId: string): Promise<void> {
    await firstValueFrom(this.api.cancelAnalysisRun(runId));
    await this.facade.refreshOverview();
  }
}
