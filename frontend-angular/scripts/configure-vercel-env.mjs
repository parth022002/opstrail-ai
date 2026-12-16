import fs from 'node:fs';
import path from 'node:path';

const rawApiUrl = (process.env.OPSTRAIL_API_BASE_URL || '').trim().replace(/\/+$/, '');
if (!rawApiUrl) {
  console.log('[vercel-env] OPSTRAIL_API_BASE_URL not set; keeping default same-origin environment.prod.ts');
  process.exit(0);
}

const target = path.resolve(process.cwd(), 'src/environments/environment.prod.ts');
const content = `export const environment = {
  production: true,
  apiBaseUrl: ${JSON.stringify(rawApiUrl)},
  apiPrefix: '/api/v1',
  devAuthToken: '',
};
`;
fs.writeFileSync(target, content, 'utf-8');
console.log('[vercel-env] Configured production apiBaseUrl ->', rawApiUrl);
