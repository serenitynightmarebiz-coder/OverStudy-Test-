/**
 * run.js — WriteEarn pipeline.
 *
 * Launches Obscura (headless, CDP) + Puppeteer-core, logs into Publish0x,
 * analyzes the account's top 2 popular posts, generates a crypto article in
 * that style, runs it through the humanizer (AI-pattern removal), and
 * publishes it.
 *
 * Usage:
 *   node run.js          # publish 1 new post
 *   node run.js 3        # publish 3 new posts
 */

// --- tiny .env loader (no dependency) --------------------------------------
const fs = require('fs');
const path = require('path');
const envPath = path.join(__dirname, '.env');
if (fs.existsSync(envPath)) {
  for (const line of fs.readFileSync(envPath, 'utf8').split('\n')) {
    const m = line.match(/^\s*([A-Z_][A-Z0-9_]*)\s*=\s*(.*?)\s*$/);
    if (m && !(m[1] in process.env)) process.env[m[1]] = m[2].trim();
  }
}

const { startObscura, connectPuppeteer, stopObscura } = require('./scripts/launch-obscura');
const { login, goToCreate, createArticle } = require('./scripts/publish0x');
const { getProfilePosts, analyzePost, buildStyleGuide } = require('./scripts/profile');
const { generateArticle } = require('./scripts/generator');
const { humanize, score } = require('./scripts/humanizer');

const count = Math.max(1, parseInt(process.argv[2], 10) || 1);

(async () => {
  let browser = null;
  let page = null;
  const published = [];

  try {
    console.log(`[run] Starting Obscura...`);
    await startObscura();

    console.log(`[run] Connecting Puppeteer to Obscura CDP...`);
    browser = await connectPuppeteer();
    const pages = await browser.pages();
    page = pages[0] || (await browser.newPage());

    // 0) Preflight: detect a Cloudflare IP-level block early
    // We check via translate.goog because publish0x.com blocks this machine's IP directly,
    // but the proxy domain is reachable (all page navigation uses translate.goog).
    console.log(`[run] Preflight: checking Publish0x reachability via translate.goog...`);
    await page.goto('https://www-publish0x-com.translate.goog/?_x_tr_sl=auto&_x_tr_tl=en&_x_tr_hl=en', { waitUntil: 'domcontentloaded', timeout: 30000 }).catch(() => {});
    await new Promise((r) => setTimeout(r, 3000));
    const preflightTitle = await page.title().catch(() => '');
    if (/cloudflare|attention required|just a moment/i.test(preflightTitle)) {
      throw new Error(
        'Publish0x is blocking this machine\'s IP (Cloudflare) even via translate.goog. ' +
        'Set OBSCURA_PROXY in .env to a residential/rotating proxy and re-run. ' +
        'See README "Notes".'
      );
    }
    console.log(`[run] Preflight OK — page title: "${preflightTitle}"`);

    // 1) Log in with the .env credentials
    await login(page);

    // 2) Analyze the account's most popular posts
    console.log(`[run] Fetching profile posts to find your top 2...`);
    let profilePosts = [];
    try {
      profilePosts = await getProfilePosts(page, { username: process.env.PUBLISH0X_USERNAME });
    } catch (e) {
      console.warn(`[run] Profile scan failed (${e.message}) — using default style.`);
    }
    const top = profilePosts.slice(0, 2);
    if (top.length) {
      const analyses = [];
      for (const p of top) {
        console.log(`[run] Analyzing: "${p.title}"`);
        try { analyses.push(await analyzePost(page, p.url)); } catch (e) { /* skip */ }
      }
      if (analyses.length) {
        // buildStyleGuide works on raw post meta; merge analysis results in
        const merged = top.map((p, i) => ({ ...p, ...(analyses[i] || {}) }));
        const style = buildStyleGuide(merged);
        console.log(`[run] Style guide: ${style.note}`);
        console.log(`[run]   hook=${style.hook} paraLen~${style.avgParaLen} cta=${style.hasCta} lists=${style.usesLists}`);
      }
    }

    // 3) Generate + humanize + publish `count` posts
    for (let i = 0; i < count; i++) {
      const article = generateArticle(buildStyleGuide(top), { usedSlugs: published.map((p) => p.slug) });

      console.log(`\n[run] --- Post ${i + 1}/${count}: ${article.title} ---`);
      const before = score(article.body);
      const { text, changes } = humanize(article.body);
      const after = score(text);
      console.log(`[run] Humanizer: score ${before} → ${after}`);
      changes.slice(0, 8).forEach((c) => console.log(`[run]   • ${c}`));

      await goToCreate(page);
      await createArticle(page, { title: article.title, body: text, tags: article.tags });
      published.push(article);

      // Be polite between posts
      if (i < count - 1) await new Promise((r) => setTimeout(r, 5000));
    }

    console.log(`\n[run] Done. ${published.length} post(s) submitted to Publish0x:`);
    published.forEach((p) => console.log(`[run]   • ${p.title}`));
  } catch (err) {
    console.error(`[run] ERROR:`, err.message);
    process.exitCode = 1;
  } finally {
    if (page) { try { await page.close(); } catch (e) { /* ignore */ } }
    if (browser) { try { await browser.disconnect(); } catch (e) { /* ignore */ } }
    await stopObscura();
    console.log(`[run] Cleanup complete.`);
  }
})();
