import { CommonModule } from '@angular/common';
import { Component, HostListener, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { firstValueFrom } from 'rxjs';
import {
  OpsTrailApiService,
  RagChatResponse,
  RagCitationOut,
  RagRouteAction,
} from '../../api/opstrail-api.service';
import { WorkspaceFacade } from '../../state/workspace.facade';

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
  imports: [CommonModule, ReactiveFormsModule, MatButtonModule],
  template: `
    <div class="ot-rag-host">
      <button
        type="button"
        class="ot-rag-fab"
        data-testid="rag-chatbot-toggle"
        [attr.aria-expanded]="open()"
        aria-controls="opstrail-rag-drawer"
        (click)="toggleOpen()"
      >
        <span class="ot-rag-dot" aria-hidden="true"></span>
        <span>{{ open() ? 'Close AI Guide' : 'Ask OpsTrail AI Guide' }}</span>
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
            <div>
              <strong>OpsTrail Agentic RAG Guide</strong>
              <p class="ot-rag-sub">
                LangGraph + LangChain-Core Retriever • Project Docs, M01–M17 &amp; Approved SOPs
              </p>
            </div>
            <button type="button" class="ot-rag-close" aria-label="Close guide" (click)="open.set(false)">
              ✕
            </button>
          </header>

          <div class="ot-rag-body" data-testid="rag-chatbot-messages">
            @if (turns().length === 0) {
              <div class="ot-rag-welcome">
                <p>
                  Ask anything about <strong>OpsTrail AI</strong>: how to upload &amp; map CSV/XES logs,
                  understand KPIs (M01–M17), explore Delay-Risk Proxy &amp; SimPy simulations, or inspect the Zero-Cost / Hybrid BYOK architecture.
                </p>
                <div class="ot-rag-chips">
                  <button type="button" class="ot-chip" (click)="askQuick('What is OpsTrail AI and how does it work?')">
                    What is OpsTrail AI?
                  </button>
                  <button type="button" class="ot-chip" (click)="askQuick('How do I upload a CSV and map columns step by step?')">
                    How to upload CSV?
                  </button>
                  <button type="button" class="ot-chip" (click)="askQuick('Explain M11 ping-pong and M06 cycle time')">
                    Explain M11 &amp; M06
                  </button>
                  <button type="button" class="ot-chip" (click)="askQuick('How do LangGraph, Ollama, and Cost Guard work?')">
                    LangGraph &amp; Cost Guard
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
                          {{ act.label }} →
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
              placeholder="Ask how to use OpsTrail AI, metrics, architecture..."
              aria-label="Ask OpsTrail AI Guide"
            />
            <button
              mat-flat-button
              color="primary"
              type="submit"
              data-testid="rag-chatbot-send"
              [disabled]="chatForm.invalid || busy()"
            >
              Ask
            </button>
          </form>
        </section>
      }
    </div>
  `,
  styles: [`
    .ot-rag-host { position: fixed; right: 1.25rem; bottom: 1.25rem; z-index: 1200; font-family: inherit; }
    .ot-rag-fab {
      display: inline-flex;
      align-items: center;
      gap: 0.5rem;
      background: linear-gradient(135deg, #0b1c3c, #133b7a);
      color: #ffffff;
      border: 1px solid rgba(56, 189, 248, 0.55);
      border-radius: 999px;
      padding: 0.7rem 1.15rem;
      font-size: 0.88rem;
      font-weight: 600;
      cursor: pointer;
      box-shadow: 0 10px 26px rgba(8, 17, 38, 0.28);
    }
    .ot-rag-fab:hover { filter: brightness(1.08); }
    .ot-rag-dot {
      width: 9px;
      height: 9px;
      border-radius: 50%;
      background: #22d3ee;
      box-shadow: 0 0 8px #22d3ee;
    }
    .ot-rag-drawer {
      position: fixed;
      right: 1.25rem;
      bottom: 4.5rem;
      width: min(430px, calc(100vw - 2rem));
      max-height: min(620px, calc(100vh - 6.5rem));
      background: #ffffff;
      color: #0f172a;
      border: 1px solid #cbd5e1;
      border-radius: 14px;
      box-shadow: 0 22px 48px rgba(8, 17, 38, 0.28);
      display: flex;
      flex-direction: column;
      overflow: hidden;
    }
    .ot-rag-head {
      background: #0b1c3c;
      color: #f8fafc;
      padding: 0.85rem 1rem;
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 0.5rem;
    }
    .ot-rag-sub { margin: 0.15rem 0 0; font-size: 0.74rem; color: #a5f3fc; }
    .ot-rag-close {
      background: transparent;
      border: none;
      color: #cbd5e1;
      font-size: 1rem;
      cursor: pointer;
      padding: 0.2rem 0.4rem;
    }
    .ot-rag-body {
      flex: 1;
      overflow-y: auto;
      padding: 0.9rem;
      display: flex;
      flex-direction: column;
      gap: 0.75rem;
      background: #f8fafc;
    }
    .ot-rag-welcome {
      background: #ffffff;
      border: 1px solid #e2e8f0;
      border-radius: 10px;
      padding: 0.85rem;
      font-size: 0.85rem;
      line-height: 1.45;
      color: #1e293b;
    }
    .ot-rag-welcome p { margin: 0 0 0.65rem; }
    .ot-rag-chips { display: flex; flex-wrap: wrap; gap: 0.4rem; }
    .ot-chip {
      border: 1px solid #bae6fd;
      background: #ecfeff;
      color: #0e7490;
      border-radius: 999px;
      padding: 0.3rem 0.65rem;
      font-size: 0.75rem;
      font-weight: 600;
      cursor: pointer;
    }
    .ot-chip:hover { background: #cffafe; }
    .ot-msg { border-radius: 10px; padding: 0.7rem 0.85rem; font-size: 0.84rem; line-height: 1.45; }
    .ot-msg-user { background: #0f295c; color: #ffffff; align-self: flex-end; max-width: 88%; }
    .ot-msg-bot { background: #ffffff; color: #0f172a; border: 1px solid #e2e8f0; align-self: flex-start; width: 100%; box-sizing: border-box; }
    .ot-msg-text { white-space: pre-wrap; word-break: break-word; }
    .ot-msg-meta { margin-top: 0.45rem; }
    .ot-badge-mono { font-family: monospace; font-size: 0.7rem; background: #f1f5f9; color: #334155; padding: 0.15rem 0.45rem; border-radius: 4px; }
    .ot-msg-routes { display: flex; flex-wrap: wrap; gap: 0.35rem; margin-top: 0.5rem; }
    .ot-route-btn {
      background: #eff6ff;
      color: #1d4ed8;
      border: 1px solid #bfdbfe;
      border-radius: 6px;
      padding: 0.25rem 0.55rem;
      font-size: 0.74rem;
      font-weight: 600;
      cursor: pointer;
    }
    .ot-rag-details { margin-top: 0.45rem; font-size: 0.75rem; color: #475569; }
    .ot-rag-details summary { cursor: pointer; font-weight: 600; color: #0f295c; }
    .ot-rag-details ul, .ot-rag-details ol { margin: 0.3rem 0 0; padding-left: 1.15rem; }
    .ot-mono { font-family: monospace; }
    .ot-rag-loading { font-size: 0.8rem; color: #475569; font-style: italic; }
    .ot-rag-err { background: #fef2f2; color: #991b1b; border: 1px solid #fecaca; border-radius: 8px; padding: 0.5rem 0.7rem; font-size: 0.8rem; }
    .ot-rag-foot {
      display: flex;
      gap: 0.45rem;
      padding: 0.7rem;
      border-top: 1px solid #e2e8f0;
      background: #ffffff;
    }
    .ot-rag-foot input {
      flex: 1;
      min-width: 0;
      padding: 0.5rem 0.7rem;
      border: 1px solid #cbd5e1;
      border-radius: 8px;
      font-size: 0.85rem;
      color: #0f172a;
      background: #ffffff;
    }
  `],
})
export class ProjectRagChatbotComponent {
  private readonly api = inject(OpsTrailApiService);
  private readonly facade = inject(WorkspaceFacade);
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
