import { CommonModule } from '@angular/common';
import { Component, OnInit, inject, signal } from '@angular/core';
import { ActivatedRoute, RouterModule } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { OpsTrailApiService } from '../../api/opstrail-api.service';
import { OpsTrailThemeService } from '../../core/theme/theme.service';
import { OpsTrailIconComponent } from '../../shared/components/ot-icon.component';

@Component({
  selector: 'ot-landing-page',
  standalone: true,
  imports: [CommonModule, RouterModule, OpsTrailIconComponent],
  template: `
    <section class="ot-hero-grid">
      <div class="ot-hero-copy">
        <h1>Trace Every Process. Improve Every Outcome.</h1>
        <p class="ot-lead">
          OpsTrail AI converts raw CSV, TSV, Excel, JSON/JSONL, Parquet, YAML, XML, and XES event logs into deterministic directly-follows process maps, governed M01–M17 KPIs, evidence-backed bottleneck investigations, and closed-loop improvement tracking.
        </p>
        <div class="ot-cta-row">
          <a routerLink="/app" class="ot-btn-primary">
            <span>Launch Process Workspace</span>
            <ot-icon name="arrow-right" [size]="17" />
          </a>
          <a routerLink="/resources/sample-analysis" class="ot-btn-ghost">
            <ot-icon name="flask" [size]="17" />
            <span>Inspect Synthetic Sample</span>
          </a>
        </div>
        <div class="ot-cap-strip" aria-label="Core architecture guarantees">
          <span><ot-icon name="upload-cloud" [size]="14" /> 13+ Event Formats</span>
          <span><ot-icon name="activity-pulse" [size]="14" /> DuckDB + Pandera Engine</span>
          <span><ot-icon name="cpu-spark" [size]="14" /> LangGraph + Agentic RAG</span>
        </div>
      </div>

      <aside class="ot-hero-visual" [class.ot-vis-light]="themeSvc.theme() === 'light'" aria-label="Interactive process discovery flow schematic">
        <div class="ot-vis-head">
          <span class="ot-vis-title">Process Flow Schematic</span>
          <span class="ot-vis-badge">Observed + Computed</span>
        </div>
        <svg class="ot-hero-svg" viewBox="0 0 460 290" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Process mining discovery graph schematic">
          <defs>
            <linearGradient id="otNodeBorder" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stop-color="#2CEAA3" />
              <stop offset="100%" stop-color="#9D7BFF" />
            </linearGradient>
          </defs>

          <!-- Animated flow paths -->
          <path d="M 110 74 C 165 74, 175 74, 224 74" stroke="#18D2EA" stroke-width="2.4" stroke-dasharray="6 6" class="ot-edge-anim" />
          <path d="M 284 96 C 284 140, 210 148, 175 182" stroke="#2CEAA3" stroke-width="2.4" stroke-dasharray="6 6" class="ot-edge-anim" />
          <path d="M 205 204 C 265 204, 285 204, 338 204" stroke="#9D7BFF" stroke-width="2.4" stroke-dasharray="6 6" class="ot-edge-anim" />
          <!-- Rework feedback loop -->
          <path d="M 135 182 C 95 142, 185 112, 232 94" stroke="#FF9F43" stroke-width="2" stroke-dasharray="4 5" stroke-opacity="0.9" />

          <!-- Nodes adapt seamlessly between dark and light themes -->
          <rect x="20" y="48" width="94" height="52" rx="12" [attr.fill]="themeSvc.theme() === 'light' ? '#FFFFFF' : '#0B1026'" stroke="url(#otNodeBorder)" stroke-width="1.8" />
          <text x="67" y="71" [attr.fill]="themeSvc.theme() === 'light' ? '#0A1633' : '#F3F7FF'" font-size="11.5" font-weight="600" text-anchor="middle">Ingest</text>
          <text x="67" y="87" [attr.fill]="themeSvc.theme() === 'light' ? '#485C80' : '#9BB5E0'" font-size="9.5" text-anchor="middle">Quarantine</text>

          <rect x="224" y="48" width="116" height="52" rx="12" [attr.fill]="themeSvc.theme() === 'light' ? '#FFFFFF' : '#0B1026'" stroke="#18D2EA" stroke-width="1.8" />
          <text x="282" y="71" [attr.fill]="themeSvc.theme() === 'light' ? '#0A1633' : '#F3F7FF'" font-size="11.5" font-weight="600" text-anchor="middle">Pandera + Map</text>
          <text x="282" y="87" [attr.fill]="themeSvc.theme() === 'light' ? '#07748B' : '#18D2EA'" font-size="9.5" text-anchor="middle">Canonical Parquet</text>

          <rect x="86" y="178" width="118" height="52" rx="12" [attr.fill]="themeSvc.theme() === 'light' ? '#FFFFFF' : '#0B1026'" stroke="#9D7BFF" stroke-width="1.8" />
          <text x="145" y="201" [attr.fill]="themeSvc.theme() === 'light' ? '#0A1633' : '#F3F7FF'" font-size="11.5" font-weight="600" text-anchor="middle">DFG &amp; Variants</text>
          <text x="145" y="217" [attr.fill]="themeSvc.theme() === 'light' ? '#542EBE' : '#C4B5FD'" font-size="9.5" text-anchor="middle">M01–M17 DuckDB</text>

          <rect x="336" y="178" width="106" height="52" rx="12" [attr.fill]="themeSvc.theme() === 'light' ? '#FFFFFF' : '#0B1026'" stroke="#2CEAA3" stroke-width="1.8" />
          <text x="389" y="201" [attr.fill]="themeSvc.theme() === 'light' ? '#0A1633' : '#F3F7FF'" font-size="11.5" font-weight="600" text-anchor="middle">Actions</text>
          <text x="389" y="217" [attr.fill]="themeSvc.theme() === 'light' ? '#058A6E' : '#2CEAA3'" font-size="9.5" text-anchor="middle">Human Approved</text>

          <circle cx="168" cy="74" r="4.2" fill="#2CEAA3" class="ot-packet" />
        </svg>
        <div class="ot-vis-foot">
          <span>Zero Cloud Fallback Default</span>
          <span>Illustrative Architecture Preview</span>
        </div>
      </aside>
    </section>

    <!-- 5-Stage Telemetry Pipeline Strip with Authored Symbols -->
    <section class="ot-pipeline-strip" aria-label="End-to-end intelligence pipeline">
      <div class="ot-pipe-step">
        <ot-icon name="upload-cloud" [size]="18" />
        <div>
          <strong>Ingest &amp; Sniff</strong>
          <span>CSV, XLSX, Parquet, JSON, XES</span>
        </div>
      </div>
      <div class="ot-pipe-step">
        <ot-icon name="shield-check" [size]="18" />
        <div>
          <strong>Quarantine &amp; Pandera</strong>
          <span>Schema + XXE/Macro guards</span>
        </div>
      </div>
      <div class="ot-pipe-step">
        <ot-icon name="activity-pulse" [size]="18" />
        <div>
          <strong>Process Discovery</strong>
          <span>DFG, variants &amp; loops</span>
        </div>
      </div>
      <div class="ot-pipe-step">
        <ot-icon name="target" [size]="18" />
        <div>
          <strong>Evidence Register</strong>
          <span>Actions &amp; signed exports</span>
        </div>
      </div>
      <div class="ot-pipe-step">
        <ot-icon name="cpu-spark" [size]="18" />
        <div>
          <strong>LangGraph &amp; RAG</strong>
          <span>Ollama / BYOK + approvals</span>
        </div>
      </div>
    </section>

    <section class="ot-pillars" aria-label="Platform capabilities">
      <article class="ot-glass-card">
        <div class="ot-pillar-badge ot-badge-jade">
          <ot-icon name="shield-check" [size]="22" />
        </div>
        <h2>Quarantine-to-Approved Ingestion</h2>
        <p>Server-generated keys, per-format magic sniffing, XXE-safe XML/XLSX checks, column/row bounds, and immutable dataset versions.</p>
      </article>
      <article class="ot-glass-card">
        <div class="ot-pillar-badge ot-badge-cyan">
          <ot-icon name="activity-pulse" [size]="22" />
        </div>
        <h2>Reproducible Analytics</h2>
        <p>Versioned <code class="ot-mono">opstrail-analytics</code> &amp; DuckDB queries with deterministic tie-breakers, open-case protection, and full lineage.</p>
      </article>
      <article class="ot-glass-card">
        <div class="ot-pillar-badge ot-badge-iris">
          <ot-icon name="cpu-spark" [size]="22" />
        </div>
        <h2>Gated AI, Prediction &amp; RAG</h2>
        <p>Delay-risk prediction, SimPy queue simulation, LangGraph tool-grounded AI Analyst, and Agentic RAG project guide with explicit governance.</p>
      </article>
    </section>
  `,
  styles: [`
    .ot-hero-grid {
      display: grid;
      grid-template-columns: minmax(0, 1.15fr) minmax(0, 0.85fr);
      gap: 2.25rem;
      align-items: center;
      padding: 1.25rem 0 2.25rem;
    }
    h1 {
      font-size: clamp(2.2rem, 4.6vw, 3.55rem);
      line-height: 1.07;
      margin: 0 0 1.1rem;
      color: var(--ot-mkt-ink);
      letter-spacing: -0.03em;
    }
    .ot-lead {
      font-size: 1.08rem;
      line-height: 1.65;
      color: var(--ot-mkt-ink-soft);
      margin: 0 0 1.75rem;
      max-width: 62ch;
    }
    .ot-cta-row { display: flex; flex-wrap: wrap; gap: 0.9rem; }
    .ot-btn-primary {
      display: inline-flex;
      align-items: center;
      gap: 0.5rem;
      background: linear-gradient(100deg, #2CEAA3, #18D2EA, #9D7BFF);
      color: #050919;
      padding: 0.82rem 1.45rem;
      border-radius: 999px;
      font-weight: 700;
      text-decoration: none;
      box-shadow: 0 8px 24px rgba(44, 234, 163, 0.25);
      transition: transform 160ms ease, filter 160ms ease;
    }
    .ot-btn-primary:hover { transform: translateY(-1px); filter: brightness(1.06); }
    .ot-btn-ghost {
      display: inline-flex;
      align-items: center;
      gap: 0.45rem;
      border: 1px solid var(--ot-mkt-card-border);
      background: var(--ot-mkt-card);
      color: var(--ot-mkt-ink);
      padding: 0.82rem 1.45rem;
      border-radius: 999px;
      font-weight: 600;
      text-decoration: none;
      transition: border-color 160ms ease, transform 160ms ease;
    }
    .ot-btn-ghost:hover {
      border-color: var(--ot-jade-400);
      transform: translateY(-1px);
    }
    .ot-cap-strip {
      display: flex;
      flex-wrap: wrap;
      gap: 0.65rem;
      margin-top: 1.55rem;
    }
    .ot-cap-strip span {
      display: inline-flex;
      align-items: center;
      gap: 0.35rem;
      font-size: 0.78rem;
      font-weight: 600;
      color: var(--ot-mkt-accent);
      background: var(--ot-mkt-card);
      border: 1px solid var(--ot-mkt-card-border);
      padding: 0.36rem 0.8rem;
      border-radius: 999px;
    }
    .ot-hero-visual {
      background: var(--ot-mkt-card);
      border: 1px solid var(--ot-mkt-card-border);
      border-radius: 16px;
      padding: 1rem 1.1rem;
      backdrop-filter: blur(14px);
      box-shadow: 0 18px 44px rgba(2, 6, 22, 0.28);
    }
    .ot-vis-light {
      box-shadow: 0 14px 36px rgba(10, 22, 51, 0.08);
    }
    .ot-vis-head {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 0.5rem;
    }
    .ot-vis-title { font-size: 0.82rem; font-weight: 600; color: var(--ot-mkt-ink); }
    .ot-vis-badge {
      font-size: 0.72rem;
      font-weight: 600;
      color: var(--ot-mkt-accent);
      background: rgba(44, 234, 163, 0.14);
      border: 1px solid rgba(44, 234, 163, 0.35);
      padding: 0.18rem 0.55rem;
      border-radius: 999px;
    }
    .ot-hero-svg { width: 100%; height: auto; display: block; }
    .ot-edge-anim { animation: otEdgeScroll 9s linear infinite; }
    .ot-packet { animation: otPacketPulse 2.8s ease-in-out infinite; }
    @keyframes otEdgeScroll { to { stroke-dashoffset: -72; } }
    @keyframes otPacketPulse {
      0%, 100% { opacity: 0.45; }
      50% { opacity: 1; }
    }
    .ot-vis-foot {
      display: flex;
      justify-content: space-between;
      margin-top: 0.5rem;
      font-size: 0.72rem;
      color: var(--ot-mkt-ink-muted);
    }
    .ot-pipeline-strip {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
      gap: 0.75rem;
      margin: 0.5rem 0 1.4rem;
    }
    .ot-pipe-step {
      display: flex;
      align-items: center;
      gap: 0.7rem;
      background: var(--ot-mkt-card);
      border: 1px solid var(--ot-mkt-card-border);
      border-radius: 12px;
      padding: 0.75rem 0.9rem;
      color: var(--ot-mkt-accent);
      transition: transform 160ms ease, border-color 160ms ease;
    }
    .ot-pipe-step:hover {
      transform: translateY(-2px);
      border-color: var(--ot-cyan-400);
    }
    .ot-pipe-step div { display: flex; flex-direction: column; gap: 0.12rem; }
    .ot-pipe-step strong { color: var(--ot-mkt-ink); font-size: 0.84rem; }
    .ot-pipe-step span { color: var(--ot-mkt-ink-muted); font-size: 0.74rem; }
    .ot-pillars {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
      gap: 1.1rem;
      margin-top: 0.5rem;
    }
    .ot-glass-card {
      background: var(--ot-mkt-card);
      border: 1px solid var(--ot-mkt-card-border);
      border-radius: 16px;
      padding: 1.35rem;
      backdrop-filter: blur(10px);
      transition: transform 180ms ease, border-color 180ms ease;
    }
    .ot-glass-card:hover {
      transform: translateY(-2px);
      border-color: var(--ot-jade-400);
    }
    .ot-pillar-badge {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      width: 40px;
      height: 40px;
      border-radius: 10px;
      margin-bottom: 0.85rem;
    }
    .ot-badge-jade { background: rgba(44, 234, 163, 0.16); color: #2CEAA3; border: 1px solid rgba(44, 234, 163, 0.34); }
    .ot-badge-cyan { background: rgba(24, 210, 234, 0.16); color: #18D2EA; border: 1px solid rgba(24, 210, 234, 0.34); }
    .ot-badge-iris { background: rgba(157, 123, 255, 0.16); color: #9D7BFF; border: 1px solid rgba(157, 123, 255, 0.34); }
    .ot-glass-card h2 { margin: 0 0 0.45rem; color: var(--ot-mkt-ink); font-size: 1.12rem; }
    .ot-glass-card p { margin: 0; color: var(--ot-mkt-ink-soft); font-size: 0.92rem; line-height: 1.55; }
    @media (max-width: 920px) {
      .ot-hero-grid { grid-template-columns: 1fr; }
    }
  `],
})
export class LandingPageComponent {
  protected readonly themeSvc = inject(OpsTrailThemeService);
}

@Component({
  selector: 'ot-metrics-glossary-page',
  standalone: true,
  imports: [CommonModule, RouterModule],
  template: `
    <h1>Governed KPI Dictionary (M01–M17)</h1>
    <p class="ot-sub">Loaded directly from FastAPI <code class="ot-mono">/api/v1/metrics/dictionary</code> so UI, API, and exports share one versioned source of truth.</p>
    <div class="ot-gloss-grid">
      @for (m of metrics(); track m['metric_id']) {
        <article class="ot-gloss-card">
          <div class="ot-gloss-head">
            <span class="ot-mono ot-cid">{{ m['metric_id'] }} • v{{ m['metric_version'] }}</span>
            <span class="ot-mono ot-unit">{{ m['unit'] }}</span>
          </div>
          <h2>{{ m['label'] }}</h2>
          <p>{{ m['formula'] }}</p>
          <small>Population: {{ m['period_basis'] }}</small>
        </article>
      }
    </div>
  `,
  styles: [`
    h1 { color: var(--ot-mkt-ink); }
    .ot-sub { color: var(--ot-mkt-ink-soft); margin-bottom: 1.5rem; }
    .ot-gloss-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(290px, 1fr)); gap: 1rem; }
    .ot-gloss-card {
      background: var(--ot-mkt-card);
      border: 1px solid var(--ot-mkt-card-border);
      border-radius: 14px;
      padding: 1.1rem;
      backdrop-filter: blur(8px);
    }
    .ot-gloss-head { display: flex; justify-content: space-between; font-size: 0.8rem; color: var(--ot-mkt-accent); font-weight: 600; }
    .ot-gloss-card h2 { margin: 0.4rem 0; color: var(--ot-mkt-ink); font-size: 1.02rem; }
    .ot-gloss-card p { color: var(--ot-mkt-ink-soft); font-size: 0.88rem; margin: 0 0 0.45rem; }
    .ot-gloss-card small { color: var(--ot-mkt-ink-muted); }
  `],
})
export class MetricsGlossaryPageComponent implements OnInit {
  private readonly api = inject(OpsTrailApiService);
  protected readonly metrics = signal<Record<string, unknown>[]>([]);

  async ngOnInit(): Promise<void> {
    try {
      this.metrics.set(await firstValueFrom(this.api.getMetricDictionary()));
    } catch {
      this.metrics.set([]);
    }
  }
}

const PAGE_CONTENT: Record<string, { title: string; subtitle: string; body: string }> = {
  product: {
    title: 'OpsTrail AI Platform Overview',
    subtitle: 'Deterministic process discovery, Pandera quality gates, DuckDB analytics, and human-governed AI.',
    body: 'OpsTrail AI ingests CSV, TSV, Excel (.xlsx), JSON/JSONL, Parquet, YAML, XML, XES, and .gz event logs into immutable canonical Parquet/CSV.gz versions, computes governed M01–M17 metrics, discovers directly-follows graphs and variants, and pairs every finding with verifiable case/event lineage.',
  },
  'how-it-works': {
    title: 'How OpsTrail AI Works',
    subtitle: 'Quarantine -> Pandera Validation -> Immutable Parquet -> DuckDB Analytics -> Evidence-Linked Actions.',
    body: '1) Upload CSV, XLSX, Parquet, JSON, XML, or XES into an isolated quarantine zone. 2) Map case, activity, timestamp, queue, and optional SLA semantics. 3) Review Pandera validation & quality diagnostics. 4) Launch reproducible analysis runs, train delay-risk or SimPy simulations, or query the LangGraph AI Analyst and Agentic RAG Guide.',
  },
  'use-cases/it-service-desk': {
    title: 'Use Case: IT Incident & Service Desk Intelligence',
    subtitle: 'Pinpoint ping-pong escalations, triage bottlenecks, and reopen loops without guessing causation.',
    body: 'Compare P90 cycle times across resolver queues and handoff bands with bootstrap confidence intervals and sample-size guards (n >= 30), then track before-and-after intervention reviews transparently.',
  },
  'resources/sample-analysis': {
    title: 'Synthetic Sample Analysis & Fixtures',
    subtitle: '100% synthetic IT incident benchmarks included for instant safe demonstration.',
    body: 'OpsTrail AI includes synthetic baseline and follow-up incident CSV fixtures under data/samples/ with zero customer data. Open the workspace and click Load Synthetic IT Showcase to run an end-to-end sample.',
  },
  'resources/event-log-guide': {
    title: 'Event Log Preparation Guide (CSV, XLSX, Parquet, JSON & XES)',
    subtitle: 'Required columns, optional lifecycle semantics, and strict SLA prerequisites.',
    body: 'Every log requires Case ID, Activity, and Timestamp (uploaded as CSV, TSV, XLSX, JSON/JSONL, Parquet, YAML, XML, XES, or .gz). Adding Queue, Resource (automatically HMAC-pseudonymised), Priority, Created At, Due At, SLA Policy ID, Calendar ID, and Lifecycle pairs unlocks handoff, queue residence, active processing time, and SLA adherence metrics.',
  },
  trust: {
    title: 'Trust, Security & Privacy Architecture',
    subtitle: 'Fail-closed workspace isolation, zero silent data egress, and redacting telemetry.',
    body: 'Uploads never execute XML entities (defusedxml), reject VBA macros in XLSX, block archive bombs, and never use client filenames as storage keys. Case IDs are HMAC-pseudonymised, CSV exports escape spreadsheet formulas, logs scrub emails/Bearer tokens/API keys, and external AI calls occur only when explicitly opted in via hybrid_byok or loopback Ollama.',
  },
  about: {
    title: 'About OpsTrail AI (Proof of Concept)',
    subtitle: 'Developed by Parth Ahuja • All rights limited to the developer • POC only, not a final production release.',
    body: 'OpsTrail AI was designed and engineered by Parth Ahuja as an advanced process-intelligence Proof of Concept combining Angular 21, FastAPI modular monolith boundaries, Pandera + DuckDB data engineering, controlled LangGraph & Agentic RAG workflows, and zero-cost/free-tier deployability.',
  },
  contact: {
    title: 'Developer & Repository Contact',
    subtitle: 'Maintained exclusively as a POC showcase by Parth Ahuja.',
    body: 'Source repository reference: https://github.com/parth022002/opstrail-ai. All rights remain limited to the developer (Parth Ahuja). For production security hardening, see docs/implementation/USER_INPUTS_AND_CONFIG_GUIDE.md.',
  },
  privacy: {
    title: 'Privacy & Data Handling Policy',
    subtitle: 'Zero default external egress; strict PII redaction across telemetry and prompts.',
    body: 'By default (COST_MODE=zero_cost), raw uploaded files stay inside local private storage outside the web root and no data leaves the host. Even in opt-in hybrid_byok mode, LLM prompts receive strictly bounded, redacted aggregate tool outputs wrapped inside untrusted-data delimiters.',
  },
  terms: {
    title: 'Terms & POC Scope Notice',
    subtitle: 'Proof of Concept (POC) only — all rights limited to Parth Ahuja.',
    body: 'This software is a technical Proof of Concept created by Parth Ahuja and is not a final warranted commercial product. Third-party library notices are documented in docs/licensing/THIRD_PARTY_NOTICES.md.',
  },
};

@Component({
  selector: 'ot-info-page',
  standalone: true,
  imports: [CommonModule, RouterModule],
  template: `
    <article class="ot-info">
      <h1>{{ title() }}</h1>
      <p class="ot-lead">{{ subtitle() }}</p>
      <div class="ot-dark-card">
        <p>{{ body() }}</p>
        <p><a routerLink="/app" class="ot-link">Open Workspace &rarr;</a></p>
      </div>
    </article>
  `,
  styles: [`
    .ot-info { max-width: 840px; }
    h1 { color: var(--ot-mkt-ink); }
    .ot-lead { color: var(--ot-mkt-ink-soft); font-size: 1.05rem; }
    .ot-dark-card {
      background: var(--ot-mkt-card);
      border: 1px solid var(--ot-mkt-card-border);
      border-radius: 16px;
      padding: 1.45rem;
      color: var(--ot-mkt-ink-soft);
      line-height: 1.65;
      backdrop-filter: blur(10px);
    }
    .ot-link { color: var(--ot-mkt-accent); font-weight: 700; text-decoration: none; }
  `],
})
export class StaticInfoPageComponent implements OnInit {
  private readonly route = inject(ActivatedRoute);

  readonly title = signal('OpsTrail AI Architecture');
  readonly subtitle = signal('Evidence-first process intelligence for IT service operations.');
  readonly body = signal(
    'OpsTrail AI separates presentation (Angular) from domain authority, analytics execution, quarantine storage, and audit governance on FastAPI, Celery/Redis, PostgreSQL, and local/private object storage.'
  );

  ngOnInit(): void {
    const path = this.route.snapshot.routeConfig?.path ?? '';
    const entry = PAGE_CONTENT[path];
    if (entry) {
      this.title.set(entry.title);
      this.subtitle.set(entry.subtitle);
      this.body.set(entry.body);
    }
  }
}
