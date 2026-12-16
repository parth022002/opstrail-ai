import { Component, inject } from '@angular/core';
import { RouterModule } from '@angular/router';
import { OpsTrailThemeService } from '../core/theme/theme.service';
import { OpsTrailLogoComponent } from '../shared/components/brand-logo.component';
import { OpsTrailIconComponent } from '../shared/components/ot-icon.component';
import { ProjectRagChatbotComponent } from '../shared/components/project-rag-chatbot.component';

@Component({
  selector: 'ot-marketing-shell',
  standalone: true,
  imports: [RouterModule, OpsTrailLogoComponent, OpsTrailIconComponent, ProjectRagChatbotComponent],
  template: `
    <div class="ot-mkt-wrap ot-dark-section" [class.ot-mkt-is-light]="themeSvc.theme() === 'light'">
      <!-- GPU-composited Aurora & Process Trail Backdrop -->
      <div class="ot-aurora-backdrop" aria-hidden="true">
        <div class="ot-orb ot-orb-jade"></div>
        <div class="ot-orb ot-orb-iris"></div>
        <div class="ot-orb ot-orb-amber"></div>
        <svg class="ot-trail-bg" viewBox="0 0 1440 860" preserveAspectRatio="xMidYMid slice" fill="none">
          <defs>
            <linearGradient id="otBgLine1" x1="0%" y1="0%" x2="100%" y2="0%">
              <stop offset="0%" stop-color="#2CEAA3" stop-opacity="0" />
              <stop offset="50%" stop-color="#18D2EA" stop-opacity="0.38" />
              <stop offset="100%" stop-color="#9D7BFF" stop-opacity="0" />
            </linearGradient>
            <linearGradient id="otBgLine2" x1="0%" y1="100%" x2="100%" y2="0%">
              <stop offset="0%" stop-color="#FF9F43" stop-opacity="0" />
              <stop offset="50%" stop-color="#3E8CFF" stop-opacity="0.3" />
              <stop offset="100%" stop-color="#2CEAA3" stop-opacity="0" />
            </linearGradient>
          </defs>
          <path
            class="ot-flow-path"
            d="M -60 220 C 260 110, 480 340, 760 210 C 1020 90, 1220 260, 1520 140"
            stroke="url(#otBgLine1)"
            stroke-width="1.8"
            stroke-dasharray="10 14"
          />
          <path
            class="ot-flow-path ot-flow-slow"
            d="M -40 590 C 310 470, 560 720, 890 540 C 1150 400, 1300 580, 1510 460"
            stroke="url(#otBgLine2)"
            stroke-width="1.5"
            stroke-dasharray="7 16"
          />
          <circle cx="290" cy="184" r="3.5" fill="#2CEAA3" fill-opacity="0.55" />
          <circle cx="760" cy="210" r="4" fill="#18D2EA" fill-opacity="0.55" />
          <circle cx="1180" cy="185" r="3.5" fill="#9D7BFF" fill-opacity="0.5" />
          <circle cx="890" cy="540" r="4" fill="#FF9F43" fill-opacity="0.45" />
        </svg>
      </div>

      <header class="ot-mkt-header">
        <div class="ot-mkt-inner">
          <a routerLink="/" class="ot-brand" aria-label="OpsTrail AI Home">
            <ot-brand-logo [variant]="themeSvc.theme()" />
          </a>
          <nav class="ot-mkt-nav" aria-label="Primary marketing navigation">
            <a routerLink="/product" routerLinkActive="active">Product</a>
            <a routerLink="/how-it-works" routerLinkActive="active">How It Works</a>
            <a routerLink="/use-cases/it-service-desk" routerLinkActive="active">IT Service Desk</a>
            <a routerLink="/resources/sample-analysis" routerLinkActive="active">Sample Analysis</a>
            <a routerLink="/trust" routerLinkActive="active">Trust &amp; Security</a>
            <button
              type="button"
              class="ot-theme-btn"
              data-testid="theme-toggle"
              [attr.aria-label]="themeSvc.theme() === 'dark' ? 'Switch to Light theme' : 'Switch to Dark theme'"
              (click)="themeSvc.toggle()"
            >
              <ot-icon [name]="themeSvc.theme() === 'dark' ? 'sun' : 'moon'" [size]="16" />
              <span>{{ themeSvc.theme() === 'dark' ? 'Light' : 'Dark' }}</span>
            </button>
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
    .ot-mkt-wrap {
      min-height: 100vh;
      display: flex;
      flex-direction: column;
      position: relative;
      overflow-x: hidden;
      background: var(--ot-mkt-bg);
      color: var(--ot-mkt-ink);
      transition: background 240ms ease, color 200ms ease;
    }
    .ot-aurora-backdrop {
      position: fixed;
      inset: 0;
      pointer-events: none;
      z-index: 0;
      overflow: hidden;
    }
    .ot-orb {
      position: absolute;
      border-radius: 50%;
      filter: blur(92px);
      will-change: transform, opacity;
      opacity: 0.44;
    }
    .ot-mkt-is-light .ot-orb {
      opacity: 0.24;
    }
    .ot-orb-jade {
      width: 520px;
      height: 520px;
      top: -150px;
      left: -90px;
      background: radial-gradient(circle, rgba(44, 234, 163, 0.45), rgba(24, 210, 234, 0.08) 70%);
      animation: otOrbFloatA 19s ease-in-out infinite alternate;
    }
    .ot-orb-iris {
      width: 560px;
      height: 560px;
      top: 30px;
      right: -130px;
      background: radial-gradient(circle, rgba(157, 123, 255, 0.42), rgba(62, 140, 255, 0.06) 72%);
      animation: otOrbFloatB 23s ease-in-out infinite alternate;
    }
    .ot-orb-amber {
      width: 420px;
      height: 420px;
      bottom: -150px;
      left: 34%;
      background: radial-gradient(circle, rgba(255, 159, 67, 0.24), transparent 72%);
      animation: otOrbFloatA 26s ease-in-out infinite alternate-reverse;
    }
    .ot-trail-bg {
      position: absolute;
      inset: 0;
      width: 100%;
      height: 100%;
      opacity: 0.78;
    }
    .ot-mkt-is-light .ot-trail-bg {
      opacity: 0.48;
    }
    .ot-flow-path {
      animation: otFlowDash 26s linear infinite;
    }
    .ot-flow-slow {
      animation-duration: 36s;
      animation-direction: reverse;
    }
    @keyframes otOrbFloatA {
      0% { transform: translate3d(0, 0, 0) scale(1); }
      100% { transform: translate3d(55px, 38px, 0) scale(1.08); }
    }
    @keyframes otOrbFloatB {
      0% { transform: translate3d(0, 0, 0) scale(1); }
      100% { transform: translate3d(-60px, 46px, 0) scale(1.1); }
    }
    @keyframes otFlowDash {
      to { stroke-dashoffset: -360; }
    }
    .ot-mkt-header {
      position: sticky;
      top: 0;
      z-index: 20;
      background: var(--ot-mkt-header);
      border-bottom: 1px solid var(--ot-mkt-card-border);
      backdrop-filter: blur(14px);
    }
    .ot-mkt-inner, .ot-mkt-footer-inner {
      max-width: 1240px;
      margin: 0 auto;
      padding: 0.85rem 1.5rem;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 1rem;
    }
    .ot-brand { text-decoration: none; display: inline-flex; align-items: center; }
    .ot-mkt-nav { display: flex; flex-wrap: wrap; gap: 1rem; align-items: center; }
    .ot-mkt-nav a {
      color: var(--ot-mkt-ink-soft);
      text-decoration: none;
      font-size: 0.9rem;
      font-weight: 500;
      transition: color 160ms ease;
    }
    .ot-mkt-nav a:hover { color: var(--ot-mkt-ink); }
    .ot-mkt-nav a.active { color: var(--ot-mkt-accent); font-weight: 600; }
    .ot-theme-btn {
      display: inline-flex;
      align-items: center;
      gap: 0.35rem;
      background: var(--ot-mkt-card);
      color: var(--ot-mkt-ink);
      border: 1px solid var(--ot-mkt-card-border);
      border-radius: 999px;
      padding: 0.42rem 0.8rem;
      font-size: 0.8rem;
      font-weight: 600;
      cursor: pointer;
      transition: transform 150ms ease, border-color 150ms ease;
    }
    .ot-theme-btn:hover {
      transform: translateY(-1px);
      border-color: var(--ot-jade-400);
    }
    .ot-cta-btn {
      background: linear-gradient(100deg, #2CEAA3, #18D2EA, #9D7BFF);
      color: #050919 !important;
      padding: 0.55rem 1.2rem;
      border-radius: 999px;
      font-weight: 700 !important;
      box-shadow: 0 6px 20px rgba(44, 234, 163, 0.24);
      transition: transform 160ms ease, filter 160ms ease !important;
    }
    .ot-cta-btn:hover {
      transform: translateY(-1px);
      filter: brightness(1.06);
    }
    .ot-mkt-main {
      position: relative;
      z-index: 1;
      flex: 1;
      max-width: 1240px;
      width: 100%;
      margin: 0 auto;
      padding: 2.5rem 1.5rem 3.5rem;
    }
    .ot-mkt-footer {
      position: relative;
      z-index: 1;
      background: var(--ot-mkt-header);
      border-top: 1px solid var(--ot-mkt-card-border);
      font-size: 0.85rem;
      color: var(--ot-mkt-ink-soft);
    }
    .ot-poc-notice {
      margin-top: 0.35rem;
      font-size: 0.78rem;
      color: var(--ot-mkt-ink-muted);
    }
    .ot-mkt-links { display: flex; flex-wrap: wrap; gap: 1rem; }
    .ot-mkt-links a { color: var(--ot-mkt-ink-soft); text-decoration: none; }
    .ot-mkt-links a:hover { color: var(--ot-mkt-accent); }
  `],
})
export class MarketingShellComponent {
  protected readonly themeSvc = inject(OpsTrailThemeService);
}
