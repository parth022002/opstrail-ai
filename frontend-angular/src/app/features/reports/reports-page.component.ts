import { CommonModule } from '@angular/common';
import { Component, OnInit, computed, effect, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { firstValueFrom } from 'rxjs';
import { OpsTrailApiService } from '../../api/opstrail-api.service';
import { StatusBadgeComponent } from '../../shared/components/status-badge.component';
import { WorkspaceFacade } from '../../state/workspace.facade';

@Component({
  selector: 'ot-reports-page',
  standalone: true,
  imports: [CommonModule, ReactiveFormsModule, MatButtonModule, StatusBadgeComponent],
  template: `
    <h1>Signed Reports &amp; Audited Exports</h1>
    <p class="ot-muted">
      All exports are private, signed with short-lived HMAC tokens, and formula-neutralized against CSV injection.
    </p>

    @if (feedback()) { <div class="ot-banner" role="status">{{ feedback() }}</div> }
    @if (errorMsg()) { <div class="ot-error" role="alert">{{ errorMsg() }}</div> }

    <article class="ot-card">
      <h2>Generate Export</h2>
      <form [formGroup]="exportForm" (ngSubmit)="generate()" class="ot-form-row">
        <label>
          Analysis Run
          <select formControlName="runId">
            <option value="">Select completed run…</option>
            @for (r of completedRuns(); track r['id']) {
              <option [value]="r['id']">{{ String(r['id']).slice(0, 8) }} ({{ r['status'] }})</option>
            }
          </select>
        </label>
        <label>
          Format
          <select formControlName="exportType">
            <option value="analysis_pdf">Executive Analysis PDF</option>
            <option value="kpi_csv">Governed KPIs CSV (Formula-Safe)</option>
            <option value="evidence_csv">Evidence Snapshot CSV</option>
            <option value="manifest_json">Reproducibility Manifest JSON</option>
          </select>
        </label>
        <button mat-flat-button color="primary" type="submit" [disabled]="exportForm.invalid || busy()">
          Generate Signed Export
        </button>
      </form>
    </article>

    <section class="ot-card ot-mt">
      <h2>Generated Exports ({{ reports().length }})</h2>
      @if (reports().length === 0) {
        <p class="ot-muted">No exports generated in this workspace yet.</p>
      } @else {
        <div class="ot-table-wrap">
          <table class="ot-table">
            <thead><tr><th>Type</th><th>Status</th><th>Filename</th><th>Size</th><th>Download</th></tr></thead>
            <tbody>
              @for (rep of reports(); track rep['id']) {
                <tr>
                  <td class="ot-mono">{{ rep['export_type'] }}</td>
                  <td><ot-status-badge [status]="String(rep['status'])" /></td>
                  <td class="ot-mono">{{ meta(rep)['filename'] ?? '—' }}</td>
                  <td class="ot-mono">{{ meta(rep)['byte_size'] ?? '—' }} B</td>
                  <td>
                    @if (rep['download_url']) {
                      <button mat-stroked-button type="button" (click)="download(String(rep['download_url']), String(meta(rep)['filename'] ?? 'opstrail-export'))">
                        Download
                      </button>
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
    .ot-muted { color: var(--ot-ink-secondary); font-size: 0.9rem; }
    .ot-form-row { display: flex; flex-wrap: wrap; gap: 0.85rem; align-items: flex-end; }
    .ot-form-row label { display: flex; flex-direction: column; gap: 0.25rem; font-size: 0.84rem; font-weight: 600; }
    .ot-form-row select { padding: 0.5rem 0.7rem; border: 1px solid var(--ot-border-light); border-radius: 8px; background: var(--ot-surface-white); color: var(--ot-ink-primary); }
    .ot-mt { margin-top: 1.25rem; }
    .ot-banner { background: var(--ot-status-ok-bg); color: var(--ot-status-ok-fg); padding: 0.75rem 1rem; border-radius: 10px; margin: 0.75rem 0; }
    .ot-error { background: var(--ot-status-bad-bg); color: var(--ot-status-bad-fg); padding: 0.75rem 1rem; border-radius: 10px; margin: 0.75rem 0; }
  `],
})
export class ReportsPageComponent implements OnInit {
  private readonly facade = inject(WorkspaceFacade);
  private readonly api = inject(OpsTrailApiService);
  private readonly fb = inject(FormBuilder);
  protected readonly String = String;

  protected readonly reports = signal<Record<string, unknown>[]>([]);
  protected readonly busy = signal(false);
  protected readonly feedback = signal<string | null>(null);
  protected readonly errorMsg = signal<string | null>(null);

  protected readonly completedRuns = computed(() => {
    const runs = (this.facade.overview()?.['runs'] as Record<string, unknown>[] | undefined) ?? [];
    return runs.filter((r) => r['status'] === 'succeeded' || r['status'] === 'succeeded_with_warnings');
  });

  protected readonly exportForm = this.fb.nonNullable.group({
    runId: ['', Validators.required],
    exportType: ['analysis_pdf', Validators.required],
  });

  constructor() {
    effect(() => {
      const ws = this.facade.activeWorkspace();
      if (ws) void this.loadReports(ws.id);
    });
  }

  async ngOnInit(): Promise<void> {
    await this.facade.refreshOverview();
    const ws = this.facade.activeWorkspace();
    if (ws) await this.loadReports(ws.id);
  }

  protected meta(rep: Record<string, unknown>): Record<string, unknown> {
    return (rep['metadata'] as Record<string, unknown> | undefined) ?? {};
  }

  private async loadReports(wsId: string): Promise<void> {
    const rows = await firstValueFrom(this.api.listReports(wsId));
    this.reports.set(rows);
  }

  protected async generate(): Promise<void> {
    if (this.exportForm.invalid) return;
    this.busy.set(true);
    this.errorMsg.set(null);
    try {
      const v = this.exportForm.getRawValue();
      const created = await firstValueFrom(
        this.api.createReport({ run_id: v.runId, export_type: v.exportType }, `exp-${v.runId}-${v.exportType}-${Date.now()}`)
      );
      this.feedback.set(`Generated ${created.export_type} (${created.status}).`);
      const ws = this.facade.activeWorkspace();
      if (ws) await this.loadReports(ws.id);
    } catch (err: unknown) {
      this.errorMsg.set((err as { message?: string })?.message ?? 'Export generation failed.');
    } finally {
      this.busy.set(false);
    }
  }

  protected async download(url: string, filename: string): Promise<void> {
    const blob = await firstValueFrom(this.api.downloadReportBlob(url));
    const objUrl = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = objUrl;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(objUrl);
  }
}
