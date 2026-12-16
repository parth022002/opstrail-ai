import { CommonModule } from '@angular/common';
import { Component, OnInit, computed, effect, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { ActivatedRoute, RouterModule } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { firstValueFrom } from 'rxjs';
import {
  AiAskResponse,
  AiStatusResponse,
  AiThreadOut,
  OpsTrailApiService,
} from '../../api/opstrail-api.service';
import { StatusBadgeComponent } from '../../shared/components/status-badge.component';
import { WorkspaceFacade } from '../../state/workspace.facade';

@Component({
  selector: 'ot-risk-scenarios',
  standalone: true,
  imports: [CommonModule, ReactiveFormsModule, RouterModule, MatButtonModule, StatusBadgeComponent],
  template: `
    <h1>P1 Advanced Capabilities, Local AI &amp; Release Gates</h1>
    <p class="ot-muted">
      Per PDRD v1.0 &amp; Zero-Cost Spec v1.0, Delay-Risk Prediction, Scenario Simulation, and Local AI remain gated until evaluation, safety, and human-approval controls pass.
    </p>

    <div class="ot-notice" role="status" data-testid="local-ai-notice">
      <strong>{{ aiNotice() }}</strong>
    </div>

    <div class="ot-grid-3">
      <article class="ot-card">
        <div class="ot-top">
          <h2>Delay-Risk Prediction</h2>
          <ot-status-badge
            [status]="facade.systemGates()?.gates?.delay_risk_prediction ? 'predicted' : 'gated'"
            [customLabel]="facade.systemGates()?.gates?.delay_risk_prediction ? 'Predicted (Active)' : 'P1 Gated / Off'"
          />
        </div>
        <p class="ot-muted">Point-in-time scikit-learn modeling requiring zero leakage, chronological train/test evaluation, calibration, and explicit SLA semantics.</p>
      </article>

      <article class="ot-card">
        <div class="ot-top">
          <h2>Scenario Simulation</h2>
          <ot-status-badge
            [status]="facade.systemGates()?.gates?.scenario_simulation ? 'simulated' : 'gated'"
            [customLabel]="facade.systemGates()?.gates?.scenario_simulation ? 'Simulated Estimate' : 'P1 Gated / Off'"
          />
        </div>
        <p class="ot-muted">SimPy discrete-event queue modeling requiring explicit assumption disclosure, sensitivity ranges, and labeled simulated estimates.</p>
      </article>

      <article class="ot-card">
        <div class="ot-top">
          <h2>AI Process Analyst (LangGraph)</h2>
          <ot-status-badge
            [status]="aiStatus()?.available ? 'computed' : 'gated'"
            [customLabel]="aiStatus()?.ai_enabled ? (aiStatus()?.available ? (aiStatus()?.provider + ' Ready') : 'Provider Offline') : 'P1 Gated / Off'"
          />
        </div>
        <p class="ot-muted">
          Single controlled LangGraph workflow over allowlisted deterministic tools, using {{ aiStatus()?.provider ?? 'ollama' }} ({{ aiStatus()?.model ?? 'qwen3:4b' }}) with human approval checkpoints.
        </p>
      </article>
    </div>

    <section class="ot-card ot-mt" data-testid="ai-copilot-panel">
      <div class="ot-top">
        <div>
          <h2>Local AI Process Analyst Copilot</h2>
          <p class="ot-muted ot-xs">
            {{ aiStatus()?.detail ?? 'Checking local AI status...' }}
          </p>
        </div>
        @if (!aiStatus()?.ai_enabled) {
          <ot-status-badge status="gated" customLabel="Gated Off (AI_ENABLED=false)" />
        }
      </div>

      @if (!aiStatus()?.ai_enabled) {
        <div class="ot-muted-box ot-mt">
          AI Analyst is currently disabled. All process mining, Pandera quality checks, DuckDB analytics, investigations, and exports remain 100% active.
          To enable local zero-cost AI: install Ollama and run <code class="ot-mono">{{ aiStatus()?.install_hint ?? 'ollama pull qwen3:4b' }}</code>, then set <code class="ot-mono">AI_ENABLED=true</code>.
        </div>
      } @else {
        <form [formGroup]="askForm" (ngSubmit)="submitQuestion()" class="ot-copilot-form ot-mt">
          <div class="ot-form-row">
            <label>
              Completed Analysis Run
              <select formControlName="run_id">
                <option value="">Select completed run...</option>
                @for (r of completedRuns(); track r['id']) {
                  <option [value]="r['id']">{{ shortId(r['id']) }} — {{ r['status'] }} ({{ r['case_count'] ?? 0 }} cases)</option>
                }
              </select>
            </label>
            <label class="ot-grow">
              Question (metrics, variants, bottlenecks, data quality, or draft improvement)
              <input type="text" formControlName="question" placeholder="e.g. Draft an improvement action for ping-pong delays" />
            </label>
          </div>
          <div class="ot-actions">
            <button mat-flat-button color="primary" type="submit" [disabled]="askForm.invalid || busy()">Ask Local Copilot</button>
            <button mat-stroked-button type="button" (click)="usePreset('What is the M06 cycle time?')">Preset: M06 Cycle Time</button>
            <button mat-stroked-button type="button" (click)="usePreset('Show dataset quality profile')">Preset: Quality Profile</button>
            <button mat-stroked-button type="button" (click)="usePreset('Draft an improvement action for ping-pong delays')">Preset: Draft Action</button>
          </div>
        </form>

        @if (errorMsg()) {
          <div class="ot-error ot-mt" role="alert">{{ errorMsg() }}</div>
        }

        @if (latestAnswer(); as ans) {
          <div class="ot-answer-card ot-mt">
            <div class="ot-top">
              <strong>{{ ans.output_label }}</strong>
              <span class="ot-mono ot-xs">{{ ans.provider }} / {{ ans.model_name }}</span>
            </div>
            <p class="ot-mt">{{ ans.answer }}</p>
            @if ((ans.evidence_refs ?? []).length > 0) {
              <p class="ot-xs ot-muted">
                Evidence refs: <span class="ot-mono">{{ (ans.evidence_refs ?? []).join(', ') }}</span>
              </p>
            }
            @if ((ans.limitations ?? []).length > 0) {
              <ul class="ot-xs ot-muted">
                @for (lim of ans.limitations ?? []; track lim) { <li>{{ lim }}</li> }
              </ul>
            }
          </div>
        }

        @if (pendingThreads().length > 0) {
          <div class="ot-mt">
            <h3>Human-in-the-Loop Approval Checkpoints ({{ pendingThreads().length }})</h3>
            @for (th of pendingThreads(); track th.thread_id) {
              <article class="ot-approval-card ot-mt">
                <div class="ot-top">
                  <strong>{{ th.proposed_action?.['title'] ?? 'Proposed Improvement Action' }}</strong>
                  <ot-status-badge status="warn" customLabel="Awaiting Human Approval" />
                </div>
                <p class="ot-xs ot-muted">{{ th.proposed_action?.['hypothesis'] }}</p>
                <p class="ot-xs">
                  KPI: <strong class="ot-mono">{{ th.proposed_action?.['target_kpi'] }}</strong> &bull;
                  Baseline: <strong class="ot-mono">{{ th.proposed_action?.['baseline_value'] }}</strong>
                </p>
                <div class="ot-actions">
                  <button mat-flat-button color="primary" type="button" [disabled]="busy()" (click)="decideThread(th.thread_id, 'approve')">
                    Approve &amp; Save Action
                  </button>
                  <button mat-stroked-button type="button" [disabled]="busy()" (click)="decideThread(th.thread_id, 'reject')">
                    Reject Proposal
                  </button>
                </div>
              </article>
            }
          </div>
        }
      }
    </section>
  `,
  styles: [`
    .ot-muted { color: var(--ot-ink-secondary); font-size: 0.9rem; }
    .ot-xs { font-size: 0.78rem; }
    .ot-mt { margin-top: 1rem; }
    .ot-notice { background: #e8f7fa; border: 1px solid #8bdde9; color: #0b3c49; padding: 0.75rem 1rem; border-radius: 10px; margin-top: 0.75rem; font-size: 0.9rem; }
    .ot-grid-3 { display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 1rem; margin-top: 1rem; }
    .ot-top { display: flex; justify-content: space-between; align-items: center; gap: 0.5rem; flex-wrap: wrap; }
    .ot-top h2 { margin: 0; font-size: 1.05rem; }
    .ot-muted-box { background: var(--ot-surface-subtle); padding: 0.85rem 1rem; border-radius: 10px; font-size: 0.88rem; color: var(--ot-ink-secondary); }
    .ot-copilot-form { display: flex; flex-direction: column; gap: 0.75rem; }
    .ot-form-row { display: flex; gap: 0.75rem; flex-wrap: wrap; }
    .ot-form-row label { display: flex; flex-direction: column; gap: 0.25rem; font-size: 0.82rem; font-weight: 600; }
    .ot-grow { flex: 1; min-width: 260px; }
    .ot-form-row input, .ot-form-row select { padding: 0.5rem 0.65rem; border: 1px solid var(--ot-border-light); border-radius: 8px; }
    .ot-actions { display: flex; gap: 0.5rem; flex-wrap: wrap; }
    .ot-answer-card { background: var(--ot-surface-subtle); padding: 1rem; border-radius: 10px; border: 1px solid var(--ot-border-light); }
    .ot-approval-card { border: 1px solid #f0b429; background: #fffcf0; padding: 1rem; border-radius: 10px; }
    .ot-error { background: var(--ot-status-bad-bg); color: var(--ot-status-bad-fg); padding: 0.75rem 1rem; border-radius: 10px; }
  `],
})
export class RiskScenariosComponent implements OnInit {
  protected readonly facade = inject(WorkspaceFacade);
  private readonly route = inject(ActivatedRoute);
  private readonly api = inject(OpsTrailApiService);
  private readonly fb = inject(FormBuilder);

  protected readonly aiStatus = signal<AiStatusResponse | null>(null);
  protected readonly threads = signal<AiThreadOut[]>([]);
  protected readonly latestAnswer = signal<AiAskResponse | null>(null);
  protected readonly busy = signal(false);
  protected readonly errorMsg = signal<string | null>(null);

  protected readonly completedRuns = computed(() => {
    const runs = (this.facade.overview()?.['runs'] as Array<Record<string, unknown>> | undefined) ?? [];
    return runs.filter((r) => r['status'] === 'succeeded' || r['status'] === 'succeeded_with_warnings');
  });

  protected readonly pendingThreads = computed(() =>
    this.threads().filter((t) => t.status === 'awaiting_approval')
  );

  protected readonly aiNotice = computed(
    () =>
      (this.aiStatus()?.cost_guard?.['notice'] as string | undefined) ??
      'Local AI is optional. Analytics work without it. No cloud model is used.'
  );

  protected readonly askForm = this.fb.nonNullable.group({
    run_id: ['', Validators.required],
    question: ['', [Validators.required, Validators.minLength(3)]],
  });

  constructor() {
    effect(() => {
      const ws = this.facade.activeWorkspace();
      if (ws) void this.loadThreads(ws.id);
    });
  }

  async ngOnInit(): Promise<void> {
    try {
      this.aiStatus.set(await firstValueFrom(this.api.getAiStatus()));
    } catch {
      this.aiStatus.set(null);
    }
    const queryRunId = this.route.snapshot.queryParamMap.get('runId');
    const runs = this.completedRuns();
    if (queryRunId) {
      this.askForm.patchValue({ run_id: queryRunId });
    } else if (runs.length > 0 && !this.askForm.controls.run_id.value) {
      this.askForm.patchValue({ run_id: String(runs[0]['id']) });
    }
    const ws = this.facade.activeWorkspace();
    if (ws) await this.loadThreads(ws.id);
  }

  protected usePreset(question: string): void {
    this.askForm.patchValue({ question });
  }

  protected shortId(id: unknown): string {
    return String(id ?? '').slice(0, 8);
  }

  protected async submitQuestion(): Promise<void> {
    if (this.askForm.invalid) return;
    this.busy.set(true);
    this.errorMsg.set(null);
    try {
      const { run_id, question } = this.askForm.getRawValue();
      const resp = await firstValueFrom(this.api.askAi({ run_id, question, filters: {} }));
      this.latestAnswer.set(resp);
      const ws = this.facade.activeWorkspace();
      if (ws) await this.loadThreads(ws.id);
    } catch (err: unknown) {
      this.errorMsg.set((err as { message?: string })?.message ?? 'AI Copilot request failed.');
    } finally {
      this.busy.set(false);
    }
  }

  protected async decideThread(threadId: string, decision: 'approve' | 'reject'): Promise<void> {
    this.busy.set(true);
    this.errorMsg.set(null);
    try {
      await firstValueFrom(
        this.api.decideAiThread(threadId, {
          decision,
          reason: decision === 'approve' ? 'Approved via Angular Copilot panel' : 'Rejected via Angular Copilot panel',
        })
      );
      const ws = this.facade.activeWorkspace();
      if (ws) await this.loadThreads(ws.id);
    } catch (err: unknown) {
      this.errorMsg.set((err as { message?: string })?.message ?? 'Unable to record approval decision.');
    } finally {
      this.busy.set(false);
    }
  }

  private async loadThreads(wsId: string): Promise<void> {
    try {
      this.threads.set(await firstValueFrom(this.api.listAiThreads(wsId)));
    } catch {
      this.threads.set([]);
    }
  }
}
