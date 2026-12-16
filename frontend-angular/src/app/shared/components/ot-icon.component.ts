import { CommonModule } from '@angular/common';
import { Component, Input } from '@angular/core';

export type OpsTrailIconName =
  | 'shield-check'
  | 'activity-pulse'
  | 'cpu-spark'
  | 'home-grid'
  | 'compass'
  | 'target'
  | 'file-seal'
  | 'sliders'
  | 'flask'
  | 'book-open'
  | 'sun'
  | 'moon'
  | 'upload-cloud'
  | 'arrow-right';

@Component({
  selector: 'ot-icon',
  standalone: true,
  imports: [CommonModule],
  template: `
    <svg
      [attr.width]="size"
      [attr.height]="size"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      stroke-width="1.85"
      stroke-linecap="round"
      stroke-linejoin="round"
      class="ot-svg-icon"
      aria-hidden="true"
    >
      @switch (name) {
        @case ('shield-check') {
          <path d="M12 2.8l7.2 3.4v5.3c0 4.9-3.1 8.4-7.2 9.7-4.1-1.3-7.2-4.8-7.2-9.7V6.2L12 2.8z" fill="currentColor" fill-opacity="0.1" />
          <path d="M9.1 12.1l2 2 3.9-4.1" />
        }
        @case ('activity-pulse') {
          <path d="M3 12h3.5l2.3-5.5 3.6 11 2.7-6.5L17 12h4" />
          <circle cx="12" cy="12" r="9.2" stroke-opacity="0.28" />
        }
        @case ('cpu-spark') {
          <rect x="6" y="6" width="12" height="12" rx="3" fill="currentColor" fill-opacity="0.1" />
          <path d="M9.5 2.5v3M14.5 2.5v3M9.5 18.5v3M14.5 18.5v3M2.5 9.5h3M2.5 14.5h3M18.5 9.5h3M18.5 14.5h3" />
          <path d="M12 8.7l.8 2.5 2.5.8-2.5.8-.8 2.5-.8-2.5-2.5-.8 2.5-.8.8-2.5z" fill="currentColor" stroke="none" />
        }
        @case ('home-grid') {
          <rect x="3.5" y="3.5" width="7" height="7" rx="2" fill="currentColor" fill-opacity="0.12" />
          <rect x="13.5" y="3.5" width="7" height="7" rx="2" />
          <rect x="3.5" y="13.5" width="7" height="7" rx="2" />
          <rect x="13.5" y="13.5" width="7" height="7" rx="2" fill="currentColor" fill-opacity="0.12" />
        }
        @case ('compass') {
          <circle cx="12" cy="12" r="9" fill="currentColor" fill-opacity="0.08" />
          <polygon points="15.6 8.4 13.7 13.7 8.4 15.6 10.3 10.3 15.6 8.4" fill="currentColor" fill-opacity="0.2" />
        }
        @case ('target') {
          <circle cx="12" cy="12" r="9" />
          <circle cx="12" cy="12" r="4.8" />
          <circle cx="12" cy="12" r="1.6" fill="currentColor" stroke="none" />
        }
        @case ('file-seal') {
          <path d="M7 3.5h6.8L18.5 8.2V19a1.5 1.5 0 0 1-1.5 1.5H7A1.5 1.5 0 0 1 5.5 19V5A1.5 1.5 0 0 1 7 3.5z" fill="currentColor" fill-opacity="0.08" />
          <path d="M13.5 3.5V8.5h5M8.5 13h7M8.5 16.5h4.5" />
        }
        @case ('sliders') {
          <path d="M4 7h16M4 17h16" />
          <circle cx="9" cy="7" r="2.2" fill="currentColor" />
          <circle cx="15" cy="17" r="2.2" fill="currentColor" />
          <path d="M4 12h16" stroke-opacity="0.45" />
        }
        @case ('flask') {
          <path d="M9.5 3.5h5M10.5 3.5v4.8L5.6 17.2A2.2 2.2 0 0 0 7.5 20.5h9a2.2 2.2 0 0 0 1.9-3.3l-4.9-8.9V3.5" fill="currentColor" fill-opacity="0.09" />
          <path d="M7.6 14.5h8.8" />
        }
        @case ('book-open') {
          <path d="M3.5 5.5A2.5 2.5 0 0 1 6 3h5.5v16H6a2.5 2.5 0 0 0-2.5 2V5.5z" />
          <path d="M20.5 5.5A2.5 2.5 0 0 0 18 3h-5.5v16H18a2.5 2.5 0 0 1 2.5 2V5.5z" />
        }
        @case ('sun') {
          <circle cx="12" cy="12" r="4.2" fill="currentColor" fill-opacity="0.2" />
          <path d="M12 2.5v2.2M12 19.3v2.2M4.9 4.9l1.6 1.6M17.5 17.5l1.6 1.6M2.5 12h2.2M19.3 12h2.2M4.9 19.1l1.6-1.6M17.5 6.5l1.6-1.6" />
        }
        @case ('moon') {
          <path d="M20.4 14.3A8.3 8.3 0 0 1 9.7 3.6a8.5 8.5 0 1 0 10.7 10.7z" fill="currentColor" fill-opacity="0.18" />
        }
        @case ('upload-cloud') {
          <path d="M7.5 18.5h9.2a4.3 4.3 0 0 0 .8-8.5 5.8 5.8 0 0 0-11.2-1.2A3.9 3.9 0 0 0 7.5 18.5z" fill="currentColor" fill-opacity="0.08" />
          <path d="M12 15V9.5M9.5 11.8L12 9.3l2.5 2.5" />
        }
        @case ('arrow-right') {
          <path d="M5 12h14M13.5 6.5L19 12l-5.5 5.5" />
        }
      }
    </svg>
  `,
  styles: [`
    :host { display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0; }
    .ot-svg-icon { display: block; }
  `],
})
export class OpsTrailIconComponent {
  @Input({ required: true }) name!: OpsTrailIconName;
  @Input() size = 18;
}
