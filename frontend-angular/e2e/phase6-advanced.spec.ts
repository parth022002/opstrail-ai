import { expect, test } from '@playwright/test';

function buildPhase6Csv(): Buffer {
  const lines = [
    'case_id,activity,timestamp,queue,priority,created_at,due_at,resolved_at',
  ];
  for (let i = 1; i <= 72; i++) {
    const cid = `PH6-E2E-${i}`;
    const slow = i % 2 === 0;
    const day = String(1 + Math.floor((i - 1) / 3)).padStart(2, '0');
    lines.push(`${cid},Ticket Created,2026-09-${day}T00:00:00Z,Service Desk,P1,2026-09-${day}T00:00:00Z,2026-09-${day}T08:00:00Z,2026-09-${day}T${slow ? '14' : '03'}:00:00Z`);
    if (slow) {
      lines.push(`${cid},Assigned,2026-09-${day}T01:30:00Z,Network Team,P1,2026-09-${day}T00:00:00Z,2026-09-${day}T08:00:00Z,2026-09-${day}T14:00:00Z`);
      lines.push(`${cid},Assigned,2026-09-${day}T05:00:00Z,Service Desk,P1,2026-09-${day}T00:00:00Z,2026-09-${day}T08:00:00Z,2026-09-${day}T14:00:00Z`);
    }
    lines.push(`${cid},Resolved,2026-09-${day}T${slow ? '14' : '03'}:00:00Z,Service Desk,P1,2026-09-${day}T00:00:00Z,2026-09-${day}T08:00:00Z,2026-09-${day}T${slow ? '14' : '03'}:00:00Z`);
  }
  return Buffer.from(lines.join('\n'), 'utf-8');
}

test('Phase 6 workbench: delay-risk train & rollback, SimPy simulation, and approved SOP knowledge search', async ({ page }) => {
  const gatesRes = await page.request.get('http://127.0.0.1:8000/api/v1/system/gates');
  const gatesJson = await gatesRes.json();
  test.skip(
    !gatesJson.gates.delay_risk_prediction || !gatesJson.gates.scenario_simulation,
    'Run with FEATURE_DELAY_RISK=true and FEATURE_SCENARIO_SIMULATION=true for Phase 6 browser E2E.'
  );

  await page.goto('/app');
  await page.getByLabel('Workspace Name').fill('Phase 6 Browser E2E Workspace');
  await page.getByRole('button', { name: 'Create Workspace' }).click();
  await expect(page.getByText('Workspace created cleanly.')).toBeVisible();

  await page.locator('input[type="file"]').setInputFiles({
    name: 'phase6_browser.csv',
    mimeType: 'text/csv',
    buffer: buildPhase6Csv(),
  });
  await page.getByTestId('upload-dataset-btn').click();
  await expect(page).toHaveURL(/\/app\/datasets\/.+\/readiness/);
  await page.getByTestId('save-mapping-btn').click();
  await expect(page.getByText(/Zone: approved/i)).toBeVisible();
  await page.getByTestId('launch-run-btn').click();
  await expect(page).toHaveURL(/\/app\/analysis\/.+\/overview/);

  await page.getByRole('link', { name: /AI Copilot & Gates/i }).click();
  await expect(page).toHaveURL(/\/app\/advanced\/risk-scenarios\?runId=/);

  // 1. Prediction train + rollback
  const predPanel = page.getByTestId('prediction-panel');
  await expect(predPanel).toBeVisible();
  await predPanel.getByRole('button', { name: /Train & Evaluate Delay-Risk Model/i }).click();
  await expect(predPanel.getByText(/PASSED \(0 leaks\)/i)).toBeVisible({ timeout: 20000 });
  await predPanel.getByRole('button', { name: /Rollback \/ Disable Model/i }).click();
  await expect(predPanel.getByText('disabled')).toBeVisible({ timeout: 10000 });

  // 2. SimPy simulation
  const simPanel = page.getByTestId('simulation-panel');
  await expect(simPanel).toBeVisible();
  await simPanel.getByRole('button', { name: /Run SimPy Queue Simulation/i }).click();
  await expect(simPanel.getByText('Simulated estimate').last()).toBeVisible({ timeout: 15000 });

  // 3. Approved SOP knowledge library
  const kbPanel = page.getByTestId('knowledge-panel');
  await expect(kbPanel).toBeVisible();
  await kbPanel.getByLabel('Runbook Title').fill('Escalation Triage Runbook');
  await kbPanel.getByLabel(/SOP Content/i).fill('Require Network L1 diagnostics before ping-pong handoff.');
  await kbPanel.getByRole('button', { name: 'Save Draft SOP' }).click();
  await expect(kbPanel.getByRole('button', { name: 'Approve SOP' })).toBeVisible({ timeout: 10000 });
  await kbPanel.getByRole('button', { name: 'Approve SOP' }).click();
  await expect(kbPanel.getByText('Indexed for Copilot')).toBeVisible({ timeout: 10000 });
  await kbPanel.getByRole('button', { name: 'Search Approved SOPs' }).click();
  await expect(kbPanel.getByText(/DOC:/i)).toBeVisible({ timeout: 10000 });
});
