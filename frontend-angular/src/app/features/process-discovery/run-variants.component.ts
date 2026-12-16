import { CommonModule } from '@angular/common';
import { Component, OnInit, inject, signal } from '@angular/core';
import { ActivatedRoute, RouterModule } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { firstValueFrom } from 'rxjs';
import { OpsTrailApiService } from '../../api/opstrail-api.service';
import { StatusBadgeComponent } from '../../shared/components/status-badge.component';

@Component({
  selector: 'ot-run-variants',
  standalone: true,
  imports: [CommonModule, RouterModule, MatButtonModule, StatusBadgeComponent],
  template: `
    <div class="ot-head">
      <div>
        <a [routerLink]="['/app/analysis', runId(), 'overview']">&larr; Process Map</a>
        <h1>Process Variants &amp; Case Timelines</h1>
      </div>
      <div class="ot-subnav">
        <a mat-stroked-button [routerLink]="['/app/analysis', runId(), 'overview']">Process Map</a>
        <a mat-stroked-button [routerLink]="['/app/analysis', runId(), 'operations']">KPIs</a>
        <a mat-flat-button color="primary" [routerLink]="['/app/analysis', runId(), 'variants']">Variants</a>
        <a mat-stroked-button [routerLink]="['/app/analysis', runId(), 'investigations']">Investigations</a>
      </div>
    </div>

    <div class="ot-split">
      <section class="ot-card">
        <h2>Top Variants ({{ variants().length }})</h2>
        <div class="ot-table-wrap">
          <table class="ot-table">
            <thead>
              <tr><th>ID</th><th>Sequence</th><th>Cases</th><th>Share</th><th>P90 (h)</th><th>Sample Case</th></tr>
            </thead>
            <tbody>
              @for (v of variants(); track v['variant_id']) {
                <tr>
                  <td class="ot-mono">{{ v['variant_id'] }}</td>
                  <td>{{ v['sequence'] }}</td>
                  <td class="ot-mono">{{ v['case_count'] }}</td>
                  <td class="ot-mono">{{ formatPct(v['share']) }}%</td>
                  <td class="ot-mono">{{ v['p90_cycle_hours'] ?? '—' }}</td>
                  <td>
                    @if (firstCaseRef(v); as cref) {
                      <button mat-stroked-button type="button" (click)="inspectCase(cref)">Trace Case</button>
                    }
                  </td>
                </tr>
              }
            </tbody>
          </table>
        </div>
      </section>

      <section class="ot-card">
        <h2>Deterministic Case Timeline</h2>
        @if (!timeline()) {
          <p class="ot-muted">Select "Trace Case" on any variant or case below to inspect ordered events and wait deltas.</p>
        } @else {
          <p class="ot-mono">Case {{ timeline()!['case_id'] }} (ref {{ String(timeline()!['case_ref']).slice(0, 10) }}…)</p>
          <ol class="ot-timeline">
            @for (ev of timelineEvents(); track ev['source_row_index']) {
              <li>
                <div class="ot-tl-head">
                  <strong>{{ ev['activity'] }}</strong>
                  <ot-status-badge status="observed" [customLabel]="'Row #' + ev['source_row_index']" />
                </div>
                <div class="ot-mono ot-xs">{{ ev['timestamp'] }} • +{{ ev['wait_since_prev_hours'] }}h wait</div>
                <div class="ot-xs ot-muted">Queue: {{ ev['queue'] || '—' }} • Priority: {{ ev['priority'] || '—' }} • Resource: {{ ev['resource'] || '—' }}</div>
              </li>
            }
          </ol>
        }
      </section>
    </div>

    <section class="ot-card ot-mt">
      <h2>Case Summaries ({{ cases().length }})</h2>
      <div class="ot-table-wrap">
        <table class="ot-table">
          <thead><tr><th>Masked ID</th><th>Status</th><th>Priority</th><th>Queue</th><th>Cycle (h)</th><th>Handoffs</th><th>Timeline</th></tr></thead>
          <tbody>
            @for (c of cases().slice(0, 60); track c['case_ref']) {
              <tr>
                <td class="ot-mono">{{ c['case_id_masked'] }}</td>
                <td><ot-status-badge [status]="String(c['case_status'])" /></td>
                <td>{{ c['priority'] || '—' }}</td>
                <td>{{ c['primary_queue'] || '—' }}</td>
                <td class="ot-mono">{{ c['cycle_hours'] ?? '—' }}</td>
                <td class="ot-mono">{{ c['handoff_count'] }}</td>
                <td><button mat-button type="button" (click)="inspectCase(String(c['case_ref']))">Inspect</button></td>
              </tr>
            }
          </tbody>
        </table>
      </div>
    </section>
  `,
  styles: [`
    .ot-head { display: flex; justify-content: space-between; align-items: flex-end; gap: 1rem; margin-bottom: 1rem; flex-wrap: wrap; }
    .ot-head h1 { margin: 0.25rem 0 0; }
    .ot-subnav { display: flex; gap: 0.5rem; flex-wrap: wrap; }
    .ot-split { display: grid; grid-template-columns: 1.35fr 1fr; gap: 1rem; align-items: start; }
    @media (max-width: 1000px) { .ot-split { grid-template-columns: 1fr; } }
    .ot-timeline { margin: 0.75rem 0 0; padding-left: 1.2rem; display: flex; flex-direction: column; gap: 0.75rem; }
    .ot-tl-head { display: flex; justify-content: space-between; align-items: center; gap: 0.5rem; }
    .ot-xs { font-size: 0.78rem; }
    .ot-muted { color: var(--ot-ink-secondary); }
    .ot-mt { margin-top: 1.25rem; }
  `],
})
export class RunVariantsComponent implements OnInit {
  private readonly route = inject(ActivatedRoute);
  private readonly api = inject(OpsTrailApiService);
  protected readonly String = String;

  protected readonly runId = signal('');
  protected readonly variants = signal<Record<string, unknown>[]>([]);
  protected readonly cases = signal<Record<string, unknown>[]>([]);
  protected readonly timeline = signal<Record<string, unknown> | null>(null);

  async ngOnInit(): Promise<void> {
    const id = this.route.snapshot.paramMap.get('runId') ?? '';
    this.runId.set(id);
    const res = await firstValueFrom(this.api.getVariants(id, {}, true));
    this.variants.set((res['variants'] as Record<string, unknown>[] | undefined) ?? []);
    this.cases.set((res['cases'] as Record<string, unknown>[] | undefined) ?? []);
  }

  protected formatPct(val: unknown): string {
    return (Number(val ?? 0) * 100).toFixed(1);
  }

  protected firstCaseRef(variant: Record<string, unknown>): string | null {
    const arr = variant['sample_case_refs'] as string[] | undefined;
    return arr && arr.length > 0 ? arr[0] : null;
  }

  protected timelineEvents(): Record<string, unknown>[] {
    return (this.timeline()?.['events'] as Record<string, unknown>[] | undefined) ?? [];
  }

  protected async inspectCase(caseRef: string): Promise<void> {
    const tl = await firstValueFrom(this.api.getCaseTimeline(this.runId(), caseRef));
    this.timeline.set(tl);
  }
}
