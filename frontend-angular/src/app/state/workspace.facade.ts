import { Injectable, computed, inject, signal } from '@angular/core';
import { firstValueFrom } from 'rxjs';
import { MeResponse, OpsTrailApiService, SystemGatesResponse, WorkspaceOut } from '../api/opstrail-api.service';

@Injectable({ providedIn: 'root' })
export class WorkspaceFacade {
  private readonly api = inject(OpsTrailApiService);

  readonly workspaces = signal<WorkspaceOut[]>([]);
  readonly activeWorkspaceId = signal<string>(
    typeof localStorage !== 'undefined' ? (localStorage.getItem('opstrail_workspace_id') ?? '') : ''
  );
  readonly me = signal<MeResponse | null>(null);
  readonly systemGates = signal<SystemGatesResponse | null>(null);
  readonly overview = signal<Record<string, unknown> | null>(null);
  readonly loading = signal<boolean>(false);
  readonly errorMessage = signal<string | null>(null);

  readonly activeWorkspace = computed<WorkspaceOut | null>(() => {
    const id = this.activeWorkspaceId();
    return this.workspaces().find((w) => w.id === id) ?? this.workspaces()[0] ?? null;
  });

  readonly currentRole = computed(() => this.activeWorkspace()?.role ?? 'viewer');

  readonly p1AnyEnabled = computed(() => {
    const g = this.systemGates()?.gates;
    if (!g) return false;
    return Boolean(g.delay_risk_prediction || g.scenario_simulation || g.ai_analyst);
  });

  async bootstrap(): Promise<void> {
    this.loading.set(true);
    this.errorMessage.set(null);
    try {
      const gates = await firstValueFrom(this.api.getSystemGates());
      this.systemGates.set(gates);
      let me: MeResponse;
      try {
        me = await firstValueFrom(this.api.getMe());
      } catch {
        // Cloud staging showcase visitor: acquire isolated signed session token automatically
        const sess = await firstValueFrom(this.api.createShowcaseSession());
        if (typeof sessionStorage !== 'undefined' && sess.token) {
          sessionStorage.setItem('opstrail_session_token', sess.token);
        }
        me = await firstValueFrom(this.api.getMe());
      }
      const list = await firstValueFrom(this.api.listWorkspaces());
      this.me.set(me);
      this.workspaces.set(list);
      const current = this.activeWorkspaceId();
      const targetId = list.some((w) => w.id === current) ? current : (list[0]?.id ?? '');
      if (targetId) {
        await this.selectWorkspace(targetId);
      } else {
        this.overview.set(null);
      }
    } catch (err: unknown) {
      const msg = (err as { message?: string })?.message ?? 'Unable to initialize workspace state.';
      this.errorMessage.set(msg);
    } finally {
      this.loading.set(false);
    }
  }

  async selectWorkspace(workspaceId: string): Promise<void> {
    this.activeWorkspaceId.set(workspaceId);
    if (typeof localStorage !== 'undefined') {
      localStorage.setItem('opstrail_workspace_id', workspaceId);
    }
    const ov = await firstValueFrom(this.api.getWorkspaceOverview(workspaceId));
    this.overview.set(ov);
  }

  async refreshOverview(): Promise<void> {
    const wsId = this.activeWorkspace()?.id;
    if (!wsId) return;
    const ov = await firstValueFrom(this.api.getWorkspaceOverview(wsId));
    this.overview.set(ov);
  }

  async switchDemoRole(role: 'owner' | 'analyst' | 'operations_manager' | 'viewer'): Promise<void> {
    await firstValueFrom(this.api.switchDemoRole({ role }));
    await this.bootstrap();
  }

  async createWorkspace(name: string, processType = 'IT Incident Management', retentionDays = 180): Promise<string> {
    const created = await firstValueFrom(
      this.api.createWorkspace({ name, process_type: processType, retention_days: retentionDays })
    );
    await this.bootstrap();
    await this.selectWorkspace(created.id);
    return created.id;
  }

  async seedShowcase(): Promise<Record<string, string>> {
    const res = await firstValueFrom(this.api.seedDemoShowcase());
    await this.bootstrap();
    if (res['workspace_id']) {
      await this.selectWorkspace(res['workspace_id']);
    }
    return res;
  }
}
