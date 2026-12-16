import { CommonModule } from '@angular/common';
import { Component, OnDestroy, OnInit, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { ActivatedRoute, RouterModule } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { Subscription, firstValueFrom, interval, switchMap, takeWhile } from 'rxjs';
import { AnalysisRunDetailOut, OpsTrailApiService } from '../../api/opstrail-api.service';
import { ProcessEdgeDto, ProcessMapComponent, ProcessNodeDto } from '../../shared/components/process-map.component';
import { StatusBadgeComponent } from '../../shared/components/status-badge.component';

@Component({
  selector: 'ot-run-overview',
  standalone: true,
  imports: [CommonModule, ReactiveFormsModule, RouterModule, MatButtonModule, ProcessMapComponent, StatusBadgeComponent],
  template: `
    <div class="ot-head">
      <div>
        <a routerLink="/app/analysis">&larr; All Runs</a>
        <h1>Process Discovery &amp; Flow Map</h1>
      </div>
      <div class="ot-subnav">
        <a mat-flat-button color="primary" [routerLink]="['/app/analysis', runId(), 'overview']">Process Map</a>
        <a mat-stroked-button [routerLink]="['/app/analysis', runId(), 'operations']">KPIs (M01–M17)</a>
        <a mat-stroked-button [routerLink]="['/app/analysis', runId(), 'variants']">Variants &amp; Timelines</a>
        <a mat-stroked-button [routerLink]="['/app/analysis', runId(), 'investigations']">Investigations</a>
        <a mat-stroked-button routerLink="/app/advanced/risk-scenarios" [queryParams]="{ runId: runId() }">AI Copilot &amp; Gates</a>
      </div>
    </div>

    @if (errorMsg()) { <div class="ot-error" role="alert">{{ errorMsg() }}</div> }

    @if (run(); as r) {
      <section class="ot-card ot-manifest">
        <div class="ot-badges">
          <ot-status-badge [status]="r.status" />
          <ot-status-badge [status]="r.is_synthetic ? 'computed' : 'observed'" [customLabel]="r.is_synthetic ? 'Synthetic Demo' : 'Uploaded Data'" />
          <span class="ot-mono ot-xs">Dataset: {{ r.dataset_name ?? r.dataset_version_id }}</span>
          <span class="ot-mono ot-xs">Analytics v{{ r.analytics_version }} • Metric v{{ r.metric_version }} • TZ: {{ r.timezone }}</span>
        </div>
        <div class="ot-stats">
          <div><span class="ot-muted">Cases</span><strong class="ot-mono">{{ summary()['case_count'] ?? 0 }}</strong></div>
          <div><span class="ot-muted">Events</span><strong class="ot-mono">{{ summary()['event_count'] ?? 0 }}</strong></div>
          <div><span class="ot-muted">Activities</span><strong class="ot-mono">{{ summary()['distinct_activities'] ?? 0 }}</strong></div>
          <div><span class="ot-muted">Variants</span><strong class="ot-mono">{{ summary()['distinct_variants'] ?? 0 }}</strong></div>
        </div>
      </section>

      @if (r.status === 'succeeded' || r.status === 'succeeded_with_warnings') {
        <section class="ot-card ot-mt">
          <form [formGroup]="filterForm" (ngSubmit)="loadProcess()" class="ot-filter-bar">
            <label>
              Priority
              <select formControlName="priority">
                <option value="">All</option>
                @for (opt of filterList('priority'); track opt) { <option [value]="opt">{{ opt }}</option> }
              </select>
            </label>
            <label>
              Queue
              <select formControlName="queue">
                <option value="">All</option>
                @for (opt of filterList('queue'); track opt) { <option [value]="opt">{{ opt }}</option> }
              </select>
            </label>
            <label>
              Category
              <select formControlName="category">
                <option value="">All</option>
                @for (opt of filterList('category'); track opt) { <option [value]="opt">{{ opt }}</option> }
              </select>
            </label>
            <button mat-stroked-button type="submit">Apply Filters</button>
          </form>

          <ot-process-map [nodes]="nodes()" [edges]="edges()" />
        </section>
      } @else {
        <section class="ot-card ot-mt">
          <p>Current run stage: <strong>{{ r.stage_label }}</strong> ({{ r.progress_pct }}%)</p>
        </section>
      }
    }
  `,
  styles: [`
    .ot-head { display: flex; justify-content: space-between; align-items: flex-end; gap: 1rem; margin-bottom: 1rem; flex-wrap: wrap; }
    .ot-head h1 { margin: 0.25rem 0 0; }
    .ot-subnav { display: flex; gap: 0.5rem; flex-wrap: wrap; }
    .ot-badges { display: flex; flex-wrap: wrap; gap: 0.6rem; align-items: center; margin-bottom: 0.85rem; }
    .ot-xs { font-size: 0.78rem; color: var(--ot-ink-secondary); }
    .ot-stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 0.75rem; }
    .ot-stats div { background: var(--ot-surface-subtle); padding: 0.7rem; border-radius: 10px; display: flex; flex-direction: column; }
    .ot-muted { color: var(--ot-ink-secondary); font-size: 0.82rem; }
    .ot-mt { margin-top: 1rem; }
    .ot-filter-bar { display: flex; flex-wrap: wrap; gap: 0.75rem; align-items: flex-end; margin-bottom: 1rem; }
    .ot-filter-bar label { display: flex; flex-direction: column; gap: 0.25rem; font-size: 0.8rem; font-weight: 600; }
    .ot-filter-bar select { padding: 0.45rem 0.6rem; border: 1px solid var(--ot-border-light); border-radius: 8px; background: var(--ot-surface-white); color: var(--ot-ink-primary); }
    .ot-error { background: var(--ot-status-bad-bg); color: var(--ot-status-bad-fg); padding: 0.75rem 1rem; border-radius: 10px; margin-bottom: 1rem; }
  `],
})
export class RunOverviewComponent implements OnInit, OnDestroy {
  private readonly route = inject(ActivatedRoute);
  private readonly api = inject(OpsTrailApiService);
  private readonly fb = inject(FormBuilder);

  protected readonly runId = signal('');
  protected readonly run = signal<AnalysisRunDetailOut | null>(null);
  protected readonly processPayload = signal<Record<string, unknown>>({});
  protected readonly nodes = signal<ProcessNodeDto[]>([]);
  protected readonly edges = signal<ProcessEdgeDto[]>([]);
  protected readonly errorMsg = signal<string | null>(null);

  protected readonly filterForm = this.fb.nonNullable.group({
    priority: [''],
    queue: [''],
    category: [''],
  });

  private pollSub?: Subscription;

  async ngOnInit(): Promise<void> {
    const id = this.route.snapshot.paramMap.get('runId') ?? '';
    this.runId.set(id);
    await this.fetchRun();
  }

  ngOnDestroy(): void {
    this.pollSub?.unsubscribe();
  }

  protected summary(): Record<string, unknown> {
    return (this.processPayload()['summary'] as Record<string, unknown> | undefined) ?? this.run()?.summary ?? {};
  }

  protected filterList(key: string): string[] {
    const opts = this.run()?.filter_options ?? {};
    const list = opts[key];
    return Array.isArray(list) ? list.map(String) : [];
  }

  private async fetchRun(): Promise<void> {
    try {
      const detail = await firstValueFrom(this.api.getAnalysisRun(this.runId()));
      this.run.set(detail);
      if (detail.status === 'succeeded' || detail.status === 'succeeded_with_warnings') {
        await this.loadProcess();
      } else if (['queued', 'validating', 'processing'].includes(detail.status)) {
        this.pollSub = interval(1200)
          .pipe(
            switchMap(() => this.api.getAnalysisRun(this.runId())),
            takeWhile((r) => ['queued', 'validating', 'processing'].includes(r.status), true)
          )
          .subscribe(async (r) => {
            this.run.set(r);
            if (r.status === 'succeeded' || r.status === 'succeeded_with_warnings') {
              await this.loadProcess();
            }
          });
      }
    } catch (err: unknown) {
      this.errorMsg.set((err as { message?: string })?.message ?? 'Unable to load analysis run.');
    }
  }

  protected async loadProcess(): Promise<void> {
    try {
      const f = this.filterForm.getRawValue();
      const proc = await firstValueFrom(this.api.getProcessMap(this.runId(), f));
      this.processPayload.set(proc);
      this.nodes.set((proc['nodes'] as ProcessNodeDto[] | undefined) ?? []);
      this.edges.set((proc['edges'] as ProcessEdgeDto[] | undefined) ?? []);
    } catch (err: unknown) {
      this.errorMsg.set((err as { message?: string })?.message ?? 'Unable to load process map.');
    }
  }
}
