import { Component } from '@angular/core';
import { RouterModule } from '@angular/router';
import { ProjectRagChatbotComponent } from '../shared/components/project-rag-chatbot.component';

@Component({
  selector: 'ot-marketing-shell',
  standalone: true,
  imports: [RouterModule, ProjectRagChatbotComponent],
  template: `
    <div class="ot-mkt-wrap ot-dark-section">
      <header class="ot-mkt-header">
        <div class="ot-mkt-inner">
          <a routerLink="/" class="ot-brand">
            <img src="/brand/opstrail-primary-lockup.webp" alt="OpsTrail AI" height="36" />
          </a>
          <nav class="ot-mkt-nav" aria-label="Primary marketing navigation">
            <a routerLink="/product" routerLinkActive="active">Product</a>
            <a routerLink="/how-it-works" routerLinkActive="active">How It Works</a>
            <a routerLink="/use-cases/it-service-desk" routerLinkActive="active">IT Service Desk</a>
            <a routerLink="/resources/sample-analysis" routerLinkActive="active">Sample Analysis</a>
            <a routerLink="/trust" routerLinkActive="active">Trust &amp; Security</a>
            <a routerLink="/app" class="ot-cta-btn">Open Workspace</a>
          </nav>
        </div>
      </header>

      <main class="ot-mkt-main">
        <router-outlet />
      </main>

      <footer class="ot-mkt-footer">
        <div class="ot-mkt-footer-inner">
          <div>
            <strong>OpsTrail AI</strong> — Trace Every Process. Improve Every Outcome.
            <div class="ot-poc-notice">
              Developed by Parth Ahuja &bull; All rights limited to the developer &bull; Proof of Concept (POC) only — not a final production project.
            </div>
          </div>
          <div class="ot-mkt-links">
            <a routerLink="/resources/event-log-guide">Event Log Guide</a>
            <a routerLink="/resources/metrics-glossary">Metrics Glossary</a>
            <a routerLink="/about">About</a>
            <a routerLink="/contact">Contact</a>
            <a routerLink="/privacy">Privacy</a>
            <a routerLink="/terms">Terms</a>
          </div>
        </div>
      </footer>
      <ot-project-rag-chatbot />
    </div>
  `,
  styles: [`
    .ot-mkt-wrap { min-height: 100vh; display: flex; flex-direction: column; }
    .ot-mkt-header {
      border-bottom: 1px solid rgba(255, 255, 255, 0.1);
      backdrop-filter: blur(8px);
    }
    .ot-mkt-inner, .ot-mkt-footer-inner {
      max-width: 1200px;
      margin: 0 auto;
      padding: 1rem 1.5rem;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 1rem;
    }
    .ot-mkt-nav { display: flex; flex-wrap: wrap; gap: 1rem; align-items: center; }
    .ot-mkt-nav a {
      color: #d6e0f5;
      text-decoration: none;
      font-size: 0.92rem;
      font-weight: 500;
    }
    .ot-mkt-nav a.active { color: var(--ot-cyan-400); }
    .ot-cta-btn {
      background: linear-gradient(90deg, var(--ot-cyan-400), var(--ot-blue-500));
      color: var(--ot-navy-950) !important;
      padding: 0.5rem 1rem;
      border-radius: 999px;
      font-weight: 700 !important;
    }
    .ot-mkt-main { flex: 1; max-width: 1200px; width: 100%; margin: 0 auto; padding: 2.5rem 1.5rem; }
    .ot-mkt-footer {
      border-top: 1px solid rgba(255, 255, 255, 0.1);
      font-size: 0.85rem;
      color: #a9b8d4;
    }
    .ot-poc-notice {
      margin-top: 0.35rem;
      font-size: 0.78rem;
      color: #8ea3c7;
    }
    .ot-mkt-links { display: flex; flex-wrap: wrap; gap: 1rem; }
    .ot-mkt-links a { color: #a9b8d4; text-decoration: none; }
  `],
})
export class MarketingShellComponent {}
