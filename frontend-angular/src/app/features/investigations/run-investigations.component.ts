import { CommonModule } from '@angular/common';
import { Component, OnInit, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterModule } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { firstValueFrom } from 'rxjs';
import { OpsTrailApiService } from '../../api/opstrail-api.service';
import { StatusBadgeComponent } from '../../shared/components/status-badge.component';

@Component({
  selector: 'ot-run-investigations',
  standalone: true,
  imports: [CommonModule, ReactiveFormsModule, RouterModule, MatButtonModule, StatusBadgeComponent],
  template: `
    <div class="ot-head">
      <div>
        <a [routerLink]="['/app/analysis', runId(), 'overview']">&larr; Process Map</a>
        <h1>Evidence-Backed Investigations</h1>
      </div>
      <div class="ot-subnav">
        <a mat-stroked-button [routerLink]="['/app/analysis', runId(), 'overview']">Process Map</a>
        <a mat-stroked-button [routerLink]="['/app/analysis', runId(), 'operations']">KPIs</a>
        <a mat-stroked-button [routerLink]="['/app/analysis', runId(), 'variants']">Variants</a>
        <a mat-flat-button color="primary" [routerLink]="['/app/analysis', runId(), 'investigations']">Investigations</a>
      </div>
    </div>

    @if (feedback()) { <div class="ot-banner">{{ feedback() }}</div> }

    <article class="ot-card">
      <h2>Run Custom Cohort Comparison</h2>
      <form [formGroup]="compForm" (ngSubmit)="runCustomComparison()" class="ot-form-row">
        <label>
          Outcome Metric
          <select formControlName="outcome_metric">
            <option value="cycle_time_p90">P90 Case Cycle Time (M06)</option>
            <option value="cycle_time_p50">Median Case Cycle Time (M06)</option>
            <option value="sla_breach_rate">SLA Breach Rate (M14)</option>
            <option value="reopen_rate">Reopen Rate (M13)</option>
            <option value="handoff_count">Handoff Count (M10)</option>
          </select>
        </label>
        <label>
          Segment Dimension
          <select formControlName="dimension">
            <option value="ping_pong">Team Ping-Pong Loop</option>
            <option value="handoff_band">Handoff Band (2+ vs 0-1)</option>
            <option value="primary_queue">Primary Queue</option>
            <option value="priority">Priority</option>
            <option value="category">Category</option>
            <option value="wait_customer">Waiting on Customer</option>
          </select>
        </label>
        <button mat-flat-button color="primary" type="submit">Compare Cohorts</button>
      </form>

      @if (activeResult(); as res) {
        <div class="ot-comp-box">
          <div class="ot-comp-top">
            <strong>{{ res['title'] ?? res['reason'] }}</strong>
            <ot-status-badge [status]="String(res['output_label'] ?? res['status'] ?? 'computed')" />
          </div>
          @if (res['summary']) { <p>{{ res['summary'] }}</p> }
          @if (res['status'] === 'ready') {
            <button mat-stroked-button type="button" (click)="saveFinding(res)">Save Reviewed Finding &amp; Evidence</button>
          }
        </div>
      }
    </article>

    <div class="ot-grid-2 ot-mt">
      <section class="ot-card">
        <h2>Ranked Bottleneck Candidates ({{ candidates().length }})</h2>
        @for (cand of candidates(); track cand['title']) {
          <div class="ot-item">
            <div class="ot-comp-top">
              <strong>{{ cand['title'] }}</strong>
              <ot-status-badge status="computed" customLabel="Computed" />
            </div>
            <p class="ot-xs">{{ cand['summary'] }}</p>
            <button mat-stroked-button type="button" (click)="saveFinding(cand)">Persist Finding</button>
          </div>
        }
      </section>

      <section class="ot-card">
        <h2>Saved Findings ({{ findings().length }})</h2>
        @for (f of findings(); track f['id']) {
          <div class="ot-item">
            <strong>{{ f['title'] }}</strong>
            <p class="ot-xs">{{ f['summary'] }}</p>
            <a mat-stroked-button [routerLink]="['/app/investigations', f['id']]">Inspect Evidence &amp; Create Action</a>
          </div>
        }
      </section>
    </div>
  `,
  styles: [`
    .ot-head { display: flex; justify-content: space-between; align-items: flex-end; gap: 1rem; margin-bottom: 1rem; flex-wrap: wrap; }
    .ot-head h1 { margin: 0.25rem 0 0; }
    .ot-subnav { display: flex; gap: 0.5rem; flex-wrap: wrap; }
    .ot-form-row { display: flex; flex-wrap: wrap; gap: 0.85rem; align-items: flex-end; }
    .ot-form-row label { display: flex; flex-direction: column; gap: 0.25rem; font-size: 0.84rem; font-weight: 600; }
    .ot-form-row select { padding: 0.5rem 0.7rem; border: 1px solid var(--ot-border-light); border-radius: 8px; background: var(--ot-surface-white); color: var(--ot-ink-primary); }
    .ot-comp-box { margin-top: 1rem; padding: 1rem; background: var(--ot-surface-subtle); border-radius: 10px; }
    .ot-comp-top { display: flex; justify-content: space-between; align-items: center; gap: 0.5rem; }
    .ot-grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(340px, 1fr)); gap: 1rem; }
    .ot-mt { margin-top: 1.25rem; }
    .ot-item { padding: 0.85rem 0; border-bottom: 1px solid var(--ot-border-light); }
    .ot-xs { font-size: 0.84rem; color: var(--ot-ink-secondary); }
    .ot-banner { background: var(--ot-status-ok-bg); color: var(--ot-status-ok-fg); padding: 0.75rem 1rem; border-radius: 10px; margin-bottom: 1rem; }
  `],
})
export class RunInvestigationsComponent implements OnInit {
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly api = inject(OpsTrailApiService);
  private readonly fb = inject(FormBuilder);
  protected readonly String = String;

  protected readonly runId = signal('');
  protected readonly candidates = signal<Record<string, unknown>[]>([]);
  protected readonly findings = signal<Record<string, unknown>[]>([]);
  protected readonly activeResult = signal<Record<string, unknown> | null>(null);
  protected readonly feedback = signal<string | null>(null);

  protected readonly compForm = this.fb.nonNullable.group({
    outcome_metric: ['cycle_time_p90'],
    dimension: ['ping_pong'],
  });

  async ngOnInit(): Promise<void> {
    const id = this.route.snapshot.paramMap.get('runId') ?? '';
    this.runId.set(id);
    await this.refresh();
  }

  private async refresh(): Promise<void> {
    const [candResp, saved] = await Promise.all([
      firstValueFrom(this.api.getInvestigationCandidates(this.runId())),
      firstValueFrom(this.api.listRunFindings(this.runId())),
    ]);
    this.candidates.set((candResp['candidates'] as Record<string, unknown>[] | undefined) ?? []);
    this.findings.set(saved);
  }

  protected async runCustomComparison(): Promise<void> {
    const v = this.compForm.getRawValue();
    const res = await firstValueFrom(
      this.api.runInvestigation({
        run_id: this.runId(),
        outcome_metric: v.outcome_metric,
        dimension: v.dimension,
        filters: {},
      })
    );
    this.activeResult.set(res);
  }

  protected async saveFinding(comp: Record<string, unknown>): Promise<void> {
    const created = await firstValueFrom(
      this.api.createFinding(
        {
          run_id: this.runId(),
          title: String(comp['title'] ?? 'Bottleneck finding'),
          summary: String(comp['summary'] ?? ''),
          finding_type: String(comp['finding_type'] ?? 'segment_comparison'),
          metric_id: String(comp['metric_id'] ?? 'M06'),
          target_segment: String(comp['target_segment'] ?? ''),
          reference_segment: String(comp['reference_segment'] ?? ''),
          comparison: (comp['comparison'] as Record<string, unknown>) ?? {},
          evidence: (comp['evidence'] as Record<string, unknown>) ?? {},
          limitations: { items: (comp['limitations'] as unknown[]) ?? [] },
        },
        `finding-${this.runId()}-${String(comp['title'] ?? '').slice(0, 24)}-${Date.now()}`
      )
    );
    this.feedback.set(`Saved evidence-backed finding '${created['title']}'.`);
    await this.refresh();
    await this.router.navigate(['/app/investigations', created['id']]);
  }
}
