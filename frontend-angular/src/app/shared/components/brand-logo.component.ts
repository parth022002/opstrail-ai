import { CommonModule } from '@angular/common';
import { Component, Input } from '@angular/core';

let nextLogoId = 1;

@Component({
  selector: 'ot-brand-logo',
  standalone: true,
  imports: [CommonModule],
  template: `
    <span class="ot-logo-lockup" [class.ot-logo-light]="variant === 'light'" [class.ot-logo-compact]="compact">
      <svg
        class="ot-logo-emblem"
        [attr.width]="compact ? 34 : 42"
        [attr.height]="compact ? 34 : 42"
        viewBox="0 0 120 120"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        aria-hidden="true"
      >
        <defs>
          <linearGradient [id]="gradMain" x1="16" y1="14" x2="104" y2="106" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stop-color="#2CEAA3" />
            <stop offset="48%" stop-color="#18D2EA" />
            <stop offset="100%" stop-color="#9D7BFF" />
          </linearGradient>
          <linearGradient [id]="gradSwoosh" x1="20" y1="88" x2="104" y2="54" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stop-color="#FF9F43" />
            <stop offset="52%" stop-color="#18D2EA" />
            <stop offset="100%" stop-color="#2CEAA3" />
          </linearGradient>
          <linearGradient [id]="gradBars" x1="34" y1="60" x2="60" y2="86" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stop-color="#3E8CFF" />
            <stop offset="100%" stop-color="#9D7BFF" />
          </linearGradient>
        </defs>

        <!-- Hexagon frame (open bottom-right for kinetic arrow sweep) -->
        <path
          d="M 88 86 L 60 102 L 24 81 L 24 39 L 60 18 L 96 39 L 96 63"
          [attr.stroke]="'url(#' + gradMain + ')'"
          stroke-width="6.5"
          stroke-linecap="round"
          stroke-linejoin="round"
        />

        <!-- Ascending telemetry bars -->
        <rect x="35" y="70" width="6.5" height="11" rx="2" [attr.fill]="'url(#' + gradBars + ')'" />
        <rect x="44.5" y="64" width="6.5" height="17" rx="2" [attr.fill]="'url(#' + gradBars + ')'" />
        <rect x="54" y="57" width="6.5" height="24" rx="2" [attr.fill]="'url(#' + gradBars + ')'" />

        <!-- Directly-follows process trail path & nodes -->
        <path
          d="M 41 40 H 59 Q 66 40 66 47 V 53 Q 66 57 72 57 H 78 Q 84 57 84 63 V 68 Q 84 74 77 74 H 74"
          [attr.stroke]="'url(#' + gradMain + ')'"
          stroke-width="5.2"
          stroke-linecap="round"
          stroke-linejoin="round"
        />
        <circle cx="38" cy="40" r="6.8" stroke="#2CEAA3" stroke-width="4.2" [attr.fill]="variant === 'light' ? '#F6F8FC' : '#060814'" />
        <circle cx="66" cy="56" r="6.2" [attr.stroke]="'url(#' + gradMain + ')'" stroke-width="4" [attr.fill]="variant === 'light' ? '#F6F8FC' : '#060814'" />
        <circle cx="71" cy="76" r="6.5" [attr.stroke]="'url(#' + gradMain + ')'" stroke-width="4" [attr.fill]="variant === 'light' ? '#F6F8FC' : '#060814'" />

        <!-- Subtle animated pulse along the trail -->
        <circle class="ot-logo-pulse" cx="66" cy="56" r="2.6" fill="#2CEAA3" />

        <!-- AI Sparkle stars -->
        <path
          d="M 75 27 L 76.7 32.3 L 82 34 L 76.7 35.7 L 75 41 L 73.3 35.7 L 68 34 L 73.3 32.3 Z"
          [attr.fill]="variant === 'light' ? '#0B69D4' : '#E5ECFF'"
        />
        <path
          d="M 86 38 L 87.1 41.4 L 90.5 42.5 L 87.1 43.6 L 86 47 L 84.9 43.6 L 81.5 42.5 L 84.9 41.4 Z"
          [attr.fill]="variant === 'light' ? '#FF9F43' : '#C7B6FF'"
        />

        <!-- Orbital growth sweep arrow -->
        <path
          d="M 16 74 C 34 102, 76 102, 102 64"
          [attr.stroke]="'url(#' + gradSwoosh + ')'"
          stroke-width="6.5"
          stroke-linecap="round"
        />
        <path d="M 94 58 L 109 53 L 106 70 Z" fill="#2CEAA3" />
      </svg>

      <span class="ot-logo-text">
        <span class="ot-logo-title">
          <span class="ot-word-opstrail">OpsTrail</span><span class="ot-word-ai">AI</span>
        </span>
        @if (!compact) {
          <span class="ot-logo-sub">
            <span class="ot-sub-rule"></span>
            <span>PROCESS INTELLIGENCE</span>
            <span class="ot-sub-rule"></span>
          </span>
        }
      </span>
    </span>
  `,
  styles: [`
    :host { display: inline-flex; align-items: center; }
    .ot-logo-lockup {
      display: inline-flex;
      align-items: center;
      gap: 0.65rem;
      user-select: none;
      line-height: 1;
    }
    .ot-logo-emblem {
      flex-shrink: 0;
      filter: drop-shadow(0 0 10px rgba(34, 243, 240, 0.25));
      transition: transform 240ms ease;
    }
    .ot-logo-lockup:hover .ot-logo-emblem {
      transform: scale(1.04);
    }
    .ot-logo-pulse {
      animation: otLogoPulse 2.8s ease-in-out infinite;
    }
    .ot-logo-text {
      display: inline-flex;
      flex-direction: column;
      gap: 0.22rem;
    }
    .ot-logo-title {
      font-family: var(--ot-font-display);
      font-weight: 700;
      font-size: 1.32rem;
      letter-spacing: -0.025em;
      display: inline-flex;
      align-items: baseline;
      gap: 0.22rem;
    }
    .ot-logo-compact .ot-logo-title {
      font-size: 1.15rem;
    }
    .ot-word-opstrail { color: #f8fbff; }
    .ot-logo-light .ot-word-opstrail { color: #0a1536; }
    .ot-word-ai {
      color: #22e6f0;
      font-weight: 800;
    }
    .ot-logo-light .ot-word-ai { color: #087f96; }
    .ot-logo-sub {
      display: inline-flex;
      align-items: center;
      gap: 0.4rem;
      font-size: 0.56rem;
      font-weight: 600;
      letter-spacing: 0.22em;
      color: #b7c9ea;
    }
    .ot-logo-light .ot-logo-sub { color: #475b7c; }
    .ot-sub-rule {
      display: inline-block;
      width: 14px;
      height: 1.5px;
      background: linear-gradient(90deg, #22e6f0, #7b4cf4);
      border-radius: 2px;
      opacity: 0.85;
    }
    @keyframes otLogoPulse {
      0%, 100% { opacity: 0.45; }
      50% { opacity: 1; }
    }
  `],
})
export class OpsTrailLogoComponent {
  @Input() variant: 'dark' | 'light' = 'dark';
  @Input() compact = false;

  private readonly uid = `ot-logo-${nextLogoId++}`;
  protected readonly gradMain = `${this.uid}-main`;
  protected readonly gradSwoosh = `${this.uid}-swoosh`;
  protected readonly gradBars = `${this.uid}-bars`;
}
