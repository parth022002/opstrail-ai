import { CommonModule } from '@angular/common';
import { Component, OnInit, effect, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { firstValueFrom } from 'rxjs';
import { AiStatusResponse, ApiSchemas, OpsTrailApiService } from '../../api/opstrail-api.service';
import { StatusBadgeComponent } from '../../shared/components/status-badge.component';
import { WorkspaceFacade } from '../../state/workspace.facade';

@Component({
  selector: 'ot-settings-page',
  standalone: true,
  imports: [CommonModule, ReactiveFormsModule, MatButtonModule, StatusBadgeComponent],
  template: `
    <h1>Workspace Settings, Zero-Cost Controls &amp; Audit Trail</h1>

    <section class="ot-card ot-cost-card" data-testid="cost-guard-panel">
      <div class="ot-cost-head">
        <div>
          <h2>Zero-Cost Policy &amp; Local AI Controls</h2>
          <p class="ot-muted ot-xs">
            {{ aiStatus()?.notice ?? 'Local AI is optional. Analytics work without it. No cloud model is used.' }}
          </p>
        </div>
        <ot-status-badge
          [status]="aiStatus()?.available ? 'ready' : 'gated'"
          [customLabel]="aiStatus()?.available ? (aiStatus()?.provider + ' Ready') : (aiStatus()?.ai_enabled ? 'Provider Offline' : 'AI Disabled (Default)')"
        />
      </div>

      @if (aiStatus(); as st) {
        <div class="ot-kv-grid ot-mt">
          <div><span class="ot-muted ot-xs">Cost Mode</span><strong class="ot-mono">{{ st.cost_guard?.['cost_mode'] ?? 'zero_cost' }}</strong></div>
          <div><span class="ot-muted ot-xs">Active Provider</span><strong class="ot-mono">{{ st.provider }}</strong></div>
          <div><span class="ot-muted ot-xs">Cloud LLM Policy</span><strong class="ot-mono">{{ st.cost_guard?.['allow_cloud_llm'] ? 'BYOK Opt-In (true)' : 'Blocked (false)' }}</strong></div>
          <div><span class="ot-muted ot-xs">Configured BYOK</span><strong class="ot-mono">{{ byokList(st) }}</strong></div>
          <div><span class="ot-muted ot-xs">Active Model</span><strong class="ot-mono">{{ st.model }}</strong></div>
          <div><span class="ot-muted ot-xs">OTel Exporter</span><strong class="ot-mono">{{ st.cost_guard?.['otel_exporter'] ?? 'file' }}</strong></div>
        </div>
        <p class="ot-muted ot-xs ot-mt">
          {{ st.detail }}
          @if (!st.cost_guard?.['allow_cloud_llm']) {
            &bull; Local setup: <code class="ot-mono">{{ st.install_hint }}</code>
          }
        </p>

        @if ((st.model_catalog ?? []).length > 0) {
          <div class="ot-table-wrap ot-mt" data-testid="settings-model-catalog">
            <table class="ot-table">
              <thead><tr><th>Integrated Engine</th><th>Category</th><th>Provider</th><th>Model ID</th><th>Status</th></tr></thead>
              <tbody>
                @for (item of st.model_catalog ?? []; track item['id']) {
                  <tr>
                    <td><strong>{{ item['name'] }}</strong></td>
                    <td class="ot-mono ot-xs">{{ item['category'] }}</td>
                    <td class="ot-mono ot-xs">{{ item['provider'] }}</td>
                    <td class="ot-mono ot-xs">{{ item['model'] }}</td>
                    <td><ot-status-badge [status]="item['enabled'] ? 'ready' : 'gated'" [customLabel]="asText(item['status'])" /></td>
                  </tr>
                }
              </tbody>
            </table>
          </div>
        }
      }
    </section>

    <div class="ot-grid-2">
      <section class="ot-card">
        <h2>Workspace Members ({{ members().length }})</h2>
        <form [formGroup]="memberForm" (ngSubmit)="addMember()" class="ot-form-row">
          <input type="text" formControlName="user_id" placeholder="User ID" />
          <select formControlName="role">
            <option value="analyst">analyst</option>
            <option value="operations_manager">operations_manager</option>
            <option value="viewer">viewer</option>
            <option value="owner">owner</option>
          </select>
          <button mat-stroked-button type="submit" [disabled]="memberForm.invalid">Add</button>
        </form>
        <div class="ot-table-wrap ot-mt">
          <table class="ot-table">
            <thead><tr><th>User</th><th>Role</th><th>Action</th></tr></thead>
            <tbody>
              @for (m of members(); track m.id) {
                <tr>
                  <td class="ot-mono">{{ m.user_id }}</td>
                  <td><ot-status-badge [status]="m.role" /></td>
                  <td><button mat-button type="button" (click)="removeMember(m.id)">Remove</button></td>
                </tr>
              }
            </tbody>
          </table>
        </div>
      </section>

      <section class="ot-card">
        <h2>Audit Events ({{ auditEvents().length }})</h2>
        <p class="ot-muted ot-xs">Redacted event stream capturing uploads, mappings, run lifecycle, actions, exports, and deletions with correlation IDs.</p>
        <div class="ot-table-wrap ot-mt">
          <table class="ot-table">
            <thead><tr><th>Event</th><th>Actor</th><th>Resource</th><th>Correlation ID</th></tr></thead>
            <tbody>
              @for (ev of auditEvents().slice(0, 30); track ev['id']) {
                <tr>
                  <td class="ot-mono">{{ ev['event_type'] }}</td>
                  <td class="ot-mono">{{ ev['actor_id'] }}</td>
                  <td class="ot-mono">{{ ev['resource_type'] }}</td>
                  <td class="ot-mono ot-xs">{{ meta(ev)['correlation_id'] ?? '—' }}</td>
                </tr>
              }
            </tbody>
          </table>
        </div>
      </section>
    </div>
  `,
  styles: [`
    .ot-grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(360px, 1fr)); gap: 1rem; margin-top: 1rem; }
    .ot-form-row { display: flex; gap: 0.5rem; flex-wrap: wrap; }
    .ot-form-row input, .ot-form-row select { padding: 0.45rem 0.6rem; border: 1px solid var(--ot-border-light); border-radius: 8px; }
    .ot-mt { margin-top: 0.85rem; }
    .ot-xs { font-size: 0.78rem; }
    .ot-muted { color: var(--ot-ink-secondary); }
    .ot-cost-card { margin-top: 1rem; }
    .ot-cost-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 1rem; flex-wrap: wrap; }
    .ot-cost-head h2 { margin: 0 0 0.25rem; font-size: 1.05rem; }
    .ot-kv-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 0.65rem; }
    .ot-kv-grid div { background: var(--ot-surface-subtle); padding: 0.6rem 0.75rem; border-radius: 8px; display: flex; flex-direction: column; gap: 0.15rem; }
  `],
})
export class SettingsPageComponent implements OnInit {
  private readonly facade = inject(WorkspaceFacade);
  private readonly api = inject(OpsTrailApiService);
  private readonly fb = inject(FormBuilder);

  protected readonly members = signal<ApiSchemas['MemberOut'][]>([]);
  protected readonly auditEvents = signal<Record<string, unknown>[]>([]);
  protected readonly aiStatus = signal<(AiStatusResponse & { notice?: string }) | null>(null);

  protected readonly memberForm = this.fb.nonNullable.group({
    user_id: ['', [Validators.required, Validators.minLength(2)]],
    role: ['analyst', Validators.required],
  });

  constructor() {
    effect(() => {
      const ws = this.facade.activeWorkspace();
      if (ws) void this.load(ws.id);
    });
  }

  async ngOnInit(): Promise<void> {
    void this.loadAiStatus();
    const ws = this.facade.activeWorkspace();
    if (ws) await this.load(ws.id);
  }

  protected asText(val: unknown): string {
    return val === null || val === undefined ? '' : String(val);
  }

  protected meta(ev: Record<string, unknown>): Record<string, unknown> {
    return (ev['metadata'] as Record<string, unknown> | undefined) ?? {};
  }

  protected byokList(st: AiStatusResponse): string {
    const list = (st.cost_guard?.['configured_byok_providers'] as string[] | undefined) ?? [];
    return list.length > 0 ? list.join(', ') : 'none (local only)';
  }

  private async loadAiStatus(): Promise<void> {
    try {
      const st = await firstValueFrom(this.api.getAiStatus());
      const notice = (st.cost_guard?.['notice'] as string | undefined) ?? undefined;
      this.aiStatus.set({ ...st, notice });
    } catch {
      this.aiStatus.set(null);
    }
  }

  private async load(wsId: string): Promise<void> {
    const [m, a] = await Promise.all([
      firstValueFrom(this.api.listMembers(wsId)),
      firstValueFrom(this.api.listAuditEvents(wsId)),
    ]);
    this.members.set(m);
    this.auditEvents.set(a);
  }

  protected async addMember(): Promise<void> {
    const ws = this.facade.activeWorkspace();
    if (!ws || this.memberForm.invalid) return;
    await firstValueFrom(this.api.addMember(ws.id, this.memberForm.getRawValue()));
    this.memberForm.patchValue({ user_id: '' });
    await this.load(ws.id);
  }

  protected async removeMember(memberId: string): Promise<void> {
    const ws = this.facade.activeWorkspace();
    if (!ws) return;
    await firstValueFrom(this.api.removeMember(ws.id, memberId));
    await this.load(ws.id);
  }
}
