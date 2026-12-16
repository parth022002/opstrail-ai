import { CommonModule } from '@angular/common';
import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { ActivatedRoute, RouterModule } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { firstValueFrom } from 'rxjs';
import { OpsTrailApiService } from '../../api/opstrail-api.service';
import { PlotlyChartComponent } from '../../shared/components/plotly-chart.component';
import { StatusBadgeComponent } from '../../shared/components/status-badge.component';

@Component({
  selector: 'ot-run-operations',
  standalone: true,
  imports: [CommonModule, RouterModule, MatButtonModule, PlotlyChartComponent, StatusBadgeComponent],
  template: `
    <div class="ot-head">
      <div>
        <a [routerLink]="['/app/analysis', runId(), 'overview']">&larr; Process Map</a>
        <h1>Operations KPIs (M01–M17)</h1>
      </div>
      <div class="ot-subnav">
        <a mat-stroked-button [routerLink]="['/app/analysis', runId(), 'overview']">Process Map</a>
        <a mat-flat-button color="primary" [routerLink]="['/app/analysis', runId(), 'operations']">KPIs</a>
        <a mat-stroked-button [routerLink]="['/app/analysis', runId(), 'variants']">Variants</a>
        <a mat-stroked-button [routerLink]="['/app/analysis', runId(), 'investigations']">Investigations</a>
      </div>
    </div>

    @if (errorMsg()) { <div class="ot-error" role="alert">{{ errorMsg() }}</div> }

    <div class="ot-kpi-grid">
      @for (m of metrics(); track m['metric_id']) {
        <article class="ot-card ot-kpi-card">
          <div class="ot-kpi-top">
            <span class="ot-mono ot-xs">{{ m['metric_id'] }} • v{{ m['metric_version'] }}</span>
            <ot-status-badge [status]="String(m['output_label'] ?? m['epistemic_type'] ?? m['status'] ?? 'computed')" />
          </div>
          <h3>{{ m['label'] }}</h3>
          <div class="ot-kpi-val ot-mono">
            @if (m['value'] !== null && m['value'] !== undefined) {
              {{ m['value'] }} <span class="ot-unit">{{ m['unit'] }}</span>
            } @else {
              <span class="ot-muted">Unavailable</span>
            }
          </div>
          @if (m['p90'] !== null && m['p90'] !== undefined) {
            <div class="ot-xs">P50: <strong class="ot-mono">{{ m['p50'] }}</strong> • P90: <strong class="ot-mono">{{ m['p90'] }}</strong></div>
          }
          <p class="ot-xs ot-muted">{{ m['population_label'] || m['unavailable_reason'] }}</p>
          <p class="ot-formula">{{ m['formula'] }}</p>
        </article>
      }
    </div>

    <div class="ot-charts-grid ot-mt">
      <article class="ot-card">
        <h2>Weekly Resolved Throughput</h2>
        <ot-plotly-chart
          [traces]="throughputTraces()"
          [layout]="{ xaxis: { title: 'Week' }, yaxis: { title: 'Resolved Cases' } }"
          ariaLabel="Weekly resolved cases throughput bar chart"
          caption="Server-computed resolved cases grouped by completion week."
        />
      </article>
      <article class="ot-card">
        <h2>Open Backlog Ageing Distribution</h2>
        <ot-plotly-chart
          [traces]="backlogTraces()"
          [layout]="{ xaxis: { title: 'Age Band' }, yaxis: { title: 'Open Cases' } }"
          ariaLabel="Open backlog ageing bar chart"
          caption="Open cases tracked separately from completed-case cycle time (M15)."
        />
      </article>
    </div>
  `,
  styles: [`
    .ot-head { display: flex; justify-content: space-between; align-items: flex-end; gap: 1rem; margin-bottom: 1rem; flex-wrap: wrap; }
    .ot-head h1 { margin: 0.25rem 0 0; }
    .ot-subnav { display: flex; gap: 0.5rem; flex-wrap: wrap; }
    .ot-kpi-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 0.9rem; }
    .ot-kpi-card { display: flex; flex-direction: column; gap: 0.45rem; }
    .ot-kpi-top { display: flex; justify-content: space-between; align-items: center; }
    .ot-kpi-card h3 { margin: 0; font-size: 0.98rem; }
    .ot-kpi-val { font-size: 1.55rem; font-weight: 700; color: var(--ot-ink-primary); }
    .ot-unit { font-size: 0.85rem; color: var(--ot-ink-secondary); font-weight: 500; }
    .ot-xs { font-size: 0.78rem; margin: 0; }
    .ot-muted { color: var(--ot-ink-secondary); }
    .ot-formula { font-size: 0.74rem; color: var(--ot-ink-secondary); margin: 0.25rem 0 0; border-top: 1px solid var(--ot-border-light); padding-top: 0.45rem; }
    .ot-charts-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(340px, 1fr)); gap: 1rem; }
    .ot-mt { margin-top: 1.25rem; }
    .ot-error { background: var(--ot-status-bad-bg); color: var(--ot-status-bad-fg); padding: 0.75rem 1rem; border-radius: 10px; margin-bottom: 1rem; }
  `],
})
export class RunOperationsComponent implements OnInit {
  private readonly route = inject(ActivatedRoute);
  private readonly api = inject(OpsTrailApiService);
  protected readonly String = String;

  protected readonly runId = signal('');
  protected readonly payload = signal<Record<string, unknown>>({});
  protected readonly errorMsg = signal<string | null>(null);

  protected readonly metrics = computed(
    () => (this.payload()['metrics'] as Record<string, unknown>[] | undefined) ?? []
  );

  protected readonly throughputTraces = computed(() => {
    const charts = (this.payload()['charts'] as Record<string, unknown> | undefined) ?? {};
    const series = (charts['throughput_series'] as Record<string, unknown>[] | undefined) ?? [];
    return [
      {
        type: 'bar',
        x: series.map((s) => s['week']),
        y: series.map((s) => s['resolved_cases']),
        marker: { color: '#3e9cfb' },
      },
    ];
  });

  protected readonly backlogTraces = computed(() => {
    const charts = (this.payload()['charts'] as Record<string, unknown> | undefined) ?? {};
    const series = (charts['backlog_ageing_series'] as Record<string, unknown>[] | undefined) ?? [];
    return [
      {
        type: 'bar',
        x: series.map((s) => s['band']),
        y: series.map((s) => s['open_cases']),
        marker: { color: '#7b4cf4' },
      },
    ];
  });

  async ngOnInit(): Promise<void> {
    const id = this.route.snapshot.paramMap.get('runId') ?? '';
    this.runId.set(id);
    try {
      const res = await firstValueFrom(this.api.getRunMetrics(id, {}, true));
      this.payload.set(res);
    } catch (err: unknown) {
      this.errorMsg.set((err as { message?: string })?.message ?? 'Unable to load KPIs.');
    }
  }
}
