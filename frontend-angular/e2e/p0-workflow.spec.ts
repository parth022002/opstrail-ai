import { expect, test } from '@playwright/test';

function buildDeterministicCsv(): Buffer {
  const lines = [
    'case_id,activity,timestamp,queue,priority,created_at,due_at,resolved_at',
  ];
  for (let i = 1; i <= 12; i++) {
    const cid = `INC-E2E-${i}`;
    const pingPong = i <= 6;
    const day = String(10 + i).padStart(2, '0');
    lines.push(`${cid},Ticket Created,2026-08-${day}T00:00:00Z,Service Desk,P2,2026-08-${day}T00:00:00Z,2026-08-${day}T12:00:00Z,2026-08-${day}T09:00:00Z`);
    if (pingPong) {
      lines.push(`${cid},Assigned,2026-08-${day}T01:00:00Z,Database Team,P2,2026-08-${day}T00:00:00Z,2026-08-${day}T12:00:00Z,2026-08-${day}T09:00:00Z`);
      lines.push(`${cid},Assigned,2026-08-${day}T02:00:00Z,Platform Team,P2,2026-08-${day}T00:00:00Z,2026-08-${day}T12:00:00Z,2026-08-${day}T09:00:00Z`);
      lines.push(`${cid},Assigned,2026-08-${day}T03:00:00Z,Database Team,P2,2026-08-${day}T00:00:00Z,2026-08-${day}T12:00:00Z,2026-08-${day}T09:00:00Z`);
    } else {
      lines.push(`${cid},Assigned,2026-08-${day}T01:00:00Z,Application Team,P2,2026-08-${day}T00:00:00Z,2026-08-${day}T12:00:00Z,2026-08-${day}T04:00:00Z`);
    }
    const endHour = pingPong ? '09' : '04';
    lines.push(`${cid},Resolved,2026-08-${day}T${endHour}:00:00Z,${pingPong ? 'Database Team' : 'Application Team'},P2,2026-08-${day}T00:00:00Z,2026-08-${day}T12:00:00Z,2026-08-${day}T${endHour}:00:00Z`);
  }
  return Buffer.from(lines.join('\n'), 'utf-8');
}

test('Full P0 Angular process intelligence workflow + P1 gated enforcement', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByRole('heading', { name: /Trace Every Process/i })).toBeVisible();
  await expect(page.getByText(/Developed by Parth Ahuja/i)).toBeVisible();
  await expect(page.getByText(/Proof of Concept \(POC\) only/i)).toBeVisible();

  // Verify bespoke Light / Dark theme toggle switches cleanly on marketing shell
  await page.getByTestId('theme-toggle').click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  await page.getByTestId('theme-toggle').click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');

  // Verify Agentic RAG Project Guide Chatbot works cleanly on public landing page
  await page.getByTestId('rag-chatbot-toggle').click();
  await expect(page.getByTestId('rag-chatbot-panel')).toBeVisible();
  await page.getByTestId('rag-chatbot-input').fill('How do I upload a CSV and map columns?');
  await page.getByTestId('rag-chatbot-send').click();
  await expect(page.getByTestId('rag-chatbot-messages')).toContainText(/Citations \(/i, { timeout: 15000 });
  await page.getByTestId('rag-chatbot-panel').getByRole('button', { name: 'Close guide' }).click();

  await page.getByRole('link', { name: /Launch Process Workspace/i }).click();
  await expect(page).toHaveURL(/\/app/);
  await expect(page.locator('footer.ot-app-footer')).toContainText('Parth Ahuja');

  await page.getByLabel('Workspace Name').fill('E2E Operations Intelligence');
  await page.getByRole('button', { name: 'Create Workspace' }).click();
  await expect(page.getByText('Workspace created cleanly.')).toBeVisible();

  await page.locator('input[type="file"]').setInputFiles({
    name: 'e2e_incidents.csv',
    mimeType: 'text/csv',
    buffer: buildDeterministicCsv(),
  });
  await page.getByTestId('upload-dataset-btn').click();
  await expect(page).toHaveURL(/\/app\/datasets\/.+\/readiness/);

  await expect(page.getByTestId('save-mapping-btn')).toBeEnabled();
  await page.getByTestId('save-mapping-btn').click();
  await expect(page.getByText(/Zone: approved/i)).toBeVisible();
  await expect(page.getByText(/Pandera Schema/i)).toBeVisible();
  await expect(page.getByText(/Quality Score/i)).toBeVisible();

  await expect(page.getByTestId('launch-run-btn')).toBeEnabled();
  await page.getByTestId('launch-run-btn').click();
  await expect(page).toHaveURL(/\/app\/analysis\/.+\/overview/);
  await expect(page.getByRole('heading', { name: /Process Discovery/i })).toBeVisible();
  await expect(page.locator('svg.ot-svg')).toBeVisible();
  await page.getByRole('button', { name: /Accessible Transition Table/i }).click();
  await expect(page.locator('table.ot-table')).toBeVisible();

  await page.getByRole('link', { name: /KPIs/i }).first().click();
  await expect(page.getByRole('heading', { name: /Operations KPIs/i })).toBeVisible();
  await expect(page.getByRole('heading', { name: /Case Cycle Time/i })).toBeVisible();

  await page.getByRole('link', { name: /Variants/i }).first().click();
  await expect(page).toHaveURL(/\/variants/);
  await expect(page.getByRole('heading', { name: /Process Variants/i })).toBeVisible({ timeout: 10000 });
  await page.getByRole('button', { name: 'Trace Case' }).first().click();
  await expect(page.getByText(/Row #\d+/i).first()).toBeVisible();

  await page.getByRole('link', { name: /Investigations/i }).first().click();
  await page.getByRole('button', { name: 'Compare Cohorts' }).click();
  await page.getByRole('button', { name: /Save Reviewed Finding/i }).click();
  await expect(page).toHaveURL(/\/app\/investigations\/.+/);
  await page.getByRole('button', { name: 'Create Draft Action' }).click();
  await expect(page).toHaveURL(/\/app\/improvements/);
  await page.getByRole('button', { name: 'Move to reviewed' }).first().click();
  await expect(page.getByText(/• v2/i)).toBeVisible();

  await page.getByRole('link', { name: 'Signed Reports' }).click();
  await expect(page.getByRole('heading', { name: /Signed Reports/i })).toBeVisible();
  await page.getByLabel('Analysis Run').selectOption({ index: 1 });
  await page.getByRole('button', { name: 'Generate Signed Export' }).click();
  await expect(page.getByRole('button', { name: 'Download' }).first()).toBeVisible();

  await page.getByRole('link', { name: /Settings & Audit/i }).click();
  await expect(page.getByTestId('cost-guard-panel')).toBeVisible();
  await expect(page.getByTestId('cost-guard-panel')).toContainText('zero_cost');

  await page.getByRole('link', { name: /P1 Gates/i }).click();
  await expect(page.getByText(/P1 Gated \/ Off/i).first()).toBeVisible();
  await expect(page.getByTestId('local-ai-notice')).toContainText('Local AI is optional. Analytics work without it. No cloud model is used.');
});
