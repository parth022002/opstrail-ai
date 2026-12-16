import { CommonModule } from '@angular/common';
import { Component, OnInit, inject, signal } from '@angular/core';
import { ActivatedRoute, RouterModule } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { OpsTrailApiService } from '../../api/opstrail-api.service';

@Component({
  selector: 'ot-landing-page',
  standalone: true,
  imports: [CommonModule, RouterModule],
  template: `
    <section class="ot-hero">
      <div class="ot-eyebrow">Incident &amp; Service Operations Process Intelligence</div>
      <h1>Trace Every Process. <span class="ot-grad">Improve Every Outcome.</span></h1>
      <p class="ot-lead">
        OpsTrail AI turns raw CSV and XES incident logs into deterministic directly-follows process maps, governed M01–M17 KPIs, evidence-backed bottleneck investigations, and closed-loop improvement tracking.
      </p>
      <div class="ot-cta-row">
        <a routerLink="/app" class="ot-btn-primary">Launch Process Workspace</a>
        <a routerLink="/resources/sample-analysis" class="ot-btn-ghost">Inspect Synthetic Sample</a>
      </div>
    </section>

    <section class="ot-cards">
      <article class="ot-dark-card">
        <h3>Quarantine-to-Approved Ingestion</h3>
        <p>Server-generated keys, signature sniffing, XXE-safe XML checks, column/row bounds, and immutable dataset versions.</p>
      </article>
      <article class="ot-dark-card">
        <h3>Reproducible Analytics</h3>
        <p>Versioned <code class="ot-mono">opstrail-analytics</code> package with deterministic tie-breakers, open-case protection, and full lineage.</p>
      </article>
      <article class="ot-dark-card">
        <h3>Gated AI &amp; Risk Safety</h3>
        <p>Delay-risk prediction, SimPy queue simulation, and grounded AI remain strictly disabled until evaluation and safety gates pass.</p>
      </article>
    </section>
  `,
  styles: [`
    .ot-hero { max-width: 780px; padding: 2rem 0 2.5rem; }
    .ot-eyebrow { color: var(--ot-cyan-400); text-transform: uppercase; letter-spacing: 0.08em; font-size: 0.78rem; font-weight: 700; margin-bottom: 0.75rem; }
    h1 { font-size: clamp(2.2rem, 5vw, 3.4rem); line-height: 1.08; margin: 0 0 1rem; color: #ffffff; }
    .ot-grad { background: linear-gradient(90deg, var(--ot-cyan-400), var(--ot-blue-500), var(--ot-violet-500)); -webkit-background-clip: text; color: transparent; }
    .ot-lead { font-size: 1.1rem; line-height: 1.6; color: #c7d4ec; margin: 0 0 1.75rem; }
    .ot-cta-row { display: flex; flex-wrap: wrap; gap: 0.85rem; }
    .ot-btn-primary {
      background: linear-gradient(90deg, var(--ot-cyan-400), var(--ot-blue-500));
      color: var(--ot-navy-950); padding: 0.75rem 1.35rem; border-radius: 999px; font-weight: 700; text-decoration: none;
    }
    .ot-btn-ghost {
      border: 1px solid rgba(255, 255, 255, 0.28); color: #ffffff; padding: 0.75rem 1.35rem; border-radius: 999px; font-weight: 600; text-decoration: none;
    }
    .ot-cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 1rem; margin-top: 1rem; }
    .ot-dark-card {
      background: rgba(24, 39, 70, 0.6); border: 1px solid rgba(255, 255, 255, 0.14); border-radius: 14px; padding: 1.25rem;
    }
    .ot-dark-card h3 { margin: 0 0 0.4rem; color: #ffffff; }
    .ot-dark-card p { margin: 0; color: #b7c6e4; font-size: 0.92rem; line-height: 1.5; }
  `],
})
export class LandingPageComponent {}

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
          <h3>{{ m['label'] }}</h3>
          <p>{{ m['formula'] }}</p>
          <small>Population: {{ m['period_basis'] }}</small>
        </article>
      }
    </div>
  `,
  styles: [`
    .ot-sub { color: #b7c6e4; margin-bottom: 1.5rem; }
    .ot-gloss-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(290px, 1fr)); gap: 1rem; }
    .ot-gloss-card { background: rgba(24, 39, 70, 0.65); border: 1px solid rgba(255, 255, 255, 0.14); border-radius: 12px; padding: 1rem; }
    .ot-gloss-head { display: flex; justify-content: space-between; font-size: 0.8rem; color: var(--ot-cyan-400); }
    .ot-gloss-card h3 { margin: 0.35rem 0; color: #fff; font-size: 1rem; }
    .ot-gloss-card p { color: #d3def4; font-size: 0.88rem; margin: 0 0 0.45rem; }
    .ot-gloss-card small { color: #9db0cf; }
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
    body: 'OpsTrail AI ingests raw CSV and XES event logs into immutable canonical Parquet/CSV.gz versions, computes governed M01–M17 metrics, discovers directly-follows graphs and variants, and pairs every finding with verifiable case/event lineage.',
  },
  'how-it-works': {
    title: 'How OpsTrail AI Works',
    subtitle: 'Quarantine -> Pandera Validation -> Immutable Parquet -> DuckDB Analytics -> Evidence-Linked Actions.',
    body: '1) Upload CSV or XES into an isolated quarantine zone. 2) Map case, activity, timestamp, queue, and optional SLA semantics. 3) Review Pandera validation & quality diagnostics. 4) Launch reproducible background/inline analysis runs and convert statistical findings into audited improvements.',
  },
  'use-cases/it-service-desk': {
    title: 'Use Case: IT Incident & Service Desk Intelligence',
    subtitle: 'Pinpoint ping-pong escalations, triage bottlenecks, and reopen loops without guessing causation.',
    body: 'Compare P90 cycle times across resolver queues and handoff bands with bootstrap confidence intervals and sample-size guards (n >= 30), then track before-and-after intervention reviews transparently.',
  },
  'resources/sample-analysis': {
    title: 'Synthetic Sample Analysis & Fixtures',
    subtitle: '100% synthetic IT incident benchmarks included for instant safe demonstration.',
    body: 'OpsTrail AI includes synthetic baseline and follow-up incident CSV fixtures under data/samples/ with zero customer data. Open the workspace and click Seed Synthetic Demo Showcase to run an end-to-end sample.',
  },
  'resources/event-log-guide': {
    title: 'Event Log Preparation Guide (CSV & XES)',
    subtitle: 'Required columns, optional lifecycle semantics, and strict SLA prerequisites.',
    body: 'Every log requires Case ID, Activity, and Timestamp. Adding Queue, Resource (automatically HMAC-pseudonymised), Priority, Created At, Due At, SLA Policy ID, Calendar ID, and Lifecycle pairs unlocks handoff, queue residence, active processing time, and SLA adherence metrics.',
  },
  trust: {
    title: 'Trust, Security & Privacy Architecture',
    subtitle: 'Fail-closed workspace isolation, zero silent data egress, and redacting telemetry.',
    body: 'Uploads never execute XML entities (defusedxml) or use client filenames as storage keys. Case IDs are HMAC-pseudonymised, CSV exports escape spreadsheet formulas, logs scrub emails/Bearer tokens/API keys, and external AI calls occur only when explicitly opted in via hybrid_byok or loopback Ollama.',
  },
  about: {
    title: 'About OpsTrail AI (Proof of Concept)',
    subtitle: 'Developed by Parth Ahuja • All rights limited to the developer • POC only, not a final production release.',
    body: 'OpsTrail AI was designed and engineered by Parth Ahuja as an advanced process-intelligence Proof of Concept combining Angular 21, FastAPI modular monolith boundaries, Pandera + DuckDB data engineering, controlled LangGraph workflows, and zero-cost/free-tier deployability.',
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
    body: 'This software is a technical Proof of Concept created by Parth Ahuja and is not a final warranted commercial product. Third-party library notices—including the optional PM4Py AGPL-3.0-or-later review gate—are documented in docs/licensing/THIRD_PARTY_NOTICES.md.',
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
    .ot-info { max-width: 820px; }
    .ot-lead { color: #c7d4ec; font-size: 1.05rem; }
    .ot-dark-card { background: rgba(24, 39, 70, 0.6); border: 1px solid rgba(255, 255, 255, 0.15); border-radius: 14px; padding: 1.35rem; color: #dde7fb; line-height: 1.6; }
    .ot-link { color: var(--ot-cyan-400); font-weight: 700; text-decoration: none; }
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
