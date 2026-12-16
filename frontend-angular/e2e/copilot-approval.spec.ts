import { expect, test } from '@playwright/test';

function buildCopilotCsv(): Buffer {
  const lines = [
    'case_id,activity,timestamp,queue,priority,created_at,due_at,resolved_at',
  ];
  for (let i = 1; i <= 14; i++) {
    const cid = `INC-COP-${i}`;
    const pingPong = i <= 7;
    const day = String(10 + i).padStart(2, '0');
    lines.push(`${cid},Ticket Created,2026-08-${day}T00:00:00Z,Service Desk,P2,2026-08-${day}T00:00:00Z,2026-08-${day}T12:00:00Z,2026-08-${day}T09:00:00Z`);
    if (pingPong) {
      lines.push(`${cid},Assigned,2026-08-${day}T01:00:00Z,Database Team,P2,2026-08-${day}T00:00:00Z,2026-08-${day}T12:00:00Z,2026-08-${day}T09:00:00Z`);
      lines.push(`${cid},Assigned,2026-08-${day}T03:00:00Z,Service Desk,P2,2026-08-${day}T00:00:00Z,2026-08-${day}T12:00:00Z,2026-08-${day}T09:00:00Z`);
    }
    const endHour = pingPong ? '09' : '04';
    lines.push(`${cid},Resolved,2026-08-${day}T${endHour}:00:00Z,${pingPong ? 'Service Desk' : 'Application Team'},P2,2026-08-${day}T00:00:00Z,2026-08-${day}T12:00:00Z,2026-08-${day}T${endHour}:00:00Z`);
  }
  return Buffer.from(lines.join('\n'), 'utf-8');
}

test('Unlocked LangGraph Copilot drafts proposal and persists approved action in browser', async ({ page }) => {
  await page.goto('/app');
  await page.getByLabel('Workspace Name').fill('Copilot E2E Workspace');
  await page.getByRole('button', { name: 'Create Workspace' }).click();
  await expect(page.getByText('Workspace created cleanly.')).toBeVisible();

  await page.locator('input[type="file"]').setInputFiles({
    name: 'copilot_events.csv',
    mimeType: 'text/csv',
    buffer: buildCopilotCsv(),
  });
  await page.getByTestId('upload-dataset-btn').click();
  await expect(page).toHaveURL(/\/app\/datasets\/.+\/readiness/);
  await page.getByTestId('save-mapping-btn').click();
  await expect(page.getByText(/Zone: approved/i)).toBeVisible();
  await page.getByTestId('launch-run-btn').click();
  await expect(page).toHaveURL(/\/app\/analysis\/.+\/overview/);

  await page.getByRole('link', { name: /AI Copilot & Gates/i }).click();
  await expect(page).toHaveURL(/\/app\/advanced\/risk-scenarios\?runId=/);
  await expect(page.getByTestId('ai-copilot-panel')).toBeVisible();

  const statusRes = await page.request.get('http://127.0.0.1:8000/api/v1/ai/status', {
    headers: { Authorization: 'Bearer local-dev-token' },
  });
  const aiStatus = await statusRes.json();
  test.skip(!aiStatus.ai_enabled, 'Run with AI_ENABLED=true to execute unlocked Copilot browser approval test.');

  await page.getByRole('button', { name: 'Preset: Draft Action' }).click();
  await page.getByRole('button', { name: 'Ask Local Copilot' }).click();
  await expect(page.getByText(/Awaiting Human Approval/i)).toBeVisible({ timeout: 15000 });

  await page.getByRole('button', { name: /Approve & Save Action/i }).click();
  await expect(page.getByText(/Awaiting Human Approval/i)).toHaveCount(0);

  await page.getByRole('link', { name: 'Improvements Register' }).click();
  await expect(page.getByText(/Investigate and reduce inter-queue ping-pong handoffs/i)).toBeVisible();
});
