import { Component, computed, input, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { StatusBadgeComponent } from './status-badge.component';

export interface ProcessNodeDto {
  id: string;
  label: string;
  event_count: number;
  case_count: number;
  start_count: number;
  end_count: number;
}

export interface ProcessEdgeDto {
  source: string;
  target: string;
  count: number;
  case_count: number;
  median_wait_hours: number;
  p90_wait_hours: number;
  is_loop: boolean;
}

@Component({
  selector: 'ot-process-map',
  standalone: true,
  imports: [CommonModule, StatusBadgeComponent],
  template: `
    <div class="ot-pm-toolbar">
      <div class="ot-pm-modes" role="group" aria-label="Process visualization mode">
        <button
          type="button"
          class="ot-tab-btn"
          [class.active]="viewMode() === 'map'"
          (click)="viewMode.set('map')"
        >
          Interactive Flow Map
        </button>
        <button
          type="button"
          class="ot-tab-btn"
          [class.active]="viewMode() === 'table'"
          (click)="viewMode.set('table')"
        >
          Accessible Transition Table ({{ edges().length }})
        </button>
      </div>
      @if (selectedEdge()) {
        <div class="ot-pm-selection">
          <strong>{{ selectedEdge()!.source }} → {{ selectedEdge()!.target }}</strong>
          <span>{{ selectedEdge()!.count }} transitions ({{ selectedEdge()!.case_count }} cases)</span>
          <span>Median wait: {{ selectedEdge()!.median_wait_hours }}h | P90: {{ selectedEdge()!.p90_wait_hours }}h</span>
          @if (selectedEdge()!.is_loop) {
            <ot-status-badge status="quarantine" customLabel="Loop / Rework Edge" />
          }
        </div>
      }
    </div>

    @if (viewMode() === 'map') {
      <div class="ot-svg-wrap" role="region" aria-label="Directly-follows process diagram">
        <svg viewBox="0 0 920 420" class="ot-svg" role="img" aria-label="Discovered incident process graph">
          <defs>
            <marker id="ot-arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
              <path d="M 0 1 L 10 5 L 0 9 z" fill="#1AD2F0" />
            </marker>
            <marker id="ot-arrow-loop" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
              <path d="M 0 1 L 10 5 L 0 9 z" fill="#FF8F4C" />
            </marker>
          </defs>

          @for (edge of positionedEdges(); track edge.id) {
            <g class="ot-edge" (click)="selectedEdge.set(edge.raw)">
              <path
                [attr.d]="edge.path"
                fill="none"
                [attr.stroke]="edge.raw.is_loop ? '#FF8F4C' : '#1AD2F0'"
                [attr.stroke-width]="edge.strokeWidth"
                [attr.stroke-dasharray]="edge.raw.is_loop ? '5 4' : null"
                [attr.marker-end]="edge.raw.is_loop ? 'url(#ot-arrow-loop)' : 'url(#ot-arrow)'"
                opacity="0.86"
              />
              <title>{{ edge.raw.source }} → {{ edge.raw.target }} ({{ edge.raw.count }} transitions, P90 {{ edge.raw.p90_wait_hours }}h)</title>
            </g>
          }

          @for (node of positionedNodes(); track node.raw.id) {
            <g [attr.transform]="'translate(' + node.x + ',' + node.y + ')'" class="ot-node">
              <rect
                width="176"
                height="60"
                rx="11"
                [attr.fill]="node.raw.start_count > 0 ? '#0B2336' : (node.raw.end_count > 0 ? '#181842' : '#0A1A32')"
                [attr.stroke]="node.raw.start_count > 0 ? '#1EE3B5' : (node.raw.end_count > 0 ? '#FF8F4C' : '#1AD2F0')"
                stroke-width="1.8"
              />
              <text x="12" y="24" font-size="12" font-weight="600" fill="#F2F6FF">{{ node.shortLabel }}</text>
              <text x="12" y="44" font-size="10.5" fill="#9CC2E8">
                {{ node.raw.case_count }} cases • {{ node.raw.event_count }} ev
              </text>
            </g>
          }
        </svg>
      </div>
    } @else {
      <div class="ot-table-wrap">
        <table class="ot-table">
          <thead>
            <tr>
              <th>From Activity</th>
              <th>To Activity</th>
              <th>Transitions</th>
              <th>Cases</th>
              <th>Median Wait (h)</th>
              <th>P90 Wait (h)</th>
              <th>Pattern</th>
            </tr>
          </thead>
          <tbody>
            @for (e of edges(); track e.source + '->' + e.target) {
              <tr>
                <td>{{ e.source }}</td>
                <td>{{ e.target }}</td>
                <td class="ot-mono">{{ e.count }}</td>
                <td class="ot-mono">{{ e.case_count }}</td>
                <td class="ot-mono">{{ e.median_wait_hours }}</td>
                <td class="ot-mono">{{ e.p90_wait_hours }}</td>
                <td>
                  @if (e.is_loop) {
                    <ot-status-badge status="quarantine" customLabel="Loop" />
                  } @else {
                    <ot-status-badge status="observed" customLabel="Forward" />
                  }
                </td>
              </tr>
            }
          </tbody>
        </table>
      </div>
    }
  `,
  styles: [`
    .ot-pm-toolbar {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 0.75rem;
      margin-bottom: 0.85rem;
    }
    .ot-pm-modes { display: inline-flex; gap: 0.5rem; }
    .ot-tab-btn {
      border: 1px solid var(--ot-border-light);
      background: var(--ot-surface-white);
      color: var(--ot-ink-primary);
      padding: 0.4rem 0.85rem;
      border-radius: 8px;
      font-weight: 600;
      font-size: 0.85rem;
      cursor: pointer;
    }
    .ot-tab-btn.active {
      background: linear-gradient(100deg, #1EE3B5, #1AD2F0);
      color: #05111C;
      border-color: transparent;
    }
    .ot-pm-selection {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 0.6rem;
      font-size: 0.82rem;
      background: var(--ot-surface-subtle);
      padding: 0.4rem 0.75rem;
      border-radius: 8px;
    }
    .ot-svg-wrap {
      border: 1px solid var(--ot-border-light);
      border-radius: 12px;
      background: var(--ot-surface-subtle);
      overflow-x: auto;
    }
    .ot-svg { width: 100%; min-width: 700px; height: auto; display: block; }
    .ot-edge { cursor: pointer; }
  `],
})
export class ProcessMapComponent {
  readonly nodes = input<ReadonlyArray<ProcessNodeDto>>([]);
  readonly edges = input<ReadonlyArray<ProcessEdgeDto>>([]);

  protected readonly viewMode = signal<'map' | 'table'>('map');
  protected readonly selectedEdge = signal<ProcessEdgeDto | null>(null);

  protected readonly positionedNodes = computed(() => {
    const list = this.nodes().slice(0, 12);
    const cols = 4;
    return list.map((raw, idx) => {
      const col = idx % cols;
      const row = Math.floor(idx / cols);
      const x = 30 + col * 224;
      const y = 30 + row * 126;
      const shortLabel = raw.label.length > 21 ? `${raw.label.slice(0, 19)}…` : raw.label;
      return { raw, x, y, cx: x + 88, cy: y + 30, shortLabel };
    });
  });

  protected readonly positionedEdges = computed(() => {
    const nodeMap = new Map(this.positionedNodes().map((n) => [n.raw.id, n]));
    const visibleEdges = this.edges().filter((e) => nodeMap.has(e.source) && nodeMap.has(e.target)).slice(0, 24);
    const maxCount = Math.max(1, ...visibleEdges.map((e) => e.count));
    return visibleEdges.map((raw, idx) => {
      const src = nodeMap.get(raw.source)!;
      const dst = nodeMap.get(raw.target)!;
      const path =
        src === dst
          ? `M ${src.cx - 18} ${src.y} C ${src.cx - 35} ${src.y - 34}, ${src.cx + 35} ${src.y - 34}, ${src.cx + 18} ${src.y}`
          : `M ${src.cx} ${src.cy} Q ${(src.cx + dst.cx) / 2} ${(src.cy + dst.cy) / 2 - (idx % 2 === 0 ? 22 : -22)} ${dst.cx} ${dst.cy}`;
      const strokeWidth = 1.4 + (raw.count / maxCount) * 3.2;
      return { id: `${raw.source}->${raw.target}-${idx}`, raw, path, strokeWidth };
    });
  });
}
