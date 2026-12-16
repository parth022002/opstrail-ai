import { Component, input } from '@angular/core';

@Component({
  selector: 'ot-status-badge',
  standalone: true,
  template: `
    <span class="ot-pill" [class]="pillClass()" [attr.aria-label]="'Status: ' + label()">
      {{ label() }}
    </span>
  `,
})
export class StatusBadgeComponent {
  readonly status = input.required<string>();
  readonly customLabel = input<string | null>(null);

  protected label(): string {
    if (this.customLabel()) {
      return this.customLabel() as string;
    }
    return this.status().replaceAll('_', ' ');
  }

  protected pillClass(): string {
    const s = this.status().toLowerCase();
    if (['succeeded', 'ready', 'approved', 'completed', 'reviewed', 'closed', 'ok'].includes(s)) {
      return 'ot-pill ot-pill--ok';
    }
    if (['succeeded_with_warnings', 'ready_with_caveats', 'quarantine', 'review_due', 'in_progress'].includes(s)) {
      return 'ot-pill ot-pill--warn';
    }
    if (['failed', 'not_analysable', 'needs_correction', 'cancelled', 'unavailable', 'error'].includes(s)) {
      return 'ot-pill ot-pill--bad';
    }
    if (s === 'observed') return 'ot-pill ot-pill--observed';
    if (s === 'computed') return 'ot-pill ot-pill--computed';
    if (s === 'predicted') return 'ot-pill ot-pill--predicted';
    if (s === 'simulated' || s === 'simulated estimate') return 'ot-pill ot-pill--simulated';
    if (s === 'gated') return 'ot-pill ot-pill--gated';
    return 'ot-pill ot-pill--info';
  }
}
