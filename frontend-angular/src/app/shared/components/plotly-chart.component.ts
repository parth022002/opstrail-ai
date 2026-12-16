import {
  AfterViewInit,
  Component,
  ElementRef,
  OnChanges,
  OnDestroy,
  SimpleChanges,
  ViewChild,
  effect,
  inject,
  input,
} from '@angular/core';
import { OpsTrailThemeService } from '../../core/theme/theme.service';

@Component({
  selector: 'ot-plotly-chart',
  standalone: true,
  template: `
    <figure class="ot-chart-frame">
      <div #plotContainer class="ot-chart-canvas" [attr.aria-label]="ariaLabel()"></div>
      @if (caption()) {
        <figcaption class="ot-chart-caption">{{ caption() }}</figcaption>
      }
    </figure>
  `,
  styles: [`
    .ot-chart-frame { margin: 0; }
    .ot-chart-canvas { width: 100%; min-height: 270px; }
    .ot-chart-caption {
      margin-top: 0.4rem;
      font-size: 0.78rem;
      color: var(--ot-ink-secondary);
    }
  `],
})
export class PlotlyChartComponent implements AfterViewInit, OnChanges, OnDestroy {
  @ViewChild('plotContainer', { static: true }) plotContainer?: ElementRef<HTMLDivElement>;
  private readonly themeSvc = inject(OpsTrailThemeService);

  readonly traces = input.required<ReadonlyArray<Record<string, unknown>>>();
  readonly layout = input<Record<string, unknown>>({});
  readonly ariaLabel = input<string>('Process analytics chart');
  readonly caption = input<string>('');

  private plotlyRef: typeof import('plotly.js-dist-min')['default'] | null = null;
  private initialized = false;

  constructor() {
    effect(() => {
      this.themeSvc.theme();
      if (this.initialized) {
        void this.renderChart();
      }
    });
  }

  async ngAfterViewInit(): Promise<void> {
    this.initialized = true;
    await this.renderChart();
  }

  async ngOnChanges(_changes: SimpleChanges): Promise<void> {
    if (this.initialized) {
      await this.renderChart();
    }
  }

  ngOnDestroy(): void {
    if (this.plotlyRef && this.plotContainer) {
      this.plotlyRef.purge(this.plotContainer.nativeElement);
    }
  }

  private async renderChart(): Promise<void> {
    if (!this.plotContainer) return;
    if (!this.plotlyRef) {
      const mod = await import('plotly.js-dist-min');
      this.plotlyRef = mod.default;
    }
    const isDark = this.themeSvc.theme() === 'dark';
    const fontColor = isDark ? '#DCE8FF' : '#0A1633';
    const gridColor = isDark ? 'rgba(130, 165, 232, 0.16)' : '#E4ECF7';
    const inputLayout = this.layout();
    const xAxis = { gridcolor: gridColor, ...((inputLayout['xaxis'] as Record<string, unknown> | undefined) ?? {}) };
    const yAxis = { gridcolor: gridColor, ...((inputLayout['yaxis'] as Record<string, unknown> | undefined) ?? {}) };
    const mergedLayout: Record<string, unknown> = {
      paper_bgcolor: 'transparent',
      plot_bgcolor: 'transparent',
      margin: { t: 20, r: 16, b: 40, l: 48 },
      font: { family: 'Inter, system-ui, sans-serif', color: fontColor, size: 12 },
      ...inputLayout,
      xaxis: xAxis,
      yaxis: yAxis,
    };
    await this.plotlyRef.react(
      this.plotContainer.nativeElement,
      [...this.traces()],
      mergedLayout,
      { responsive: true, displayModeBar: false }
    );
  }
}
