import { CommonModule } from '@angular/common';
import { Component, OnInit, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { ActivatedRoute, Router, RouterModule } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { firstValueFrom } from 'rxjs';
import { DatasetReadinessOut, MappingInput, OpsTrailApiService } from '../../api/opstrail-api.service';
import { StatusBadgeComponent } from '../../shared/components/status-badge.component';
import { WorkspaceFacade } from '../../state/workspace.facade';

@Component({
  selector: 'ot-dataset-readiness',
  standalone: true,
  imports: [CommonModule, ReactiveFormsModule, RouterModule, MatButtonModule, StatusBadgeComponent],
  template: `
    <div class="ot-head">
      <div>
        <a routerLink="/app">&larr; Workspace Home</a>
        <h1>Dataset Mapping &amp; Readiness</h1>
      </div>
      @if (readiness()) {
        <div class="ot-badges">
          <ot-status-badge [status]="readiness()!.status" />
          <ot-status-badge [status]="readiness()!.storage_zone" [customLabel]="'Zone: ' + readiness()!.storage_zone" />
          @if (readiness()!.mapping_version) {
            <ot-status-badge status="info" [customLabel]="'Mapping v' + readiness()!.mapping_version" />
          }
        </div>
      }
    </div>

    @if (message()) { <div class="ot-banner" role="status">{{ message() }}</div> }
    @if (errorMsg()) { <div class="ot-error" role="alert">{{ errorMsg() }}</div> }

    @if (readiness(); as rd) {
      <section class="ot-card">
        <h2>{{ rd.dataset_name }} <span class="ot-mono ot-xs">(v{{ rd.version_number }}, {{ rd.checksum_sha256.slice(0, 12) }})</span></h2>
        <p class="ot-muted">Detected preset: <strong>{{ preview()?.['preset_detected'] ?? 'custom' }}</strong> • Preview rows: {{ preview()?.['row_count'] ?? '—' }}</p>

        <form [formGroup]="mappingForm" (ngSubmit)="saveAndValidate()" class="ot-map-form">
          <h3>Required Canonical Event Fields</h3>
          <div class="ot-grid-3">
            <label>
              Case ID *
              <select formControlName="case_id">
                <option value="">Select column…</option>
                @for (col of columns(); track col) { <option [value]="col">{{ col }}</option> }
              </select>
            </label>
            <label>
              Activity *
              <select formControlName="activity">
                <option value="">Select column…</option>
                @for (col of columns(); track col) { <option [value]="col">{{ col }}</option> }
              </select>
            </label>
            <label>
              Timestamp *
              <select formControlName="timestamp">
                <option value="">Select column…</option>
                @for (col of columns(); track col) { <option [value]="col">{{ col }}</option> }
              </select>
            </label>
          </div>

          <h3>Optional Service Operations &amp; SLA Semantics</h3>
          <div class="ot-grid-3">
            <label>Queue / Team <select formControlName="queue"><option value="">—</option>@for (c of columns(); track c){<option [value]="c">{{c}}</option>}</select></label>
            <label>Resource (Pseudonymised) <select formControlName="resource"><option value="">—</option>@for (c of columns(); track c){<option [value]="c">{{c}}</option>}</select></label>
            <label>Priority <select formControlName="priority"><option value="">—</option>@for (c of columns(); track c){<option [value]="c">{{c}}</option>}</select></label>
            <label>Category <select formControlName="category"><option value="">—</option>@for (c of columns(); track c){<option [value]="c">{{c}}</option>}</select></label>
            <label>Created At <select formControlName="created_at"><option value="">—</option>@for (c of columns(); track c){<option [value]="c">{{c}}</option>}</select></label>
            <label>Due At (SLA) <select formControlName="due_at"><option value="">—</option>@for (c of columns(); track c){<option [value]="c">{{c}}</option>}</select></label>
            <label>Resolved At <select formControlName="resolved_at"><option value="">—</option>@for (c of columns(); track c){<option [value]="c">{{c}}</option>}</select></label>
            <label>Lifecycle <select formControlName="lifecycle"><option value="">—</option>@for (c of columns(); track c){<option [value]="c">{{c}}</option>}</select></label>
            <label>Timezone <input type="text" formControlName="timezone" /></label>
          </div>

          <div class="ot-checks">
            <label class="ot-check">
              <input type="checkbox" formControlName="confirm_activity_semantics" />
              Confirm the mapped Activity column represents true process transitions.
            </label>
            <label class="ot-check">
              <input type="checkbox" formControlName="confirm_timezone" />
              Confirm timezone basis for deterministic UTC normalization.
            </label>
          </div>

          <div class="ot-actions">
            <button mat-flat-button color="primary" type="submit" [disabled]="mappingForm.invalid || busy()" data-testid="save-mapping-btn">
              Save Mapping &amp; Validate (Promotes to Approved Zone)
            </button>
            <button
              mat-stroked-button
              type="button"
              [disabled]="!canRunAnalysis() || busy()"
              (click)="launchRun()"
              data-testid="launch-run-btn"
            >
              Launch Analysis Run
            </button>
          </div>
        </form>
      </section>

      @if (reportSummary(); as rep) {
        <section class="ot-card ot-mt">
          <h2>Validation &amp; Record Accounting</h2>
          <div class="ot-stat-row">
            <div><span class="ot-muted">Source Rows</span><strong class="ot-mono">{{ rep['source_rows'] ?? 0 }}</strong></div>
            <div><span class="ot-muted">Accepted Rows</span><strong class="ot-mono">{{ rep['accepted_rows'] ?? 0 }}</strong></div>
            <div><span class="ot-muted">Rejected Rows</span><strong class="ot-mono">{{ rep['rejected_rows'] ?? 0 }}</strong></div>
            <div><span class="ot-muted">Cases</span><strong class="ot-mono">{{ rep['case_count'] ?? 0 }}</strong></div>
            <div><span class="ot-muted">Duplicate Candidates</span><strong class="ot-mono">{{ rep['duplicate_candidates'] ?? 0 }}</strong></div>
            @if (rep['quality_score'] !== undefined) {
              <div>
                <span class="ot-muted">Quality Score</span>
                <strong class="ot-mono">{{ rep['quality_score'] }} / 100</strong>
              </div>
            }
            @if (panderaReport(); as pr) {
              <div>
                <span class="ot-muted">Pandera Schema</span>
                <strong class="ot-mono">{{ pr['passed'] ? 'Passed' : pr['issue_count'] + ' issue(s)' }}</strong>
              </div>
            }
          </div>

          @if (rep['quality_score_formula']) {
            <p class="ot-xs ot-muted">Score formula (never masks blocking errors): <code class="ot-mono">{{ rep['quality_score_formula'] }}</code></p>
          }

          @if (panderaIssues().length > 0) {
            <div class="ot-error">
              <strong>Pandera Schema Validation Issues</strong>
              <ul>
                @for (issue of panderaIssues(); track $index) {
                  <li><code class="ot-mono">{{ issue['column'] }}</code> — {{ issue['check'] }} (sample: {{ issue['failure_case'] }})</li>
                }
              </ul>
            </div>
          }

          @if (warnings().length > 0) {
            <div class="ot-warn-box">
              <strong>Caveats &amp; Diagnostics</strong>
              <ul>@for (w of warnings(); track w) { <li>{{ w }}</li> }</ul>
            </div>
          }
          @if (semanticMatrix().length > 0) {
            <h3>Semantic Readiness Matrix</h3>
            <div class="ot-table-wrap">
              <table class="ot-table">
                <thead><tr><th>Capability</th><th>Status</th><th>Reason</th></tr></thead>
                <tbody>
                  @for (row of semanticMatrix(); track row.key) {
                    <tr>
                      <td><strong>{{ row.key }}</strong></td>
                      <td><ot-status-badge [status]="row.ready ? 'ready' : 'unavailable'" [customLabel]="row.ready ? 'Ready' : 'Disabled'" /></td>
                      <td>{{ row.reason }}</td>
                    </tr>
                  }
                </tbody>
              </table>
            </div>
          }
        </section>
      }
    }
  `,
  styles: [`
    .ot-head { display: flex; justify-content: space-between; align-items: flex-end; gap: 1rem; margin-bottom: 1rem; flex-wrap: wrap; }
    .ot-head h1 { margin: 0.25rem 0 0; }
    .ot-badges { display: flex; gap: 0.5rem; flex-wrap: wrap; }
    .ot-muted { color: var(--ot-ink-secondary); font-size: 0.88rem; }
    .ot-xs { font-size: 0.8rem; color: var(--ot-ink-secondary); }
    .ot-map-form { display: flex; flex-direction: column; gap: 1rem; margin-top: 1rem; }
    .ot-grid-3 { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 0.75rem; }
    .ot-map-form label { display: flex; flex-direction: column; gap: 0.25rem; font-size: 0.83rem; font-weight: 600; }
    .ot-map-form select, .ot-map-form input[type="text"] {
      padding: 0.5rem 0.6rem; border: 1px solid var(--ot-border-light); border-radius: 8px; background: var(--ot-surface-white); color: var(--ot-ink-primary);
    }
    .ot-checks { display: flex; flex-direction: column; gap: 0.4rem; }
    .ot-check { flex-direction: row !important; align-items: center; gap: 0.5rem !important; font-weight: 500 !important; }
    .ot-actions { display: flex; gap: 0.75rem; flex-wrap: wrap; }
    .ot-mt { margin-top: 1.25rem; }
    .ot-stat-row { display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap: 0.75rem; margin-bottom: 1rem; }
    .ot-stat-row div { background: var(--ot-surface-subtle); padding: 0.75rem; border-radius: 10px; display: flex; flex-direction: column; gap: 0.2rem; }
    .ot-warn-box { background: var(--ot-status-warn-bg); color: var(--ot-status-warn-fg); padding: 0.85rem 1rem; border-radius: 10px; margin-bottom: 1rem; }
    .ot-banner { background: var(--ot-status-ok-bg); color: var(--ot-status-ok-fg); padding: 0.75rem 1rem; border-radius: 10px; margin-bottom: 1rem; }
    .ot-error { background: var(--ot-status-bad-bg); color: var(--ot-status-bad-fg); padding: 0.75rem 1rem; border-radius: 10px; margin-bottom: 1rem; }
  `],
})
export class DatasetReadinessComponent implements OnInit {
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly api = inject(OpsTrailApiService);
  private readonly facade = inject(WorkspaceFacade);
  private readonly fb = inject(FormBuilder);

  protected readonly datasetId = signal('');
  protected readonly readiness = signal<DatasetReadinessOut | null>(null);
  protected readonly preview = signal<Record<string, unknown> | null>(null);
  protected readonly columns = signal<string[]>([]);
  protected readonly busy = signal(false);
  protected readonly message = signal<string | null>(null);
  protected readonly errorMsg = signal<string | null>(null);

  protected readonly mappingForm = this.fb.nonNullable.group({
    case_id: ['', Validators.required],
    activity: ['', Validators.required],
    timestamp: ['', Validators.required],
    queue: [''],
    resource: [''],
    priority: [''],
    category: [''],
    created_at: [''],
    due_at: [''],
    resolved_at: [''],
    lifecycle: [''],
    timezone: ['UTC', Validators.required],
    confirm_activity_semantics: [true, Validators.requiredTrue],
    confirm_timezone: [true, Validators.requiredTrue],
  });

  async ngOnInit(): Promise<void> {
    const id = this.route.snapshot.paramMap.get('id') ?? '';
    this.datasetId.set(id);
    await this.loadData();
  }

  protected canRunAnalysis(): boolean {
    const st = this.readiness()?.status;
    return st === 'ready' || st === 'ready_with_caveats';
  }

  protected reportSummary(): Record<string, unknown> | null {
    return (this.readiness()?.report as Record<string, unknown> | undefined) ?? null;
  }

  protected warnings(): string[] {
    const rep = this.reportSummary();
    return (rep?.['warnings'] as string[] | undefined) ?? [];
  }

  protected panderaReport(): Record<string, unknown> | null {
    const rep = this.reportSummary();
    return (rep?.['pandera_validation'] as Record<string, unknown> | undefined) ?? null;
  }

  protected panderaIssues(): Array<Record<string, unknown>> {
    const pr = this.panderaReport();
    return (pr?.['issues'] as Array<Record<string, unknown>> | undefined) ?? [];
  }

  protected semanticMatrix(): Array<{ key: string; ready: boolean; reason: string }> {
    const rep = this.reportSummary();
    const matrix = (rep?.['semantic_readiness'] as Record<string, Record<string, unknown>> | undefined) ?? {};
    return Object.entries(matrix).map(([key, val]) => ({
      key: key.replaceAll('_', ' '),
      ready: Boolean(val?.['ready']),
      reason: String(val?.['reason'] ?? ''),
    }));
  }

  private async loadData(): Promise<void> {
    const id = this.datasetId();
    if (!id) return;
    try {
      const [rd, prev] = await Promise.all([
        firstValueFrom(this.api.getDatasetReadiness(id)),
        firstValueFrom(this.api.getDatasetPreview(id)),
      ]);
      this.readiness.set(rd);
      this.preview.set(prev);
      const cols = (prev['columns'] as string[] | undefined) ?? [];
      this.columns.set(cols);

      const current = (rd.mapping ?? prev['suggested_mapping'] ?? {}) as Record<string, string>;
      this.mappingForm.patchValue({
        case_id: current['case_id'] ?? '',
        activity: current['activity'] ?? '',
        timestamp: current['timestamp'] ?? '',
        queue: current['queue'] ?? '',
        resource: current['resource'] ?? '',
        priority: current['priority'] ?? '',
        category: current['category'] ?? '',
        created_at: current['created_at'] ?? '',
        due_at: current['due_at'] ?? '',
        resolved_at: current['resolved_at'] ?? '',
        lifecycle: current['lifecycle'] ?? '',
        timezone: current['timezone'] ?? 'UTC',
      });
    } catch (err: unknown) {
      this.errorMsg.set((err as { message?: string })?.message ?? 'Unable to load dataset readiness.');
    }
  }

  protected async saveAndValidate(): Promise<void> {
    if (this.mappingForm.invalid) return;
    this.busy.set(true);
    this.errorMsg.set(null);
    this.message.set(null);
    try {
      const v = this.mappingForm.getRawValue();
      const payload: MappingInput = {
        case_id: v.case_id,
        activity: v.activity,
        timestamp: v.timestamp,
        queue: v.queue || null,
        resource: v.resource || null,
        priority: v.priority || null,
        category: v.category || null,
        created_at: v.created_at || null,
        due_at: v.due_at || null,
        resolved_at: v.resolved_at || null,
        lifecycle: v.lifecycle || null,
        timezone: v.timezone,
        confirm_activity_semantics: v.confirm_activity_semantics,
        confirm_timezone: v.confirm_timezone,
        activity_aliases: {},
        privacy_exclusions: [],
        expected_version: this.readiness()?.mapping_version ?? null,
      };
      const saved = await firstValueFrom(
        this.api.saveMapping(this.datasetId(), payload, this.readiness()?.mapping_version ?? undefined)
      );
      await this.loadData();
      this.message.set(
        `Validation complete (${saved.status}). Storage zone is now '${saved.storage_zone}' (Mapping v${saved.mapping_version}).`
      );
    } catch (err: unknown) {
      this.errorMsg.set((err as { message?: string })?.message ?? 'Mapping validation failed.');
    } finally {
      this.busy.set(false);
    }
  }

  protected async launchRun(): Promise<void> {
    const rd = this.readiness();
    if (!rd) return;
    this.busy.set(true);
    this.errorMsg.set(null);
    try {
      const res = await firstValueFrom(
        this.api.createAnalysisRun(
          { dataset_version_id: rd.dataset_version_id, filters: {}, metric_version: '1.0.0' },
          `run-${rd.dataset_version_id}-${Date.now()}`
        )
      );
      await this.facade.refreshOverview();
      await this.router.navigate(['/app/analysis', res.run_id, 'overview']);
    } catch (err: unknown) {
      this.errorMsg.set((err as { message?: string })?.message ?? 'Failed to start analysis run.');
    } finally {
      this.busy.set(false);
    }
  }
}
