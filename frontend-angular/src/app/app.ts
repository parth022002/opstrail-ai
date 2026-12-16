import { Component, inject } from '@angular/core';
import { RouterOutlet } from '@angular/router';
import { OpsTrailThemeService } from './core/theme/theme.service';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [RouterOutlet],
  templateUrl: './app.html',
  styleUrl: './app.scss',
})
export class App {
  protected readonly themeSvc = inject(OpsTrailThemeService);
}
