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
  KnowledgeDocOut,
  KnowledgeSearchHit,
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

    <!-- Active Run Selector Bar -->
    @if (completedRuns().length > 0) {
      <section class="ot-card ot-mt" data-testid="phase6-run-selector">
        <div class="ot-top">
          <div>
            <h2>Active Analysis Run Context</h2>
            <p class="ot-muted ot-xs">Select a completed analysis run for Delay-Risk Prediction, SimPy Scenarios, or AI Analyst grounded inspection.</p>
          </div>
          <select class="ot-run-select" [value]="selectedRunId()" (change)="onRunChange($event)">
            @for (r of completedRuns(); track r['id']) {
              <option [value]="r['id']">{{ shortId(r['id']) }} — {{ r['status'] }} ({{ r['case_count'] ?? 0 }} cases)</option>
            }
          </select>
        </div>
      </section>
    }

    <!-- Phase 6: Delay-Risk Prediction Workbench -->
    <section class="ot-card ot-mt" data-testid="prediction-panel">
      <div class="ot-top">
        <div>
          <h2>Delay-Risk Prediction (Chronological &amp; Point-in-Time)</h2>
          <p class="ot-muted ot-xs">
            Evaluates rule baseline, logistic regression, and histogram gradient boosting strictly on pre-checkpoint features with leakage audit.
          </p>
        </div>
        <ot-status-badge
          [status]="facade.systemGates()?.gates?.delay_risk_prediction ? 'predicted' : 'gated'"
          [customLabel]="facade.systemGates()?.gates?.delay_risk_prediction ? 'Predicted Gate Open' : 'P1 Gated / Off'"
        />
      </div>

      @if (!facade.systemGates()?.gates?.delay_risk_prediction) {
        <div class="ot-muted-box ot-mt">
          Delay-Risk Prediction is currently gated off (<code>FEATURE_DELAY_RISK=false</code>). Enable it only after dataset chronological split and SLA/proxy semantics are approved.
        </div>
      } @else {
        <form [formGroup]="predictionForm" (ngSubmit)="trainPrediction()" class="ot-actions ot-mt">
          <label class="ot-inline-label">
            Checkpoint (hours post-creation)
            <select formControlName="checkpoint_hours">
              <option [ngValue]="1">1.0h</option>
              <option [ngValue]="2">2.0h</option>
              <option [ngValue]="4">4.0h</option>
              <option [ngValue]="8">8.0h</option>
            </select>
          </label>
          <button mat-flat-button color="primary" type="submit" [disabled]="!selectedRunId() || predBusy()">
            Train &amp; Evaluate Delay-Risk Model
          </button>
          @if (predictionData()?.['model_id'] && predictionData()?.['status'] !== 'disabled') {
            <button mat-stroked-button type="button" [disabled]="predBusy()" (click)="rollbackPrediction()">
              Rollback / Disable Model
            </button>
          }
        </form>

        @if (predError()) {
          <div class="ot-error ot-mt" role="alert">{{ predError() }}</div>
        }

        @if (predictionData(); as pred) {
          @if (pred['status'] === 'not_trained') {
            <p class="ot-muted ot-mt">No model trained yet for run <code class="ot-mono">{{ shortId(selectedRunId()) }}</code>.</p>
          } @else if (pred['status'] === 'blocked') {
            <div class="ot-muted-box ot-mt">{{ pred['reason'] }}</div>
          } @else {
            @if (asRecord(pred['model_card']); as card) {
              @if (card['is_proxy_target']) {
                <div class="ot-warn-box ot-mt">
                  <strong>Proxy Delay Signal (No SLA Calendar):</strong> {{ card['target_definition'] }}
                </div>
              }
            }

            <div class="ot-metrics-row ot-mt">
              <div class="ot-mini-kpi">
                <span class="ot-xs ot-muted">Status</span>
                <strong>{{ pred['status'] }}</strong>
              </div>
              <div class="ot-mini-kpi">
                <span class="ot-xs ot-muted">Selected Algorithm</span>
                <strong>{{ pred['algorithm'] }}</strong>
              </div>
              <div class="ot-mini-kpi">
                <span class="ot-xs ot-muted">Holdout PR-AUC</span>
                <strong>{{ pred['pr_auc'] }}</strong>
              </div>
              <div class="ot-mini-kpi">
                <span class="ot-xs ot-muted">Leakage Audit</span>
                <strong>{{ pred['leakage_audit_passed'] ? 'PASSED (0 leaks)' : 'BLOCKED' }}</strong>
              </div>
              @if (asRecord(pred['evaluation']); as ev) {
                @if (asRecord(ev['selected_metrics']); as sm) {
                  <div class="ot-mini-kpi">
                    <span class="ot-xs ot-muted">False-Alert Rate (Top 20%)</span>
                    <strong>{{ sm['false_alert_rate_top_20pct'] ?? '-' }}</strong>
                  </div>
                }
                @if (asRecord(ev['drift_summary']); as dr) {
                  <div class="ot-mini-kpi">
                    <span class="ot-xs ot-muted">Holdout Drift Status</span>
                    <strong>
                      {{ (dr['status'] === 'drift_alert' || dr['drift_alert']) ? 'Drift Alert' : 'Stable' }}
                      @if (dr['queue_total_variation_distance'] !== undefined) {
                        (TV {{ dr['queue_total_variation_distance'] }})
                      }
                    </strong>
                  </div>
                }
              }
            </div>

            @if (asRecord(pred['evaluation'])?.['class_imbalance_note']) {
              <p class="ot-xs ot-muted ot-mt">
                {{ asRecord(pred['evaluation'])?.['class_imbalance_note'] }}
              </p>
            }

            @if (asList(pred['queue_scores']).length > 0) {
              <h3 class="ot-mt">Risk Queue Preview (Predicted Signals — Top Cases)</h3>
              <div class="ot-table-wrap">
                <table class="ot-table">
                  <thead>
                    <tr>
                      <th>Case Ref</th>
                      <th>Label</th>
                      <th>Queue</th>
                      <th>Risk Score</th>
                      <th>Driver Signals</th>
                    </tr>
                  </thead>
                  <tbody>
                    @for (q of asList(pred['queue_scores']).slice(0, 8); track q['case_ref'] ?? $index) {
                      <tr>
                        <td class="ot-mono ot-xs">{{ q['case_id_masked'] ?? q['case_ref'] }}</td>
                        <td><ot-status-badge status="predicted" [customLabel]="asText(q['output_label'] || q['risk_band'])" /></td>
                        <td>{{ q['current_queue'] }}</td>
                        <td class="ot-mono">{{ q['risk_score'] }} ({{ q['risk_band'] }})</td>
                        <td class="ot-xs ot-muted">{{ asStringList(q['reason_codes']).join(' | ') }}</td>
                      </tr>
                    }
                  </tbody>
                </table>
              </div>
            }
          }
        }
      }
    </section>

    <!-- Phase 6: What-If SimPy Simulation Workbench -->
    <section class="ot-card ot-mt" data-testid="simulation-panel">
      <div class="ot-top">
        <div>
          <h2>What-If Queue Simulation (SimPy Discrete-Event)</h2>
          <p class="ot-muted ot-xs">
            Estimates queue wait sensitivity over 5 seeded replications using measured arrival/service times. Never treats estimates as guaranteed savings.
          </p>
        </div>
        <ot-status-badge
          [status]="facade.systemGates()?.gates?.scenario_simulation ? 'simulated' : 'gated'"
          [customLabel]="facade.systemGates()?.gates?.scenario_simulation ? 'Simulated Estimate' : 'P1 Gated / Off'"
        />
      </div>

      @if (!facade.systemGates()?.gates?.scenario_simulation) {
        <div class="ot-muted-box ot-mt">
          Scenario Simulation is currently gated off (<code>FEATURE_SCENARIO_SIMULATION=false</code>). Enable it to simulate staffing or ping-pong reduction scenarios.
        </div>
      } @else {
        <form [formGroup]="simForm" (ngSubmit)="runSimulation()" class="ot-copilot-form ot-mt">
          <div class="ot-form-row">
            <label class="ot-grow">
              Scenario Title
              <input type="text" formControlName="title" placeholder="e.g. +1 Resolver & Ping-Pong Reduction" />
            </label>
            <label>
              Baseline Resolvers
              <input type="number" min="1" max="50" formControlName="resolver_capacity_baseline" />
            </label>
            <label>
              Added Resolvers (+Delta)
              <input type="number" min="-5" max="20" formControlName="capacity_delta" />
            </label>
            <label>
              Ping-Pong Reduction (%)
              <input type="number" min="0" max="90" formControlName="ping_pong_reduction_pct" />
            </label>
            <label>
              Arrival Multiplier
              <input type="number" step="0.1" min="0.5" max="3" formControlName="arrival_multiplier" />
            </label>
            <label>
              Service Speedup (%)
              <input type="number" min="0" max="80" formControlName="service_speedup_pct" />
            </label>
          </div>
          <div class="ot-actions">
            <button mat-flat-button color="primary" type="submit" [disabled]="!selectedRunId() || simForm.invalid || simBusy()">
              Run SimPy Queue Simulation
            </button>
          </div>
        </form>

        @if (simError()) {
          <div class="ot-error ot-mt" role="alert">{{ simError() }}</div>
        }

        @for (sim of simulations(); track sim['scenario_id'] ?? $index) {
          @if (asRecord(sim['outputs']); as out) {
            @if (asRecord(out['level2_simpy_baseline']); as baseSim) {
              @if (asRecord(out['level2_simpy_scenario']); as scenSim) {
                <article class="ot-answer-card ot-mt">
                  <div class="ot-top">
                    <strong>{{ sim['title'] }}</strong>
                    <ot-status-badge status="simulated" customLabel="Simulated estimate" />
                  </div>
                  <div class="ot-metrics-row ot-mt">
                    <div class="ot-mini-kpi">
                      <span class="ot-xs ot-muted">Baseline P50 / P90 (h)</span>
                      <strong>{{ baseSim['p50_cycle_hours'] }}h / {{ baseSim['p90_cycle_hours'] }}h</strong>
                    </div>
                    <div class="ot-mini-kpi">
                      <span class="ot-xs ot-muted">Scenario P50 / P90 (h)</span>
                      <strong>{{ scenSim['p50_cycle_hours'] }}h / {{ scenSim['p90_cycle_hours'] }}h</strong>
                    </div>
                    <div class="ot-mini-kpi">
                      <span class="ot-xs ot-muted">Scenario P90 Sensitivity Range</span>
                      <strong>{{ scenSim['p90_sensitivity_min'] }}h – {{ scenSim['p90_sensitivity_max'] }}h</strong>
                    </div>
                    <div class="ot-mini-kpi">
                      <span class="ot-xs ot-muted">Estimated P90 Cycle Delta</span>
                      <strong>{{ out['delta_p90_hours'] }}h (P50: {{ out['delta_p50_hours'] }}h)</strong>
                    </div>
                  </div>
                  <p class="ot-xs ot-muted ot-mt">
                    Assumptions: {{ asStringList(sim['assumptions']).join(' | ') }}
                  </p>
                </article>
              }
            }
          }
        }
      }
    </section>

    <!-- Local AI Process Analyst Copilot -->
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
            <label>
              AI Model Engine
              <select formControlName="preferred_provider" data-testid="copilot-provider-select">
                <option value="auto">Auto Failover ({{ aiStatus()?.provider ?? 'default' }})</option>
                @for (opt of providerOptions(); track opt.id) {
                  <option [value]="opt.id">{{ opt.label }}</option>
                }
              </select>
            </label>
            <label class="ot-grow">
              Question (metrics, variants, bottlenecks, data quality, SOP runbooks, or draft improvement)
              <input type="text" formControlName="question" placeholder="e.g. Draft an improvement action for ping-pong delays" />
            </label>
          </div>
          <div class="ot-actions">
            <button mat-flat-button color="primary" type="submit" [disabled]="askForm.invalid || busy()">Ask Local Copilot</button>
            <button mat-stroked-button type="button" (click)="usePreset('What is the M06 cycle time?')">Preset: M06 Cycle Time</button>
            <button mat-stroked-button type="button" (click)="usePreset('Show dataset quality profile')">Preset: Quality Profile</button>
            <button mat-stroked-button type="button" (click)="usePreset('What does our ping-pong runbook say?')">Preset: Query SOP Runbook</button>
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

    <!-- Phase 6: Zero-Cost Approved Knowledge & SOP Library -->
    <section class="ot-card ot-mt" data-testid="knowledge-panel">
      <div class="ot-top">
        <div>
          <h2>Approved SOP &amp; Runbook Library (Zero-Cost Local Search)</h2>
          <p class="ot-muted ot-xs">
            Workspace-scoped operational runbooks using local PostgreSQL/keyword retrieval (no external embedding API). Only explicitly approved SOPs appear in Copilot search.
          </p>
        </div>
        <ot-status-badge status="good" [customLabel]="knowledgeDocs().length + ' Docs'" />
      </div>

      <form [formGroup]="docForm" (ngSubmit)="createDoc()" class="ot-copilot-form ot-mt">
        <div class="ot-form-row">
          <label>
            Runbook Title
            <input type="text" formControlName="title" placeholder="e.g. Network Escalation Gate Runbook" />
          </label>
          <label>
            Section Label
            <input type="text" formControlName="section_label" placeholder="e.g. Section 4.1 Triage" />
          </label>
          <label class="ot-grow">
            SOP Content (PII automatically redacted)
            <input type="text" formControlName="content_text" placeholder="Require diagnostic log capture before reassigning to Network Team." />
          </label>
        </div>
        <div class="ot-actions">
          <button mat-stroked-button color="primary" type="submit" [disabled]="docForm.invalid || kbBusy()">
            Save Draft SOP
          </button>
          <input class="ot-search-input" type="text" [value]="kbQuery()" (input)="onKbQueryChange($event)" placeholder="Search approved SOPs..." />
          <button mat-stroked-button type="button" [disabled]="kbBusy()" (click)="searchDocs()">Search Approved SOPs</button>
        </div>
      </form>

      @if (kbError()) {
        <div class="ot-error ot-mt" role="alert">{{ kbError() }}</div>
      }

      @if (kbHits().length > 0) {
        <div class="ot-mt">
          <h3>Approved Search Citations</h3>
          @for (hit of kbHits(); track hit.doc_id) {
            <div class="ot-answer-card ot-mt">
              <strong class="ot-mono ot-xs">{{ hit.citation }}</strong> — <strong>{{ hit.title }}</strong>
              <p class="ot-xs ot-muted">{{ hit.excerpt }}</p>
            </div>
          }
        </div>
      }

      @if (knowledgeDocs().length > 0) {
        <div class="ot-table-wrap ot-mt">
          <table class="ot-table">
            <thead>
              <tr>
                <th>Title</th>
                <th>Section</th>
                <th>Version</th>
                <th>Status</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              @for (doc of knowledgeDocs(); track doc.id) {
                <tr>
                  <td>{{ doc.title }}</td>
                  <td class="ot-xs ot-muted">{{ doc.section_label }}</td>
                  <td class="ot-mono ot-xs">v{{ doc.doc_version }}</td>
                  <td>
                    <ot-status-badge
                      [status]="doc.status === 'approved' ? 'good' : 'warn'"
                      [customLabel]="doc.status"
                    />
                  </td>
                  <td>
                    @if (doc.status !== 'approved') {
                      <button mat-stroked-button type="button" [disabled]="kbBusy()" (click)="approveDoc(doc.id)">
                        Approve SOP
                      </button>
                    } @else {
                      <span class="ot-xs ot-muted">Indexed for Copilot</span>
                    }
                  </td>
                </tr>
              }
            </tbody>
          </table>
        </div>
      }
    </section>

    <!-- Unified Integrated Models & Engines Matrix -->
    @if (modelCatalog().length > 0) {
      <section class="ot-card ot-mt" data-testid="unified-model-catalog">
        <div class="ot-top">
          <div>
            <h2>Unified Model &amp; Analytics Engine Registry ({{ modelCatalog().length }})</h2>
            <p class="ot-muted ot-xs">All AI synthesis models, Agentic RAG retrieval, predictive scikit-learn estimators, and SimPy queue engines active in this workspace.</p>
          </div>
          <ot-status-badge status="good" customLabel="Single Integrated Stack" />
        </div>
        <div class="ot-table-wrap ot-mt">
          <table class="ot-table">
            <thead>
              <tr>
                <th>Engine</th>
                <th>Category</th>
                <th>Provider</th>
                <th>Model ID</th>
                <th>State</th>
              </tr>
            </thead>
            <tbody>
              @for (item of modelCatalog(); track item['id']) {
                <tr>
                  <td><strong>{{ item['name'] }}</strong></td>
                  <td class="ot-mono ot-xs">{{ item['category'] }}</td>
                  <td class="ot-mono ot-xs">{{ item['provider'] }}</td>
                  <td class="ot-mono ot-xs">{{ item['model'] }}</td>
                  <td>
                    <ot-status-badge
                      [status]="item['enabled'] ? 'ready' : 'gated'"
                      [customLabel]="asText(item['status'])"
                    />
                  </td>
                </tr>
              }
            </tbody>
          </table>
        </div>
      </section>
    }
  `,
  styles: [`
    .ot-muted { color: var(--ot-ink-secondary); font-size: 0.9rem; }
    .ot-xs { font-size: 0.78rem; }
    .ot-mt { margin-top: 1rem; }
    .ot-notice { background: var(--ot-status-info-bg); border: 1px solid var(--ot-border-light); color: var(--ot-status-info-fg); padding: 0.75rem 1rem; border-radius: 10px; margin-top: 0.75rem; font-size: 0.9rem; }
    .ot-warn-box { background: var(--ot-status-warn-bg); border: 1px solid var(--ot-border-light); color: var(--ot-status-warn-fg); padding: 0.75rem 1rem; border-radius: 10px; font-size: 0.85rem; }
    .ot-grid-3 { display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 1rem; margin-top: 1rem; }
    .ot-metrics-row { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 0.75rem; }
    .ot-mini-kpi { background: var(--ot-surface-subtle); border: 1px solid var(--ot-border-light); border-radius: 8px; padding: 0.65rem 0.75rem; display: flex; flex-direction: column; gap: 0.2rem; }
    .ot-top { display: flex; justify-content: space-between; align-items: center; gap: 0.5rem; flex-wrap: wrap; }
    .ot-top h2 { margin: 0; font-size: 1.05rem; }
    .ot-muted-box { background: var(--ot-surface-subtle); padding: 0.85rem 1rem; border-radius: 10px; font-size: 0.88rem; color: var(--ot-ink-secondary); }
    .ot-copilot-form { display: flex; flex-direction: column; gap: 0.75rem; }
    .ot-form-row { display: flex; gap: 0.75rem; flex-wrap: wrap; }
    .ot-form-row label, .ot-inline-label { display: flex; flex-direction: column; gap: 0.25rem; font-size: 0.82rem; font-weight: 600; color: var(--ot-ink-primary); }
    .ot-grow { flex: 1; min-width: 240px; }
    .ot-form-row input, .ot-form-row select, .ot-run-select, .ot-search-input, .ot-inline-label select { padding: 0.5rem 0.65rem; border: 1px solid var(--ot-border-light); border-radius: 8px; background: var(--ot-surface-white); color: var(--ot-ink-primary); }
    .ot-actions { display: flex; gap: 0.5rem; flex-wrap: wrap; align-items: flex-end; }
    .ot-answer-card { background: var(--ot-surface-subtle); color: var(--ot-ink-primary); padding: 1rem; border-radius: 10px; border: 1px solid var(--ot-border-light); }
    .ot-approval-card { border: 1px solid var(--ot-amber-400); background: var(--ot-status-warn-bg); color: var(--ot-status-warn-fg); padding: 1rem; border-radius: 10px; }
    .ot-error { background: var(--ot-status-bad-bg); color: var(--ot-status-bad-fg); padding: 0.75rem 1rem; border-radius: 10px; }
    .ot-table-wrap { overflow-x: auto; }
    .ot-table { width: 100%; border-collapse: collapse; font-size: 0.85rem; }
    .ot-table th, .ot-table td { text-align: left; padding: 0.5rem 0.65rem; border-bottom: 1px solid var(--ot-border-light); }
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

  protected readonly selectedRunId = signal<string>('');
  protected readonly predictionData = signal<Record<string, unknown> | null>(null);
  protected readonly predBusy = signal(false);
  protected readonly predError = signal<string | null>(null);

  protected readonly simulations = signal<Record<string, unknown>[]>([]);
  protected readonly simBusy = signal(false);
  protected readonly simError = signal<string | null>(null);

  protected readonly knowledgeDocs = signal<KnowledgeDocOut[]>([]);
  protected readonly kbHits = signal<KnowledgeSearchHit[]>([]);
  protected readonly kbQuery = signal('ping-pong');
  protected readonly kbBusy = signal(false);
  protected readonly kbError = signal<string | null>(null);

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

  protected readonly modelCatalog = computed(() =>
    ((this.aiStatus()?.model_catalog as Array<Record<string, unknown>> | undefined) ?? [])
  );

  protected readonly providerOptions = computed(() => {
    const st = this.aiStatus();
    const list = st?.available_providers ?? ['deterministic'];
    const models = (st?.cost_guard?.['provider_models'] as Record<string, string> | undefined) ?? {};
    return list.map((p) => ({
      id: p,
      label: models[p] ? `${p} (${models[p]})` : p,
    }));
  });

  protected readonly askForm = this.fb.nonNullable.group({
    run_id: ['', Validators.required],
    preferred_provider: ['auto'],
    question: ['', [Validators.required, Validators.minLength(3)]],
  });

  protected readonly predictionForm = this.fb.nonNullable.group({
    checkpoint_hours: [2, [Validators.required]],
  });

  protected readonly simForm = this.fb.nonNullable.group({
    title: ['+1 Resolver & Ping-Pong Reduction', [Validators.required, Validators.minLength(3)]],
    resolver_capacity_baseline: [4, [Validators.required, Validators.min(1)]],
    capacity_delta: [1, [Validators.required]],
    ping_pong_reduction_pct: [50, [Validators.required, Validators.min(0), Validators.max(90)]],
    arrival_multiplier: [1.0, [Validators.required, Validators.min(0.5), Validators.max(3.0)]],
    service_speedup_pct: [0, [Validators.required, Validators.min(0), Validators.max(80)]],
  });

  protected readonly docForm = this.fb.nonNullable.group({
    title: ['', [Validators.required, Validators.minLength(3)]],
    section_label: ['General Runbook', [Validators.required, Validators.minLength(2)]],
    content_text: ['', [Validators.required, Validators.minLength(10)]],
  });

  constructor() {
    effect(() => {
      const ws = this.facade.activeWorkspace();
      if (ws) {
        void this.loadThreads(ws.id);
        void this.loadKnowledgeDocs(ws.id);
      }
    });
    effect(() => {
      const runs = this.completedRuns();
      if (!this.selectedRunId() && runs.length > 0) {
        const rid = String(runs[0]['id']);
        this.selectedRunId.set(rid);
        this.askForm.patchValue({ run_id: rid });
        void this.loadRunPhase6Data(rid);
      }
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
    const initialRunId = queryRunId || (runs.length > 0 ? String(runs[0]['id']) : '');
    if (initialRunId) {
      this.selectedRunId.set(initialRunId);
      this.askForm.patchValue({ run_id: initialRunId });
      await this.loadRunPhase6Data(initialRunId);
    }
    const ws = this.facade.activeWorkspace();
    if (ws) {
      await Promise.all([this.loadThreads(ws.id), this.loadKnowledgeDocs(ws.id)]);
    }
  }

  protected onRunChange(event: Event): void {
    const rid = (event.target as HTMLSelectElement).value;
    this.selectedRunId.set(rid);
    this.askForm.patchValue({ run_id: rid });
    if (rid) void this.loadRunPhase6Data(rid);
  }

  protected onKbQueryChange(event: Event): void {
    this.kbQuery.set((event.target as HTMLInputElement).value);
  }

  protected usePreset(question: string): void {
    this.askForm.patchValue({ question });
  }

  protected shortId(id: unknown): string {
    return String(id ?? '').slice(0, 8);
  }

  protected asRecord(val: unknown): Record<string, unknown> | null {
    return val && typeof val === 'object' && !Array.isArray(val) ? (val as Record<string, unknown>) : null;
  }

  protected asList(val: unknown): Array<Record<string, unknown>> {
    return Array.isArray(val) ? (val as Array<Record<string, unknown>>) : [];
  }

  protected asStringList(val: unknown): string[] {
    return Array.isArray(val) ? val.map((x) => String(x)) : [];
  }

  protected asText(val: unknown): string {
    return val === null || val === undefined ? '' : String(val);
  }

  protected async trainPrediction(): Promise<void> {
    const rid = this.selectedRunId();
    if (!rid) return;
    this.predBusy.set(true);
    this.predError.set(null);
    try {
      const checkpoint_hours = Number(this.predictionForm.controls.checkpoint_hours.value);
      const res = await firstValueFrom(this.api.trainPrediction({ run_id: rid, checkpoint_hours }));
      this.predictionData.set(res);
    } catch (err: unknown) {
      this.predError.set((err as { error?: { detail?: string }; message?: string })?.error?.detail ?? 'Failed to train delay-risk model.');
    } finally {
      this.predBusy.set(false);
    }
  }

  protected async rollbackPrediction(): Promise<void> {
    const modelId = String(this.predictionData()?.['model_id'] ?? '');
    if (!modelId) return;
    this.predBusy.set(true);
    this.predError.set(null);
    try {
      await firstValueFrom(this.api.rollbackPrediction(modelId));
      const rid = this.selectedRunId();
      if (rid) this.predictionData.set(await firstValueFrom(this.api.getPrediction(rid)));
    } catch (err: unknown) {
      this.predError.set((err as { error?: { detail?: string }; message?: string })?.error?.detail ?? 'Rollback failed.');
    } finally {
      this.predBusy.set(false);
    }
  }

  protected async runSimulation(): Promise<void> {
    const rid = this.selectedRunId();
    if (!rid || this.simForm.invalid) return;
    this.simBusy.set(true);
    this.simError.set(null);
    try {
      const vals = this.simForm.getRawValue();
      await firstValueFrom(
        this.api.runSimulation({
          run_id: rid,
          title: vals.title,
          resolver_capacity_baseline: Number(vals.resolver_capacity_baseline),
          capacity_delta: Number(vals.capacity_delta),
          ping_pong_reduction_pct: Number(vals.ping_pong_reduction_pct),
          arrival_multiplier: Number(vals.arrival_multiplier),
          service_speedup_pct: Number(vals.service_speedup_pct),
        })
      );
      this.simulations.set(await firstValueFrom(this.api.listSimulations(rid)));
    } catch (err: unknown) {
      this.simError.set((err as { error?: { detail?: string }; message?: string })?.error?.detail ?? 'Simulation failed.');
    } finally {
      this.simBusy.set(false);
    }
  }

  protected async createDoc(): Promise<void> {
    const ws = this.facade.activeWorkspace();
    if (!ws || this.docForm.invalid) return;
    this.kbBusy.set(true);
    this.kbError.set(null);
    try {
      const payload = this.docForm.getRawValue();
      await firstValueFrom(this.api.createKnowledgeDoc(ws.id, payload));
      this.docForm.reset({ title: '', section_label: 'General Runbook', content_text: '' });
      await this.loadKnowledgeDocs(ws.id);
    } catch (err: unknown) {
      this.kbError.set((err as { error?: { detail?: string }; message?: string })?.error?.detail ?? 'Failed to save SOP document.');
    } finally {
      this.kbBusy.set(false);
    }
  }

  protected async approveDoc(docId: string): Promise<void> {
    const ws = this.facade.activeWorkspace();
    if (!ws) return;
    this.kbBusy.set(true);
    this.kbError.set(null);
    try {
      await firstValueFrom(this.api.approveKnowledgeDoc(docId));
      await this.loadKnowledgeDocs(ws.id);
    } catch (err: unknown) {
      this.kbError.set((err as { error?: { detail?: string }; message?: string })?.error?.detail ?? 'Approval failed.');
    } finally {
      this.kbBusy.set(false);
    }
  }

  protected async searchDocs(): Promise<void> {
    const ws = this.facade.activeWorkspace();
    const q = this.kbQuery().trim();
    if (!ws || !q) return;
    this.kbBusy.set(true);
    this.kbError.set(null);
    try {
      this.kbHits.set(await firstValueFrom(this.api.searchKnowledgeDocs(ws.id, q)));
    } catch (err: unknown) {
      this.kbError.set((err as { error?: { detail?: string }; message?: string })?.error?.detail ?? 'Search failed.');
    } finally {
      this.kbBusy.set(false);
    }
  }

  protected async submitQuestion(): Promise<void> {
    if (this.askForm.invalid) return;
    this.busy.set(true);
    this.errorMsg.set(null);
    try {
      const { run_id, question, preferred_provider } = this.askForm.getRawValue();
      const resp = await firstValueFrom(
        this.api.askAi({
          run_id,
          question,
          preferred_provider: preferred_provider === 'auto' ? undefined : preferred_provider,
          filters: {},
        })
      );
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

  private async loadRunPhase6Data(runId: string): Promise<void> {
    const gates = this.facade.systemGates()?.gates;
    if (gates?.delay_risk_prediction) {
      try {
        this.predictionData.set(await firstValueFrom(this.api.getPrediction(runId)));
      } catch {
        this.predictionData.set(null);
      }
    }
    if (gates?.scenario_simulation) {
      try {
        this.simulations.set(await firstValueFrom(this.api.listSimulations(runId)));
      } catch {
        this.simulations.set([]);
      }
    }
  }

  private async loadThreads(wsId: string): Promise<void> {
    try {
      this.threads.set(await firstValueFrom(this.api.listAiThreads(wsId)));
    } catch {
      this.threads.set([]);
    }
  }

  private async loadKnowledgeDocs(wsId: string): Promise<void> {
    try {
      this.knowledgeDocs.set(await firstValueFrom(this.api.listKnowledgeDocs(wsId)));
    } catch {
      this.knowledgeDocs.set([]);
    }
  }
}
