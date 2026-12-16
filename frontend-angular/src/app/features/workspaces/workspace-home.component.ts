import { CommonModule } from '@angular/common';
import { Component, computed, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router, RouterModule } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { firstValueFrom } from 'rxjs';
import { OpsTrailApiService } from '../../api/opstrail-api.service';
import { StatusBadgeComponent } from '../../shared/components/status-badge.component';
import { WorkspaceFacade } from '../../state/workspace.facade';

@Component({
  selector: 'ot-workspace-home',
  standalone: true,
  imports: [CommonModule, ReactiveFormsModule, RouterModule, MatButtonModule, StatusBadgeComponent],
  template: `
    <section class="ot-page-head">
      <div>
        <h1>Workspace Overview</h1>
        <p class="ot-muted">
          Upload CSV, TSV, Excel (.xlsx), JSON/JSONL, Parquet, YAML, XML/XES, or .gz event logs through the quarantine security pipeline, map canonical fields, and launch reproducible process runs.
        </p>
      </div>
      <button
        mat-flat-button
        color="primary"
        type="button"
        [disabled]="busy()"
        (click)="loadShowcase()"
        data-testid="seed-showcase-btn"
      >
        Load Synthetic IT Showcase
      </button>
    </section>

    @if (feedback()) {
      <div class="ot-banner" role="status">{{ feedback() }}</div>
    }
    @if (errorText()) {
      <div class="ot-error" role="alert">{{ errorText() }}</div>
    }

    <div class="ot-grid-2">
      <article class="ot-card">
        <h2>Create Workspace</h2>
        <form [formGroup]="wsForm" (ngSubmit)="createWorkspace()" class="ot-form">
          <label>
            Workspace Name
            <input type="text" formControlName="name" placeholder="e.g. EMEA IT Incident Q4" />
          </label>
          <div class="ot-row-2">
            <label>
              Process Type
              <input type="text" formControlName="processType" />
            </label>
            <label>
              Retention (days)
              <input type="number" formControlName="retentionDays" min="7" max="3650" />
            </label>
          </div>
          <button mat-stroked-button type="submit" [disabled]="wsForm.invalid || busy()">Create Workspace</button>
        </form>
      </article>

      <article class="ot-card">
        <h2>Secure Upload (Quarantine Staging)</h2>
        <form [formGroup]="uploadForm" (ngSubmit)="uploadDataset()" class="ot-form">
          <label>
            Event Log File (.csv, .tsv, .xlsx, .xes, .xml, .json, .jsonl, .parquet, .yaml, .log, .gz)
            <input
              type="file"
              accept=".csv,.tsv,.txt,.log,.xlsx,.xes,.xml,.json,.jsonl,.ndjson,.parquet,.yaml,.yml,.gz,.csv.gz,.xes.gz"
              (change)="onFilePicked($event)"
            />
          </label>
          <div class="ot-row-2">
            <label>
              Source Label
              <input type="text" formControlName="sourceLabel" />
            </label>
            <label>
              Period Label
              <input type="text" formControlName="dataPeriodLabel" placeholder="e.g. 2026-Q3" />
            </label>
          </div>
          <label class="ot-checkbox">
            <input type="checkbox" formControlName="isSynthetic" />
            Mark as synthetic / non-production benchmark data
          </label>
          <button
            mat-flat-button
            color="primary"
            type="submit"
            [disabled]="!selectedFile() || !facade.activeWorkspace() || busy()"
            data-testid="upload-dataset-btn"
          >
            Upload to Quarantine
          </button>
        </form>
      </article>
    </div>

    @if (facade.overview()) {
      <section class="ot-card ot-mt">
        <div class="ot-section-head">
          <h2>Datasets ({{ datasets().length }})</h2>
          <span class="ot-muted">Quarantined files promote to approved immutable storage once validation passes.</span>
        </div>
        @if (datasets().length === 0) {
          <p class="ot-muted">No datasets uploaded yet in this workspace.</p>
        } @else {
          <div class="ot-table-wrap">
            <table class="ot-table">
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Format</th>
                  <th>Rows</th>
                  <th>Readiness</th>
                  <th>Origin</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                @for (ds of datasets(); track ds['id']) {
                  <tr>
                    <td><strong>{{ ds['name'] }}</strong><div class="ot-muted ot-xs">{{ ds['source_label'] }}</div></td>
                    <td class="ot-mono">{{ ds['source_format'] }}</td>
                    <td class="ot-mono">{{ ds['row_count'] ?? '—' }}</td>
                    <td><ot-status-badge [status]="String(ds['readiness_status'] ?? ds['status'] ?? 'uploaded')" /></td>
                    <td>
                      <ot-status-badge
                        [status]="ds['is_synthetic'] ? 'computed' : 'observed'"
                        [customLabel]="ds['is_synthetic'] ? 'Synthetic' : 'Uploaded'"
                      />
                    </td>
                    <td>
                      <a mat-stroked-button [routerLink]="['/app/datasets', ds['id'], 'readiness']">
                        Map &amp; Validate
                      </a>
                    </td>
                  </tr>
                }
              </tbody>
            </table>
          </div>
        }
      </section>

      <section class="ot-card ot-mt">
        <div class="ot-section-head">
          <h2>Analysis Runs ({{ runs().length }})</h2>
          <a routerLink="/app/analysis">View all runs</a>
        </div>
        @if (runs().length === 0) {
          <p class="ot-muted">Validate a dataset above to create your first reproducible analysis run.</p>
        } @else {
          <div class="ot-table-wrap">
            <table class="ot-table">
              <thead>
                <tr>
                  <th>Run ID</th>
                  <th>Status</th>
                  <th>Stage</th>
                  <th>Cases</th>
                  <th>Metric Ver</th>
                  <th>Explore</th>
                </tr>
              </thead>
              <tbody>
                @for (run of runs(); track run['id']) {
                  <tr>
                    <td class="ot-mono">{{ String(run['id']).slice(0, 8) }}</td>
                    <td><ot-status-badge [status]="String(run['status'])" /></td>
                    <td>{{ run['stage_label'] }} ({{ run['progress_pct'] }}%)</td>
                    <td class="ot-mono">{{ run['case_count'] ?? '—' }}</td>
                    <td class="ot-mono">v{{ run['metric_version'] }}</td>
                    <td class="ot-links">
                      <a [routerLink]="['/app/analysis', run['id'], 'overview']">Process Map</a>
                      <a [routerLink]="['/app/analysis', run['id'], 'operations']">KPIs</a>
                      <a [routerLink]="['/app/analysis', run['id'], 'variants']">Variants</a>
                      <a [routerLink]="['/app/analysis', run['id'], 'investigations']">Investigate</a>
                    </td>
                  </tr>
                }
              </tbody>
            </table>
          </div>
        }
      </section>
    }
  `,
  styles: [`
    .ot-page-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 1rem; margin-bottom: 1.25rem; }
    .ot-page-head h1 { margin: 0 0 0.25rem; }
    .ot-muted { color: var(--ot-ink-secondary); margin: 0; font-size: 0.9rem; }
    .ot-xs { font-size: 0.78rem; }
    .ot-grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 1rem; }
    .ot-form { display: flex; flex-direction: column; gap: 0.85rem; }
    .ot-form label { display: flex; flex-direction: column; gap: 0.3rem; font-size: 0.85rem; font-weight: 600; }
    .ot-form input[type="text"], .ot-form input[type="number"] {
      padding: 0.55rem 0.7rem; border: 1px solid var(--ot-border-light); border-radius: 8px; font-size: 0.9rem;
    }
    .ot-row-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 0.75rem; }
    .ot-checkbox { flex-direction: row !important; align-items: center; gap: 0.5rem !important; font-weight: 500 !important; }
    .ot-mt { margin-top: 1.25rem; }
    .ot-section-head { display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 0.75rem; gap: 0.75rem; flex-wrap: wrap; }
    .ot-section-head h2 { margin: 0; font-size: 1.15rem; }
    .ot-links { display: flex; flex-wrap: wrap; gap: 0.6rem; font-size: 0.84rem; }
    .ot-banner { background: var(--ot-status-ok-bg); color: var(--ot-status-ok-fg); padding: 0.75rem 1rem; border-radius: 10px; margin-bottom: 1rem; font-weight: 500; }
    .ot-error { background: var(--ot-status-bad-bg); color: var(--ot-status-bad-fg); padding: 0.75rem 1rem; border-radius: 10px; margin-bottom: 1rem; font-weight: 500; }
  `],
})
export class WorkspaceHomeComponent {
  protected readonly facade = inject(WorkspaceFacade);
  private readonly api = inject(OpsTrailApiService);
  private readonly fb = inject(FormBuilder);
  private readonly router = inject(Router);
  protected readonly String = String;

  protected readonly busy = signal(false);
  protected readonly feedback = signal<string | null>(null);
  protected readonly errorText = signal<string | null>(null);
  protected readonly selectedFile = signal<File | null>(null);

  protected readonly wsForm = this.fb.nonNullable.group({
    name: ['', [Validators.required, Validators.minLength(2), Validators.maxLength(120)]],
    processType: ['IT Incident Management', [Validators.required]],
    retentionDays: [180, [Validators.required, Validators.min(7), Validators.max(3650)]],
  });

  protected readonly uploadForm = this.fb.nonNullable.group({
    sourceLabel: ['Uploaded IT event log', [Validators.required]],
    dataPeriodLabel: [''],
    isSynthetic: [false],
  });

  protected readonly datasets = computed(
    () => (this.facade.overview()?.['datasets'] as Record<string, unknown>[] | undefined) ?? []
  );
  protected readonly runs = computed(
    () => (this.facade.overview()?.['runs'] as Record<string, unknown>[] | undefined) ?? []
  );

  protected onFilePicked(ev: Event): void {
    const input = ev.target as HTMLInputElement;
    this.selectedFile.set(input.files?.[0] ?? null);
  }

  protected async loadShowcase(): Promise<void> {
    this.busy.set(true);
    this.errorText.set(null);
    this.feedback.set(null);
    try {
      const res = await this.facade.seedShowcase();
      this.feedback.set(`Loaded synthetic IT Incident showcase (${res['workspace_name'] ?? res['workspace_id']}).`);
    } catch (err: unknown) {
      this.errorText.set((err as { message?: string })?.message ?? 'Showcase seeding failed.');
    } finally {
      this.busy.set(false);
    }
  }

  protected async createWorkspace(): Promise<void> {
    if (this.wsForm.invalid) return;
    this.busy.set(true);
    this.errorText.set(null);
    try {
      const val = this.wsForm.getRawValue();
      await this.facade.createWorkspace(val.name, val.processType, val.retentionDays);
      this.wsForm.patchValue({ name: '' });
      this.feedback.set('Workspace created cleanly.');
    } catch (err: unknown) {
      this.errorText.set((err as { message?: string })?.message ?? 'Workspace creation failed.');
    } finally {
      this.busy.set(false);
    }
  }

  protected async uploadDataset(): Promise<void> {
    const file = this.selectedFile();
    const ws = this.facade.activeWorkspace();
    if (!file || !ws) return;
    this.busy.set(true);
    this.errorText.set(null);
    this.feedback.set(null);
    try {
      const val = this.uploadForm.getRawValue();
      const idempotencyKey = `up-${ws.id}-${file.name}-${file.size}-${Date.now()}`;
      const res = await firstValueFrom(
        this.api.uploadDataset(ws.id, file, {
          sourceLabel: val.sourceLabel,
          dataPeriodLabel: val.dataPeriodLabel,
          isSynthetic: val.isSynthetic,
          idempotencyKey,
        })
      );
      await this.facade.refreshOverview();
      this.feedback.set(
        `Staged '${res.filename}' in ${res.storage_zone} zone (SHA-256 ${res.checksum_sha256.slice(0, 12)}…). Redirecting to mapping & validation.`
      );
      await this.router.navigate(['/app/datasets', res.dataset_id, 'readiness']);
    } catch (err: unknown) {
      this.errorText.set((err as { message?: string })?.message ?? 'Upload failed.');
    } finally {
      this.busy.set(false);
    }
  }
}
