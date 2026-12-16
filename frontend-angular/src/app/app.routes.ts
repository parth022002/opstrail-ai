import { Routes } from '@angular/router';
import { p1GateGuard } from './core/guards/p1-gate.guard';
import { AppShellComponent } from './layout/app-shell.component';
import { MarketingShellComponent } from './layout/marketing-shell.component';

export const routes: Routes = [
  {
    path: '',
    component: MarketingShellComponent,
    children: [
      {
        path: '',
        loadComponent: () =>
          import('./features/marketing/marketing-pages.component').then((m) => m.LandingPageComponent),
      },
      {
        path: 'resources/metrics-glossary',
        loadComponent: () =>
          import('./features/marketing/marketing-pages.component').then((m) => m.MetricsGlossaryPageComponent),
      },
      {
        path: 'product',
        loadComponent: () =>
          import('./features/marketing/marketing-pages.component').then((m) => m.StaticInfoPageComponent),
      },
      {
        path: 'how-it-works',
        loadComponent: () =>
          import('./features/marketing/marketing-pages.component').then((m) => m.StaticInfoPageComponent),
      },
      {
        path: 'use-cases/it-service-desk',
        loadComponent: () =>
          import('./features/marketing/marketing-pages.component').then((m) => m.StaticInfoPageComponent),
      },
      {
        path: 'resources/sample-analysis',
        loadComponent: () =>
          import('./features/marketing/marketing-pages.component').then((m) => m.StaticInfoPageComponent),
      },
      {
        path: 'resources/event-log-guide',
        loadComponent: () =>
          import('./features/marketing/marketing-pages.component').then((m) => m.StaticInfoPageComponent),
      },
      {
        path: 'trust',
        loadComponent: () =>
          import('./features/marketing/marketing-pages.component').then((m) => m.StaticInfoPageComponent),
      },
      {
        path: 'about',
        loadComponent: () =>
          import('./features/marketing/marketing-pages.component').then((m) => m.StaticInfoPageComponent),
      },
      {
        path: 'contact',
        loadComponent: () =>
          import('./features/marketing/marketing-pages.component').then((m) => m.StaticInfoPageComponent),
      },
      {
        path: 'privacy',
        loadComponent: () =>
          import('./features/marketing/marketing-pages.component').then((m) => m.StaticInfoPageComponent),
      },
      {
        path: 'terms',
        loadComponent: () =>
          import('./features/marketing/marketing-pages.component').then((m) => m.StaticInfoPageComponent),
      },
    ],
  },
  {
    path: 'app',
    component: AppShellComponent,
    children: [
      {
        path: '',
        loadComponent: () =>
          import('./features/workspaces/workspace-home.component').then((m) => m.WorkspaceHomeComponent),
      },
      {
        path: 'datasets/:id/readiness',
        loadComponent: () =>
          import('./features/datasets/dataset-readiness.component').then((m) => m.DatasetReadinessComponent),
      },
      {
        path: 'analysis',
        loadComponent: () =>
          import('./features/dashboard/analysis-runs-list.component').then((m) => m.AnalysisRunsListComponent),
      },
      {
        path: 'analysis/:runId/overview',
        loadComponent: () =>
          import('./features/process-discovery/run-overview.component').then((m) => m.RunOverviewComponent),
      },
      {
        path: 'analysis/:runId/operations',
        loadComponent: () =>
          import('./features/dashboard/run-operations.component').then((m) => m.RunOperationsComponent),
      },
      {
        path: 'analysis/:runId/variants',
        loadComponent: () =>
          import('./features/process-discovery/run-variants.component').then((m) => m.RunVariantsComponent),
      },
      {
        path: 'analysis/:runId/investigations',
        loadComponent: () =>
          import('./features/investigations/run-investigations.component').then((m) => m.RunInvestigationsComponent),
      },
      {
        path: 'investigations/:id',
        loadComponent: () =>
          import('./features/investigations/finding-detail.component').then((m) => m.FindingDetailComponent),
      },
      {
        path: 'improvements',
        loadComponent: () =>
          import('./features/improvements/improvements-page.component').then((m) => m.ImprovementsPageComponent),
      },
      {
        path: 'reports',
        loadComponent: () =>
          import('./features/reports/reports-page.component').then((m) => m.ReportsPageComponent),
      },
      {
        path: 'settings',
        loadComponent: () =>
          import('./features/settings/settings-page.component').then((m) => m.SettingsPageComponent),
      },
      {
        path: 'advanced/risk-scenarios',
        canActivate: [p1GateGuard],
        loadComponent: () =>
          import('./features/dashboard/risk-scenarios.component').then((m) => m.RiskScenariosComponent),
      },
    ],
  },
  { path: '**', redirectTo: '' },
];
