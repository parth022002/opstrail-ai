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
            <button type="button" class="ot-rag-close" aria-label="Close guide" (click)="open.set(false)">
              ✕
            </button>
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
    .ot-rag-host { position: fixed; right: 1.35rem; bottom: 1.35rem; z-index: 1200; font-family: inherit; }

    /* Redesigned Sculpted Glass + Orbital Ring AI Launcher */
    .ot-rag-fab {
      display: inline-flex;
      align-items: center;
      gap: 0.65rem;
      background: rgba(10, 16, 40, 0.9);
      color: #F3F7FF;
      border: 1px solid rgba(44, 234, 163, 0.42);
      border-radius: 999px;
      padding: 0.42rem 0.95rem 0.42rem 0.44rem;
      font-size: 0.86rem;
      font-weight: 600;
      cursor: pointer;
      backdrop-filter: blur(14px);
      box-shadow:
        0 14px 32px rgba(4, 7, 20, 0.44),
        inset 0 1px 0 rgba(255, 255, 255, 0.12);
      transition: transform 180ms ease, border-color 180ms ease, box-shadow 180ms ease;
    }
    .ot-rag-light .ot-rag-fab {
      background: rgba(255, 255, 255, 0.95);
      color: #0A1633;
      border-color: rgba(5, 138, 110, 0.42);
      box-shadow: 0 12px 28px rgba(10, 22, 51, 0.16);
    }
    .ot-rag-fab:hover {
      transform: translateY(-2px);
      border-color: #2CEAA3;
      box-shadow: 0 16px 36px rgba(44, 234, 163, 0.22);
    }
    .ot-fab-orb {
      width: 34px;
      height: 34px;
      border-radius: 50%;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      background: linear-gradient(135deg, #2CEAA3, #18D2EA 55%, #9D7BFF);
      color: #050816;
      box-shadow: 0 4px 12px rgba(44, 234, 163, 0.34);
    }
    .ot-fab-copy { display: inline-flex; align-items: center; gap: 0.48rem; }
    .ot-fab-title { font-family: var(--ot-font-display); font-weight: 700; letter-spacing: -0.01em; }
    .ot-fab-tag {
      font-size: 0.68rem;
      font-weight: 700;
      letter-spacing: 0.03em;
      padding: 0.14rem 0.48rem;
      border-radius: 999px;
      background: rgba(44, 234, 163, 0.16);
      color: #2CEAA3;
      border: 1px solid rgba(44, 234, 163, 0.32);
    }
    .ot-rag-light .ot-fab-tag {
      background: rgba(5, 138, 110, 0.12);
      color: #058A6E;
      border-color: rgba(5, 138, 110, 0.3);
    }

    /* Slide-over Drawer */
    .ot-rag-drawer {
      position: fixed;
      right: 1.35rem;
      bottom: 4.85rem;
      width: min(440px, calc(100vw - 2rem));
      max-height: min(630px, calc(100vh - 6.8rem));
      background: #0B1128;
      color: #F3F7FF;
      border: 1px solid rgba(44, 234, 163, 0.28);
      border-radius: 18px;
      box-shadow: 0 24px 54px rgba(3, 6, 18, 0.62);
      display: flex;
      flex-direction: column;
      overflow: hidden;
    }
    .ot-rag-light .ot-rag-drawer {
      background: #FFFFFF;
      color: #0A1633;
      border-color: #CBD9EE;
      box-shadow: 0 22px 48px rgba(10, 22, 51, 0.18);
    }
    .ot-rag-head {
      background: linear-gradient(125deg, #06091B 0%, #0F193F 100%);
      color: #F3F7FF;
      padding: 0.9rem 1rem;
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 0.5rem;
      border-bottom: 1px solid rgba(44, 234, 163, 0.2);
    }
    .ot-rag-light .ot-rag-head {
      background: linear-gradient(125deg, #0A1633 0%, #142758 100%);
    }
    .ot-head-brand { display: flex; align-items: center; gap: 0.65rem; }
    .ot-head-emblem {
      width: 32px;
      height: 32px;
      border-radius: 9px;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      background: rgba(44, 234, 163, 0.16);
      color: #2CEAA3;
      border: 1px solid rgba(44, 234, 163, 0.34);
    }
    .ot-rag-sub { margin: 0.12rem 0 0; font-size: 0.72rem; color: #9DEEE1; }
    .ot-rag-close {
      background: rgba(255, 255, 255, 0.08);
      border: 1px solid rgba(255, 255, 255, 0.14);
      border-radius: 8px;
      color: #E2ECFF;
      font-size: 0.88rem;
      cursor: pointer;
      padding: 0.25rem 0.5rem;
    }
    .ot-rag-body {
      flex: 1;
      overflow-y: auto;
      padding: 0.95rem;
      display: flex;
      flex-direction: column;
      gap: 0.75rem;
      background: #080D20;
    }
    .ot-rag-light .ot-rag-body { background: #F4F7FC; }
    .ot-rag-welcome {
      background: rgba(16, 25, 58, 0.86);
      border: 1px solid rgba(130, 165, 232, 0.22);
      border-radius: 12px;
      padding: 0.9rem;
      font-size: 0.85rem;
      line-height: 1.5;
      color: #D6E3FA;
    }
    .ot-rag-light .ot-rag-welcome {
      background: #FFFFFF;
      border-color: #D5E0F0;
      color: #1E2D4F;
    }
    .ot-rag-welcome p { margin: 0 0 0.7rem; }
    .ot-rag-chips { display: flex; flex-wrap: wrap; gap: 0.42rem; }
    .ot-chip {
      display: inline-flex;
      align-items: center;
      gap: 0.3rem;
      border: 1px solid rgba(44, 234, 163, 0.36);
      background: rgba(44, 234, 163, 0.12);
      color: #6AF5C1;
      border-radius: 999px;
      padding: 0.32rem 0.68rem;
      font-size: 0.74rem;
      font-weight: 600;
      cursor: pointer;
      transition: transform 140ms ease, background-color 140ms ease;
    }
    .ot-rag-light .ot-chip {
      background: #E6FAF3;
      color: #066947;
      border-color: #9EE5CC;
    }
    .ot-chip:hover { transform: translateY(-1px); }
    .ot-msg { border-radius: 12px; padding: 0.72rem 0.88rem; font-size: 0.84rem; line-height: 1.5; }
    .ot-msg-user {
      background: linear-gradient(120deg, #16306B, #254896);
      color: #FFFFFF;
      align-self: flex-end;
      max-width: 88%;
    }
    .ot-msg-bot {
      background: rgba(16, 25, 58, 0.9);
      color: #EEF4FF;
      border: 1px solid rgba(130, 165, 232, 0.22);
      align-self: flex-start;
      width: 100%;
    }
    .ot-rag-light .ot-msg-bot {
      background: #FFFFFF;
      color: #0A1633;
      border-color: #D5E0F0;
    }
    .ot-msg-text { white-space: pre-wrap; word-break: break-word; }
    .ot-msg-meta { margin-top: 0.45rem; }
    .ot-badge-mono {
      font-family: var(--ot-font-mono);
      font-size: 0.69rem;
      background: rgba(24, 210, 234, 0.14);
      color: #8CF1FC;
      padding: 0.16rem 0.48rem;
      border-radius: 5px;
    }
    .ot-rag-light .ot-badge-mono { background: #EAF2FC; color: #19478A; }
    .ot-msg-routes { display: flex; flex-wrap: wrap; gap: 0.35rem; margin-top: 0.5rem; }
    .ot-route-btn {
      background: rgba(44, 234, 163, 0.14);
      color: #6AF5C1;
      border: 1px solid rgba(44, 234, 163, 0.32);
      border-radius: 7px;
      padding: 0.26rem 0.6rem;
      font-size: 0.74rem;
      font-weight: 600;
      cursor: pointer;
    }
    .ot-rag-light .ot-route-btn { background: #E9F3FF; color: #0B5DC2; border-color: #BFD8FA; }
    .ot-rag-details { margin-top: 0.45rem; font-size: 0.75rem; color: #A9BCE0; }
    .ot-rag-light .ot-rag-details { color: #485C80; }
    .ot-rag-details summary { cursor: pointer; font-weight: 600; color: #2CEAA3; }
    .ot-rag-light .ot-rag-details summary { color: #058A6E; }
    .ot-rag-details ul, .ot-rag-details ol { margin: 0.3rem 0 0; padding-left: 1.15rem; }
    .ot-mono { font-family: var(--ot-font-mono); }
    .ot-rag-loading { font-size: 0.8rem; color: #9DB4DC; font-style: italic; }
    .ot-rag-err { background: #FDECEF; color: #9F1825; border: 1px solid #F9C6CE; border-radius: 8px; padding: 0.5rem 0.7rem; font-size: 0.8rem; }
    .ot-rag-foot {
      display: flex;
      gap: 0.5rem;
      padding: 0.75rem;
      border-top: 1px solid rgba(130, 165, 232, 0.2);
      background: #0B1128;
    }
    .ot-rag-light .ot-rag-foot { background: #FFFFFF; border-top-color: #D5E0F0; }
    .ot-rag-foot input {
      flex: 1;
      min-width: 0;
      padding: 0.54rem 0.75rem;
      border: 1px solid rgba(130, 165, 232, 0.28);
      border-radius: 10px;
      font-size: 0.85rem;
      color: #F3F7FF;
      background: #06091B;
    }
    .ot-rag-light .ot-rag-foot input {
      color: #0A1633;
      background: #F6F8FC;
      border-color: #CBD9EE;
    }
    .ot-send-btn {
      display: inline-flex;
      align-items: center;
      gap: 0.32rem;
      border: none;
      border-radius: 10px;
      padding: 0.5rem 0.9rem;
      font-weight: 700;
      font-size: 0.84rem;
      cursor: pointer;
      background: linear-gradient(100deg, #2CEAA3, #18D2EA);
      color: #050919;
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
  private readonly threadId = `guide-${Math.random().toString(36).slice(2, 10)}`;

  protected readonly chatForm = this.fb.nonNullable.group({
    question: ['', [Validators.required, Validators.minLength(2)]],
  });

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
      const resp: RagChatResponse = await firstValueFrom(
        this.api.askProjectGuide({
          question: q,
          current_route: this.router.url || '/',
          workspace_id: wsId,
          thread_id: this.threadId,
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
