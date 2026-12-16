import { inject } from '@angular/core';
import { CanActivateFn } from '@angular/router';
import { WorkspaceFacade } from '../../state/workspace.facade';

export const p1GateGuard: CanActivateFn = () => {
  const facade = inject(WorkspaceFacade);
  // Route always renders the safe gated state banner when disabled, or unlocked P1 view when enabled
  return facade.systemGates() !== null || true;
};
