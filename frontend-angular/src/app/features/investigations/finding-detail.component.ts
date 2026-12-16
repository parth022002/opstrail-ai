import { CommonModule } from '@angular/common';
import { Component, OnInit, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { ActivatedRoute, Router, RouterModule } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { firstValueFrom } from 'rxjs';
import { OpsTrailApiService } from '../../api/opstrail-api.service';
import { StatusBadgeComponent } from '../../shared/components/status-badge.component';

@Component({
  selector: 'ot-finding-detail',
  standalone: true,
  imports: [CommonModule, ReactiveFormsModule, RouterModule, MatButtonModule, StatusBadgeComponent],
  template: `
    @if (finding(); as f) {
      <a [routerLink]="['/app/analysis', f['run_id'], 'investigations']">&larr; Back to Investigations</a>
      <h1>{{ f['title'] }}</h1>
      <p>{{ f['summary'] }}</p>

      <div class="ot-grid-2">
        <article class="ot-card">
          <h2>Traceable Case Evidence ({{ cases().length }} samples)</h2>
          <div class="ot-table-wrap">
            <table class="ot-table">
              <thead><tr><th>Case ID</th><th>Queue</th><th>Cycle (h)</th><th>Handoffs</th></tr></thead>
              <tbody>
                @for (c of cases(); track c['case_ref']) {
                  <tr>
                    <td class="ot-mono">{{ c['case_id_masked'] }}</td>
                    <td>{{ c['primary_queue'] || '—' }}</td>
                    <td class="ot-mono">{{ c['cycle_hours'] ?? '—' }}</td>
                    <td class="ot-mono">{{ c['handoff_count'] }}</td>
                  </tr>
                }
              </tbody>
            </table>
          </div>
          @if (limitations().length > 0) {
            <div class="ot-warn-box ot-mt">
              <strong>Analytical Limitations</strong>
              <ul>@for (lim of limitations(); track lim) { <li>{{ lim }}</li> }</ul>
            </div>
          }
        </article>

        <article class="ot-card">
          <div class="ot-top">
            <h2>Create Improvement Action</h2>
            <ot-status-badge status="computed" customLabel="Recommended Action (Human Confirmed)" />
          </div>
          <form [formGroup]="actionForm" (ngSubmit)="createAction()" class="ot-form">
            <label>Title <input type="text" formControlName="title" /></label>
            <label>Hypothesis <textarea rows="3" formControlName="hypothesis"></textarea></label>
            <div class="ot-row-2">
              <label>Owner <input type="text" formControlName="owner_label" /></label>
              <label>Target KPI <input type="text" formControlName="target_kpi" /></label>
            </div>
            <button mat-flat-button color="primary" type="submit" [disabled]="actionForm.invalid || busy()">
              Create Draft Action
            </button>
          </form>
        </article>
      </div>
    }
  `,
  styles: [`
    .ot-grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(340px, 1fr)); gap: 1rem; margin-top: 1rem; }
    .ot-top { display: flex; justify-content: space-between; align-items: center; gap: 0.5rem; flex-wrap: wrap; }
    .ot-form { display: flex; flex-direction: column; gap: 0.75rem; margin-top: 0.75rem; }
    .ot-form label { display: flex; flex-direction: column; gap: 0.25rem; font-size: 0.84rem; font-weight: 600; }
    .ot-form input, .ot-form textarea { padding: 0.5rem 0.65rem; border: 1px solid var(--ot-border-light); border-radius: 8px; font-family: inherit; }
    .ot-row-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 0.75rem; }
    .ot-warn-box { background: var(--ot-status-warn-bg); color: var(--ot-status-warn-fg); padding: 0.8rem 1rem; border-radius: 10px; }
    .ot-mt { margin-top: 1rem; }
  `],
})
export class FindingDetailComponent implements OnInit {
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly api = inject(OpsTrailApiService);
  private readonly fb = inject(FormBuilder);

  protected readonly finding = signal<Record<string, unknown> | null>(null);
  protected readonly busy = signal(false);

  protected readonly actionForm = this.fb.nonNullable.group({
    title: ['', [Validators.required, Validators.minLength(3)]],
    hypothesis: [''],
    owner_label: ['Service Operations Lead', Validators.required],
    target_kpi: ['M06 P90 Case Cycle Time'],
  });

  async ngOnInit(): Promise<void> {
    const id = this.route.snapshot.paramMap.get('id') ?? '';
    const f = await firstValueFrom(this.api.getFinding(id));
    this.finding.set(f);
    this.actionForm.patchValue({
      title: `Mitigate bottleneck: ${f['title'] ?? ''}`.slice(0, 200),
      hypothesis: String(f['summary'] ?? ''),
      target_kpi: `${f['metric_id'] ?? 'M06'} Target`,
    });
  }

  protected cases(): Record<string, unknown>[] {
    const ev = (this.finding()?.['evidence'] as Record<string, unknown> | undefined) ?? {};
    return (ev['cases'] as Record<string, unknown>[] | undefined) ?? [];
  }

  protected limitations(): string[] {
    const lim = (this.finding()?.['limitations'] as Record<string, unknown> | undefined) ?? {};
    return (lim['items'] as string[] | undefined) ?? [];
  }

  protected async createAction(): Promise<void> {
    const f = this.finding();
    if (!f || this.actionForm.invalid) return;
    this.busy.set(true);
    try {
      const v = this.actionForm.getRawValue();
      await firstValueFrom(
        this.api.createAction(
          {
            finding_id: String(f['id']),
            title: v.title,
            hypothesis: v.hypothesis,
            owner_label: v.owner_label,
            team_label: '',
            target_kpi: v.target_kpi,
            metric_id: String(f['metric_id'] ?? 'M06'),
            baseline_value: '',
            target_value: '',
            priority: 'high',
            effort_estimate: 'medium',
            controllability: 'high',
            intervention_note: '',
          },
          `action-${f['id']}-${Date.now()}`
        )
      );
      await this.router.navigate(['/app/improvements']);
    } finally {
      this.busy.set(false);
    }
  }
}
