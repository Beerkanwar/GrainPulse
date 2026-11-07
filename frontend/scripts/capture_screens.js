import puppeteer from 'puppeteer-core';
import fs from 'fs';
import path from 'path';

const SCREENSHOT_DIR = process.env.SCREENSHOT_DIR || 'C:/Users/beer1/.gemini/antigravity/brain/edcf50fb-34b6-497e-87c7-d27e32bd7fee/screenshots';
fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });

const CHROME_PATH = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const BASE_URL = process.env.BASE_URL || 'http://localhost:3000';
const API_URL = process.env.API_URL || 'http://localhost:8000/api/v1';

async function run() {
  // First get a real token from API
  const loginRes = await fetch(`${API_URL}/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username: 'admin', password: 'admin123' })
  });
  const loginData = await loginRes.json();
  const token = loginData.access_token;
  const user = loginData.user;
  console.log('Obtained token for admin:', token ? token.substring(0, 15) + '...' : 'none');

  const browser = await puppeteer.launch({
    executablePath: CHROME_PATH,
    headless: true,
    args: ['--no-sandbox', '--disable-setuid-sandbox', '--disable-gpu'],
    defaultViewport: { width: 1440, height: 900 }
  });

  const page = await browser.newPage();
  page.on('console', msg => console.log('BROWSER CONSOLE:', msg.text()));
  page.on('pageerror', err => console.error('BROWSER ERROR:', err.message));

  // 1. Capture Login screen
  console.log('Capturing Login screen...');
  await page.goto('http://localhost:3000/login', { waitUntil: 'networkidle0' });
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, '01_login.png') });
  console.log('Saved 01_login.png');

  // Inject authentication into localStorage
  await page.evaluate((tok, usr) => {
    localStorage.setItem('grainpulse_token', tok);
    localStorage.setItem('grainpulse_user', JSON.stringify(usr));
  }, token, user);

  // Routes to capture
  const routes = [
    { url: 'http://localhost:3000/', name: '02_dashboard.png' },
    { url: 'http://localhost:3000/receipts', name: '03_receipts.png' },
    { url: 'http://localhost:3000/quality', name: '04_quality.png' },
    { url: 'http://localhost:3000/inventory', name: '05_inventory.png' },
    { url: 'http://localhost:3000/inventory/movements', name: '06_movements.png' },
    { url: 'http://localhost:3000/production', name: '07_production.png' },
    { url: 'http://localhost:3000/utilities', name: '08_utilities.png' },
    { url: 'http://localhost:3000/costing', name: '09_costing.png' },
    { url: 'http://localhost:3000/suppliers', name: '10_suppliers.png' },
    { url: 'http://localhost:3000/imports', name: '11_imports.png' },
    { url: 'http://localhost:3000/audit', name: '12_audit.png' },
  ];

  for (const r of routes) {
    console.log(`Navigating to ${r.url}...`);
    await page.goto(r.url, { waitUntil: 'networkidle0' });
    await new Promise(res => setTimeout(res, 1200));
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, r.name), fullPage: false });
    console.log(`Saved ${r.name}`);
  }

  await browser.close();
  console.log('ALL SCREENSHOTS CAPTURED SUCCESSFULLY!');
}

run().catch(err => {
  console.error('Error during capture:', err);
  process.exit(1);
});
