import { CommonModule } from '@angular/common';
import { Component, HostListener, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import {
  OpsTrailApiService,
  RagChatResponse,
  RagCitationOut,
  RagRouteAction,
} from '../../api/opstrail-api.service';
import { OpsTrailThemeService } from '../../core/theme/theme.service';
import { WorkspaceFacade } from '../../state/workspace.facade';
import { OpsTrailIconComponent } from './ot-icon.component';

interface ChatTurn {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  meta?: {
    provider: string;
    model_name: string;
    retrieval_passes: number;
    rewritten_query?: string | null;
    citations: RagCitationOut[];
    suggested_routes: RagRouteAction[];
    retrieval_trace: string[];
    limitations: string[];
  };
}

@Component({
  selector: 'ot-project-rag-chatbot',
  standalone: true,
  imports: [CommonModule, ReactiveFormsModule, OpsTrailIconComponent],
  template: `
    <div class="ot-rag-host" [class.ot-rag-light]="themeSvc.theme() === 'light'">
      <button
        type="button"
        class="ot-rag-fab"
        [class.ot-rag-fab-open]="open()"
        data-testid="rag-chatbot-toggle"
        [attr.aria-expanded]="open()"
        aria-controls="opstrail-rag-drawer"
        (click)="toggleOpen()"
      >
        <span class="ot-fab-orb" aria-hidden="true">
          <ot-icon [name]="open() ? 'arrow-right' : 'cpu-spark'" [size]="17" />
        </span>
        <span class="ot-fab-copy">
          <span class="ot-fab-title">{{ open() ? 'Close Guide' : 'AI Guide' }}</span>
          @if (!open()) {
            <span class="ot-fab-tag">Agentic RAG</span>
          }
        </span>
      </button>

      @if (open()) {
        <section
          id="opstrail-rag-drawer"
          class="ot-rag-drawer"
          role="dialog"
          aria-label="OpsTrail Agentic RAG Project Assistant"
          data-testid="rag-chatbot-panel"
        >
          <header class="ot-rag-head">
            <div class="ot-head-brand">
              <span class="ot-head-emblem" aria-hidden="true">
                <ot-icon name="cpu-spark" [size]="18" />
              </span>
              <div>
                <strong>OpsTrail Agentic RAG Guide</strong>
                <p class="ot-rag-sub">
                  LangGraph + LangChain-Core • Docs, M01–M17 &amp; SOPs
                </p>
              </div>
            </div>
            <div class="ot-head-tools">
              <select
                class="ot-model-select"
                aria-label="Preferred AI guide model"
                data-testid="rag-provider-select"
                [value]="selectedProvider()"
                (change)="onProviderChange($event)"
              >
                <option value="auto">Auto</option>
                @for (opt of providerOptions(); track opt.id) {
                  <option [value]="opt.id">{{ opt.label }}</option>
                }
              </select>
              <button type="button" class="ot-rag-close" aria-label="Close guide" (click)="open.set(false)">
                ✕
              </button>
            </div>
          </header>

          <div class="ot-rag-body" data-testid="rag-chatbot-messages">
            @if (turns().length === 0) {
              <div class="ot-rag-welcome">
                <p>
                  Ask anything about <strong>OpsTrail AI</strong> — supported upload formats,
                  how to run process discovery, M01–M17 KPI formulas, or Delay-Risk &amp; SimPy governance.
                </p>
                <div class="ot-rag-chips">
                  <button type="button" class="ot-chip" (click)="askQuick('What is OpsTrail AI and how does it work?')">
                    <span>What is OpsTrail AI?</span>
                    <ot-icon name="arrow-right" [size]="12" />
                  </button>
                  <button type="button" class="ot-chip" (click)="askQuick('How do I upload a CSV and map columns step by step?')">
                    <span>How to upload data?</span>
                    <ot-icon name="arrow-right" [size]="12" />
                  </button>
                  <button type="button" class="ot-chip" (click)="askQuick('Explain M11 ping-pong and M06 cycle time')">
                    <span>Explain M11 &amp; M06</span>
                    <ot-icon name="arrow-right" [size]="12" />
                  </button>
                  <button type="button" class="ot-chip" (click)="askQuick('How do LangGraph, Ollama, and Cost Guard work?')">
                    <span>LangGraph &amp; Cost Guard</span>
                    <ot-icon name="arrow-right" [size]="12" />
                  </button>
                </div>
              </div>
            }

            @for (turn of turns(); track turn.id) {
              <article [class]="turn.role === 'user' ? 'ot-msg ot-msg-user' : 'ot-msg ot-msg-bot'">
                <div class="ot-msg-text">{{ turn.content }}</div>

                @if (turn.meta; as m) {
                  <div class="ot-msg-meta">
                    <span class="ot-badge-mono">
                      {{ m.provider }} • {{ m.model_name }} • Pass {{ m.retrieval_passes }}
                      @if (m.rewritten_query) { (rewritten) }
                    </span>
                  </div>

                  @if (m.suggested_routes.length > 0) {
                    <div class="ot-msg-routes">
                      @for (act of m.suggested_routes; track act.route) {
                        <button type="button" class="ot-route-btn" (click)="navigateTo(act.route)">
                          {{ act.label }} &rarr;
                        </button>
                      }
                    </div>
                  }

                  @if (m.citations.length > 0) {
                    <details class="ot-rag-details">
                      <summary>Citations ({{ m.citations.length }})</summary>
                      <ul>
                        @for (c of m.citations; track c.doc_id) {
                          <li>
                            <span class="ot-mono">{{ c.doc_id }}</span> — <strong>{{ c.title }}</strong> ({{ c.section }}, score {{ c.score }})
                          </li>
                        }
                      </ul>
                    </details>
                  }

                  @if (m.retrieval_trace.length > 0) {
                    <details class="ot-rag-details">
                      <summary>Agentic RAG Trace</summary>
                      <ol>
                        @for (step of m.retrieval_trace; track step) {
                          <li>{{ step }}</li>
                        }
                      </ol>
                    </details>
                  }
                }
              </article>
            }

            @if (busy()) {
              <div class="ot-rag-loading">Running LangGraph retrieval &amp; relevance grading...</div>
            }

            @if (errorMsg()) {
              <div class="ot-rag-err" role="alert">{{ errorMsg() }}</div>
            }
          </div>

          <form [formGroup]="chatForm" (ngSubmit)="sendMessage()" class="ot-rag-foot">
            <input
              type="text"
              formControlName="question"
              data-testid="rag-chatbot-input"
              placeholder="Ask how to use OpsTrail AI, KPIs, architecture..."
              aria-label="Ask OpsTrail AI Guide"
            />
            <button
              type="submit"
              class="ot-send-btn"
              data-testid="rag-chatbot-send"
              [disabled]="chatForm.invalid || busy()"
            >
              <span>Ask</span>
              <ot-icon name="arrow-right" [size]="15" />
            </button>
          </form>
        </section>
      }
    </div>
  `,
  styles: [`
    .ot-rag-host {
      --rag-surface: #0B1128;
      --rag-body: #080D20;
      --rag-card: rgba(16, 25, 58, 0.9);
      --rag-ink: #F3F7FF;
      --rag-ink-muted: #A9BCE0;
      --rag-border: rgba(44, 234, 163, 0.28);
      --rag-card-border: rgba(130, 165, 232, 0.22);
      --rag-chip-bg: rgba(44, 234, 163, 0.12);
      --rag-chip-ink: #6AF5C1;
      --rag-mono-bg: rgba(24, 210, 234, 0.14);
      --rag-mono-ink: #8CF1FC;
      --rag-input-bg: #06091B;
      --rag-fab-bg: rgba(10, 16, 40, 0.9);
      --rag-accent: #2CEAA3;
      position: fixed; right: 1.35rem; bottom: 1.35rem; z-index: 1200; font-family: inherit;
    }
    .ot-rag-host.ot-rag-light {
      --rag-surface: #FFFFFF;
      --rag-body: #F4F7FC;
      --rag-card: #FFFFFF;
      --rag-ink: #0A1633;
      --rag-ink-muted: #485C80;
      --rag-border: rgba(5, 138, 110, 0.35);
      --rag-card-border: #D5E0F0;
      --rag-chip-bg: #E6FAF3;
      --rag-chip-ink: #066947;
      --rag-mono-bg: #EAF2FC;
      --rag-mono-ink: #19478A;
      --rag-input-bg: #F6F8FC;
      --rag-fab-bg: rgba(255, 255, 255, 0.95);
      --rag-accent: #058A6E;
    }
    .ot-rag-fab {
      display: inline-flex; align-items: center; gap: 0.65rem;
      background: var(--rag-fab-bg); color: var(--rag-ink);
      border: 1px solid var(--rag-border); border-radius: 999px;
      padding: 0.42rem 0.95rem 0.42rem 0.44rem; font-size: 0.86rem; font-weight: 600; cursor: pointer;
      backdrop-filter: blur(14px); box-shadow: 0 14px 32px rgba(4, 7, 20, 0.3);
      transition: transform 180ms ease, border-color 180ms ease;
    }
    .ot-rag-fab:hover { transform: translateY(-2px); border-color: var(--rag-accent); }
    .ot-fab-orb {
      width: 34px; height: 34px; border-radius: 50%; display: inline-flex; align-items: center; justify-content: center;
      background: linear-gradient(135deg, #2CEAA3, #18D2EA 55%, #9D7BFF); color: #050816;
    }
    .ot-fab-copy { display: inline-flex; align-items: center; gap: 0.48rem; }
    .ot-fab-title { font-family: var(--ot-font-display); font-weight: 700; }
    .ot-fab-tag {
      font-size: 0.68rem; font-weight: 700; padding: 0.14rem 0.48rem; border-radius: 999px;
      background: var(--rag-chip-bg); color: var(--rag-chip-ink); border: 1px solid var(--rag-border);
    }
    .ot-rag-drawer {
      position: fixed; right: 1.35rem; bottom: 4.85rem;
      width: min(440px, calc(100vw - 2rem)); max-height: min(630px, calc(100vh - 6.8rem));
      background: var(--rag-surface); color: var(--rag-ink);
      border: 1px solid var(--rag-border); border-radius: 18px;
      box-shadow: 0 24px 54px rgba(3, 6, 18, 0.42); display: flex; flex-direction: column; overflow: hidden;
    }
    .ot-rag-head {
      background: linear-gradient(125deg, #06091B 0%, #10204C 100%); color: #F3F7FF;
      padding: 0.85rem 0.95rem; display: flex; justify-content: space-between; align-items: center; gap: 0.5rem;
      border-bottom: 1px solid var(--rag-border);
    }
    .ot-head-brand, .ot-head-tools { display: flex; align-items: center; gap: 0.55rem; }
    .ot-head-emblem {
      width: 32px; height: 32px; border-radius: 9px; display: inline-flex; align-items: center; justify-content: center;
      background: rgba(44, 234, 163, 0.16); color: #2CEAA3; border: 1px solid rgba(44, 234, 163, 0.34);
    }
    .ot-rag-sub { margin: 0.1rem 0 0; font-size: 0.7rem; color: #9DEEE1; }
    .ot-model-select {
      background: rgba(255, 255, 255, 0.1); color: #F3F7FF; border: 1px solid rgba(130, 165, 232, 0.32);
      border-radius: 7px; padding: 0.22rem 0.4rem; font-size: 0.72rem; max-width: 112px;
    }
    .ot-model-select option { background: #0B1128; color: #F3F7FF; }
    .ot-rag-close {
      background: rgba(255, 255, 255, 0.08); border: 1px solid rgba(255, 255, 255, 0.14);
      border-radius: 8px; color: #E2ECFF; font-size: 0.85rem; cursor: pointer; padding: 0.25rem 0.5rem;
    }
    .ot-rag-body { flex: 1; overflow-y: auto; padding: 0.95rem; display: flex; flex-direction: column; gap: 0.75rem; background: var(--rag-body); }
    .ot-rag-welcome { background: var(--rag-card); border: 1px solid var(--rag-card-border); border-radius: 12px; padding: 0.9rem; font-size: 0.85rem; line-height: 1.5; }
    .ot-rag-welcome p { margin: 0 0 0.7rem; }
    .ot-rag-chips, .ot-msg-routes { display: flex; flex-wrap: wrap; gap: 0.4rem; margin-top: 0.45rem; }
    .ot-chip, .ot-route-btn {
      display: inline-flex; align-items: center; gap: 0.3rem; cursor: pointer;
      border: 1px solid var(--rag-border); background: var(--rag-chip-bg); color: var(--rag-chip-ink);
      border-radius: 999px; padding: 0.3rem 0.65rem; font-size: 0.74rem; font-weight: 600;
    }
    .ot-msg { border-radius: 12px; padding: 0.72rem 0.88rem; font-size: 0.84rem; line-height: 1.5; }
    .ot-msg-user { background: linear-gradient(120deg, #16306B, #254896); color: #FFFFFF; align-self: flex-end; max-width: 88%; }
    .ot-msg-bot { background: var(--rag-card); color: var(--rag-ink); border: 1px solid var(--rag-card-border); width: 100%; }
    .ot-msg-text { white-space: pre-wrap; word-break: break-word; }
    .ot-msg-meta { margin-top: 0.45rem; }
    .ot-badge-mono { font-family: var(--ot-font-mono); font-size: 0.69rem; background: var(--rag-mono-bg); color: var(--rag-mono-ink); padding: 0.16rem 0.48rem; border-radius: 5px; }
    .ot-rag-details { margin-top: 0.45rem; font-size: 0.75rem; color: var(--rag-ink-muted); }
    .ot-rag-details summary { cursor: pointer; font-weight: 600; color: var(--rag-accent); }
    .ot-rag-details ul, .ot-rag-details ol { margin: 0.3rem 0 0; padding-left: 1.15rem; }
    .ot-mono { font-family: var(--ot-font-mono); }
    .ot-rag-loading { font-size: 0.8rem; color: var(--rag-ink-muted); font-style: italic; }
    .ot-rag-err { background: var(--ot-status-bad-bg); color: var(--ot-status-bad-fg); border-radius: 8px; padding: 0.5rem 0.7rem; font-size: 0.8rem; }
    .ot-rag-foot { display: flex; gap: 0.5rem; padding: 0.75rem; border-top: 1px solid var(--rag-card-border); background: var(--rag-surface); }
    .ot-rag-foot input { flex: 1; min-width: 0; padding: 0.54rem 0.75rem; border: 1px solid var(--rag-card-border); border-radius: 10px; font-size: 0.85rem; color: var(--rag-ink); background: var(--rag-input-bg); }
    .ot-send-btn {
      display: inline-flex; align-items: center; gap: 0.32rem; border: none; border-radius: 10px;
      padding: 0.5rem 0.9rem; font-weight: 700; font-size: 0.84rem; cursor: pointer;
      background: linear-gradient(100deg, #2CEAA3, #18D2EA); color: #050919;
    }
    .ot-send-btn:disabled { opacity: 0.5; cursor: not-allowed; }
  `],
})
export class ProjectRagChatbotComponent {
  private readonly api = inject(OpsTrailApiService);
  private readonly facade = inject(WorkspaceFacade);
  protected readonly themeSvc = inject(OpsTrailThemeService);
  private readonly router = inject(Router);
  private readonly fb = inject(FormBuilder);

  protected readonly open = signal(false);
  protected readonly busy = signal(false);
  protected readonly errorMsg = signal<string | null>(null);
  protected readonly turns = signal<ChatTurn[]>([]);
  protected readonly selectedProvider = signal<string>('auto');
  private readonly threadId = `guide-${Math.random().toString(36).slice(2, 10)}`;

  protected readonly chatForm = this.fb.nonNullable.group({
    question: ['', [Validators.required, Validators.minLength(2)]],
  });

  protected providerOptions(): Array<{ id: string; label: string }> {
    const cg = this.facade.systemGates()?.cost_guard as Record<string, unknown> | undefined;
    const isHybrid = cg?.['cost_mode'] === 'hybrid_byok' && Boolean(cg?.['allow_cloud_llm']);
    const aiOn = Boolean(cg?.['ai_enabled']);
    const opts: Array<{ id: string; label: string }> = [];
    if (aiOn && isHybrid) {
      const byok = (cg?.['configured_byok_providers'] as string[] | undefined) ?? [];
      for (const p of byok) {
        opts.push({ id: p, label: p.toUpperCase() });
      }
    }
    if (aiOn) {
      opts.push({ id: 'ollama', label: 'Ollama (Local)' });
    }
    opts.push({ id: 'deterministic', label: 'Deterministic RAG' });
    return opts;
  }

  protected onProviderChange(ev: Event): void {
    this.selectedProvider.set((ev.target as HTMLSelectElement).value || 'auto');
  }

  @HostListener('document:keydown.escape')
  onEscape(): void {
    if (this.open()) this.open.set(false);
  }

  protected toggleOpen(): void {
    this.open.set(!this.open());
  }

  protected askQuick(prompt: string): void {
    this.chatForm.patchValue({ question: prompt });
    void this.sendMessage();
  }

  protected navigateTo(route: string): void {
    this.open.set(false);
    void this.router.navigateByUrl(route);
  }

  protected async sendMessage(): Promise<void> {
    if (this.chatForm.invalid || this.busy()) return;
    const q = this.chatForm.controls.question.value.trim();
    if (!q) return;

    this.chatForm.reset({ question: '' });
    this.errorMsg.set(null);
    const historyPayload = this.turns().slice(-6).map((t) => ({ role: t.role, content: t.content }));

    this.turns.update((prev) => [
      ...prev,
      { id: `u-${Date.now()}`, role: 'user', content: q },
    ]);
    this.busy.set(true);

    try {
      const wsId = this.facade.activeWorkspace()?.id ?? null;
      const pref = this.selectedProvider();
      const resp: RagChatResponse = await firstValueFrom(
        this.api.askProjectGuide({
          question: q,
          current_route: this.router.url || '/',
          workspace_id: wsId,
          thread_id: this.threadId,
          preferred_provider: pref === 'auto' ? undefined : pref,
          history: historyPayload,
        })
      );

      this.turns.update((prev) => [
        ...prev,
        {
          id: `b-${Date.now()}`,
          role: 'assistant',
          content: resp.answer,
          meta: {
            provider: resp.provider,
            model_name: resp.model_name,
            retrieval_passes: resp.retrieval_passes,
            rewritten_query: resp.rewritten_query,
            citations: resp.citations ?? [],
            suggested_routes: resp.suggested_routes ?? [],
            retrieval_trace: resp.retrieval_trace ?? [],
            limitations: resp.limitations ?? [],
          },
        },
      ]);
    } catch (err: unknown) {
      this.errorMsg.set(
        (err as { error?: { detail?: string }; message?: string })?.error?.detail ??
          'Unable to reach OpsTrail Agentic RAG assistant.'
      );
    } finally {
      this.busy.set(false);
    }
  }
}
