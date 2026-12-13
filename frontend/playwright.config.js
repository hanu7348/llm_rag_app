import { defineConfig } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';
const browserRoot = path.join(process.env.LOCALAPPDATA || '', 'ms-playwright');
const installed = fs.existsSync(browserRoot) ? fs.readdirSync(browserRoot).filter(n => n.startsWith('chromium-')).sort().reverse()[0] : null;
const executablePath = installed ? path.join(browserRoot, installed, 'chrome-win64', 'chrome.exe') : undefined;
export default defineConfig({
  testDir: './tests', workers: 1, timeout: 60000,
  use: { baseURL: 'http://localhost:5173', viewport: {width:1440,height:1000},
    launchOptions: { ...(executablePath && fs.existsSync(executablePath) ? { executablePath } : { channel:'chrome' }) },
    video: 'on', screenshot: 'only-on-failure' },
  reporter: [['list']],
});
