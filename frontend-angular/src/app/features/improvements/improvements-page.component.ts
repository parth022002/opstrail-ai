import { CommonModule } from '@angular/common';
import { Component, OnInit, computed, effect, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { firstValueFrom } from 'rxjs';
import { OpsTrailApiService } from '../../api/opstrail-api.service';
import { StatusBadgeComponent } from '../../shared/components/status-badge.component';
import { WorkspaceFacade } from '../../state/workspace.facade';

@Component({
  selector: 'ot-improvements-page',
  standalone: true,
  imports: [CommonModule, ReactiveFormsModule, MatButtonModule, StatusBadgeComponent],
  template: `
    <h1>Improvement Actions &amp; Intervention Reviews</h1>
    <p class="ot-muted">
      Human-approved improvement governance: draft &rarr; reviewed &rarr; approved &rarr; in_progress &rarr; completed &rarr; review_due &rarr; closed (optimistic version lock active).
    </p>

    @if (feedback()) { <div class="ot-banner" role="status">{{ feedback() }}</div> }
    @if (errorMsg()) { <div class="ot-error" role="alert">{{ errorMsg() }}</div> }

    @if (actions().length === 0) {
      <section class="ot-card"><p class="ot-muted">No improvement actions recorded in this workspace yet. Persist a finding first.</p></section>
    }

    <div class="ot-stack">
      @for (act of actions(); track act['id']) {
        <article class="ot-card">
          <div class="ot-top">
            <div>
              <h2>{{ act['title'] }}</h2>
              <span class="ot-xs ot-muted">
                Owner: {{ act['owner_label'] }} • KPI: {{ act['target_kpi'] || act['metric_id'] }} • v{{ act['version'] ?? 1 }}
              </span>
            </div>
            <ot-status-badge [status]="String(act['status'])" />
          </div>
          <p>{{ act['hypothesis'] }}</p>

          <div class="ot-transitions">
            @for (nextSt of nextStatuses(String(act['status'])); track nextSt) {
              <button mat-stroked-button type="button" (click)="transition(act, nextSt)">
                Move to {{ nextSt }}
              </button>
            }
          </div>

          @if (runs().length > 0) {
            <form [formGroup]="reviewForm" (ngSubmit)="recordReview(String(act['id']))" class="ot-review-form">
              <label>
                Compare against Follow-up Run
                <select formControlName="followUpRunId">
                  <option value="">Select completed run…</option>
                  @for (r of completedRuns(); track r['id']) {
                    <option [value]="r['id']">{{ String(r['id']).slice(0, 8) }} ({{ r['case_count'] }} cases)</option>
                  }
                </select>
              </label>
              <button mat-button type="submit">Log Intervention Review</button>
            </form>
          }

          @if (reviewsFor(act).length > 0) {
            <div class="ot-reviews">
              <h3>Before / After Reviews</h3>
              @for (rev of reviewsFor(act); track rev['id']) {
                <div class="ot-rev-item">
                  <ot-status-badge status="computed" customLabel="Observational Comparison" />
                  <span class="ot-mono ot-xs">
                    Baseline: {{ revComp(rev)['baseline_value'] ?? '—' }} &rarr; Follow-up: {{ revComp(rev)['followup_value'] ?? '—' }}
                    {{ revComp(rev)['unit'] ?? '' }}
                  </span>
                  <p class="ot-xs ot-muted">{{ rev['notes'] }}</p>
                </div>
              }
            </div>
          }
        </article>
      }
    </div>
  `,
  styles: [`
    .ot-muted { color: var(--ot-ink-secondary); font-size: 0.9rem; }
    .ot-xs { font-size: 0.8rem; }
    .ot-stack { display: flex; flex-direction: column; gap: 1rem; margin-top: 1rem; }
    .ot-top { display: flex; justify-content: space-between; align-items: flex-start; gap: 0.75rem; flex-wrap: wrap; }
    .ot-top h2 { margin: 0 0 0.25rem; font-size: 1.1rem; }
    .ot-transitions { display: flex; gap: 0.5rem; flex-wrap: wrap; margin: 0.75rem 0; }
    .ot-review-form { display: flex; gap: 0.65rem; flex-wrap: wrap; align-items: flex-end; padding-top: 0.65rem; border-top: 1px solid var(--ot-border-light); }
    .ot-review-form label { display: flex; flex-direction: column; gap: 0.2rem; font-size: 0.8rem; font-weight: 600; }
    .ot-review-form select { padding: 0.4rem 0.6rem; border: 1px solid var(--ot-border-light); border-radius: 8px; background: var(--ot-surface-white); color: var(--ot-ink-primary); }
    .ot-reviews { margin-top: 0.85rem; background: var(--ot-surface-subtle); padding: 0.75rem; border-radius: 10px; }
    .ot-reviews h3 { margin: 0 0 0.4rem; font-size: 0.9rem; }
    .ot-rev-item { display: flex; flex-direction: column; gap: 0.25rem; }
    .ot-banner { background: var(--ot-status-ok-bg); color: var(--ot-status-ok-fg); padding: 0.7rem 1rem; border-radius: 10px; margin: 0.75rem 0; }
    .ot-error { background: var(--ot-status-bad-bg); color: var(--ot-status-bad-fg); padding: 0.7rem 1rem; border-radius: 10px; margin: 0.75rem 0; }
  `],
})
export class ImprovementsPageComponent implements OnInit {
  private readonly facade = inject(WorkspaceFacade);
  private readonly api = inject(OpsTrailApiService);
  private readonly fb = inject(FormBuilder);
  protected readonly String = String;

  protected readonly actions = signal<Record<string, unknown>[]>([]);
  protected readonly feedback = signal<string | null>(null);
  protected readonly errorMsg = signal<string | null>(null);

  protected readonly runs = computed(
    () => (this.facade.overview()?.['runs'] as Record<string, unknown>[] | undefined) ?? []
  );
  protected readonly completedRuns = computed(() =>
    this.runs().filter((r) => r['status'] === 'succeeded' || r['status'] === 'succeeded_with_warnings')
  );

  protected readonly reviewForm = this.fb.nonNullable.group({
    followUpRunId: [''],
  });

  private readonly transitionsMap: Record<string, string[]> = {
    draft: ['reviewed', 'approved', 'cancelled'],
    reviewed: ['approved', 'closed', 'superseded'],
    approved: ['in_progress', 'cancelled'],
    in_progress: ['completed', 'review_due', 'cancelled'],
    completed: ['review_due', 'reviewed', 'closed'],
    review_due: ['reviewed', 'closed'],
    closed: ['reopened'],
    cancelled: ['reopened'],
  };

  constructor() {
    effect(() => {
      const ws = this.facade.activeWorkspace();
      if (ws) {
        void this.loadActions(ws.id);
      }
    });
  }

  async ngOnInit(): Promise<void> {
    const ws = this.facade.activeWorkspace();
    if (ws) await this.loadActions(ws.id);
  }

  protected nextStatuses(current: string): string[] {
    return this.transitionsMap[current] ?? [];
  }

  protected reviewsFor(act: Record<string, unknown>): Record<string, unknown>[] {
    return (act['reviews'] as Record<string, unknown>[] | undefined) ?? [];
  }

  protected revComp(rev: Record<string, unknown>): Record<string, unknown> {
    return (rev['comparison'] as Record<string, unknown> | undefined) ?? {};
  }

  private async loadActions(wsId: string): Promise<void> {
    const rows = await firstValueFrom(this.api.listActions(wsId));
    this.actions.set(rows);
  }

  protected async transition(act: Record<string, unknown>, nextStatus: string): Promise<void> {
    this.errorMsg.set(null);
    this.feedback.set(null);
    const reason = ['cancelled', 'reopened', 'superseded'].includes(nextStatus)
      ? 'Updated through Operations Review governance workflow'
      : undefined;
    try {
      const res = await firstValueFrom(
        this.api.updateAction(
          String(act['id']),
          { status: nextStatus, reason, expected_version: Number(act['version'] ?? 1) },
          Number(act['version'] ?? 1)
        )
      );
      this.feedback.set(`Action moved to '${res['status']}' (v${res['version']}).`);
      const ws = this.facade.activeWorkspace();
      if (ws) await this.loadActions(ws.id);
    } catch (err: unknown) {
      this.errorMsg.set((err as { message?: string })?.message ?? 'Action update failed.');
    }
  }

  protected async recordReview(actionId: string): Promise<void> {
    const runId = this.reviewForm.getRawValue().followUpRunId;
    if (!runId) return;
    await firstValueFrom(
      this.api.createInterventionReview(
        {
          action_id: actionId,
          follow_up_run_id: runId,
          comparison: {},
          limitations: {},
          notes: 'Follow-up comparison logged from Angular Improvement Register.',
        },
        `rev-${actionId}-${runId}-${Date.now()}`
      )
    );
    const ws = this.facade.activeWorkspace();
    if (ws) await this.loadActions(ws.id);
    this.feedback.set('Intervention comparison logged.');
  }
}
