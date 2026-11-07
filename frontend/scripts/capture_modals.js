import puppeteer from 'puppeteer-core';
import fs from 'fs';
import path from 'path';

const SCREENSHOT_DIR = process.env.SCREENSHOT_DIR || 'C:/Users/beer1/.gemini/antigravity/brain/edcf50fb-34b6-497e-87c7-d27e32bd7fee/screenshots';
const CHROME_PATH = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const BASE_URL = process.env.BASE_URL || 'http://localhost:3000';
const API_URL = process.env.API_URL || 'http://localhost:8000/api/v1';

async function run() {
  const loginRes = await fetch(`${API_URL}/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username: 'admin', password: 'admin123' })
  });
  const loginData = await loginRes.json();
  const token = loginData.access_token;
  const user = loginData.user;

  const browser = await puppeteer.launch({
    executablePath: CHROME_PATH,
    headless: true,
    args: ['--no-sandbox', '--disable-setuid-sandbox', '--disable-gpu'],
    defaultViewport: { width: 1440, height: 900 }
  });

  const page = await browser.newPage();

  // Inject token
  await page.goto('http://localhost:3000/login', { waitUntil: 'networkidle0' });
  await page.evaluate((tok, usr) => {
    localStorage.setItem('grainpulse_token', tok);
    localStorage.setItem('grainpulse_user', JSON.stringify(usr));
  }, token, user);

  // Helper to click by text
  const clickByText = async (text) => {
    await page.evaluate((txt) => {
      const btns = Array.from(document.querySelectorAll('button'));
      const target = btns.find(b => b.innerText.includes(txt));
      if (target) target.click();
    }, text);
  };

  // 1. New Goods Receipt Modal
  console.log('Capturing New GRN Modal...');
  await page.goto('http://localhost:3000/receipts', { waitUntil: 'networkidle0' });
  await new Promise(r => setTimeout(r, 800));
  await clickByText('Record Goods Receipt');
  await new Promise(r => setTimeout(r, 600));
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'modal_01_new_grn.png') });
  console.log('Saved modal_01_new_grn.png');

  // 2. Receipt Details Modal
  console.log('Capturing GRN Details Modal...');
  await page.keyboard.press('Escape');
  await new Promise(r => setTimeout(r, 400));
  await clickByText('Details');
  await new Promise(r => setTimeout(r, 600));
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'modal_02_grn_details.png') });
  console.log('Saved modal_02_grn_details.png');

  // 3. QC Decision Modal
  console.log('Capturing QC Decision Modal...');
  await page.goto('http://localhost:3000/quality', { waitUntil: 'networkidle0' });
  await new Promise(r => setTimeout(r, 800));
  await clickByText('Decision');
  await new Promise(r => setTimeout(r, 600));
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'modal_03_qc_decision.png') });
  console.log('Saved modal_03_qc_decision.png');

  // 4. New Production Run Modal
  console.log('Capturing New Shift Modal...');
  await page.goto('http://localhost:3000/production', { waitUntil: 'networkidle0' });
  await new Promise(r => setTimeout(r, 800));
  await clickByText('Record Production Run');
  await new Promise(r => setTimeout(r, 600));
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'modal_04_new_shift.png') });
  console.log('Saved modal_04_new_shift.png');

  // 5. Audit Diff Modal
  console.log('Capturing Audit Diff Modal...');
  await page.goto('http://localhost:3000/audit', { waitUntil: 'networkidle0' });
  await new Promise(r => setTimeout(r, 800));
  await clickByText('Inspect');
  await new Promise(r => setTimeout(r, 600));
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'modal_05_audit_diff.png') });
  console.log('Saved modal_05_audit_diff.png');

  await browser.close();
  console.log('ALL MODALS CAPTURED SUCCESSFULLY!');
}

run().catch(err => {
  console.error('Error during modal capture:', err);
  process.exit(1);
});
