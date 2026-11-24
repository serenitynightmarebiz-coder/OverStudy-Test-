const { spawn } = require('child_process');
const { connect } = require('puppeteer-core');
const net = require('net');

/* Browser backends */
const OBSCURA_BIN = '/workspace/obscura';
const GLIBC_LD = '/workspace/glibc/usr/lib/ld-linux-aarch64.so.1';
const GLIBC_PATH = '/workspace/glibc/usr/lib/aarch64-linux-gnu:/workspace/glibc/lib/aarch64-linux-gnu';
const CDP_PORT = 9222;
const OBSCURA_CDP = `ws://127.0.0.1:${CDP_PORT}/devtools/browser`;

const CHROMIUM_BIN = process.env.CHROMIUM_BIN || '/usr/bin/chromium';
const CHROMIUM_PORT = 9333;
const CHROMIUM_CDP = `ws://127.0.0.1:${CHROMIUM_PORT}/devtools/browser`;
const CHROMIUM_UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36';

const backend = (process.env.BROWSER_BACKEND || 'obscura').toLowerCase();
let obscuraProc = null;
let chromiumProc = null;

/* CDP endpoint selector */
function cdpEndpoint() {
  if (backend === 'kitesurf') {
    const ep = process.env.KITESURF_ENDPOINT;
    if (!ep) {
      throw new Error(
        'BROWSER_BACKEND=kitesurf requires KITESURF_ENDPOINT, e.g. wss://<worker>.workers.dev/devtools/browser (deployed) or ws://127.0.0.1:8787/devtools/browser (local `pnpm run dev`).'
      );
    }
    return ep;
  }
  if (backend === 'chromium') return CHROMIUM_CDP;
  return OBSCURA_CDP;
}

/* Kitesurf headers */
function kitesurfHeaders() {
  const h = {};
  if (process.env.CF_ACCESS_CLIENT_ID) h['CF-Access-Client-Id'] = process.env.CF_ACCESS_CLIENT_ID;
  if (process.env.CF_ACCESS_CLIENT_SECRET) h['CF-Access-Client-Secret'] = process.env.CF_ACCESS_CLIENT_SECRET;
  return h;
}

/* Start the browser backend */
async function startBrowser() {
  if (backend === 'kitesurf') {
    console.log(`[browser] Using Kitesurf at ${cdpEndpoint()}`);
    return null;
  }

  // Clean up any existing Chromium process
  if (chromiumProc) {
    console.log('[browser] Terminating existing Chromium...');
    chromiumProc.kill('SIGTERM');
    setTimeout(() => {
      if (chromiumProc && !chromiumProc.killed) chromiumProc.kill('SIGKILL');
      chromiumProc = null;
    }, 2000);
  }

  if (backend === 'chromium') {
    if (chromiumProc) return chromiumProc;
    
    const args = [
      '--headless=new',
      '--no-sandbox',
      '--disable-dev-shm-usage',
      '--disable-gpu',
      '--disable-gpu-compositor',
      '--disable-gpu-rasterization',
      '--disable-software-rasterizer',
      '--disable-features=WebGL,WebGPU,Canvas,WebRTC',
      '--disable-features=TranslateUI',
      `--remote-debugging-port=${CHROMIUM_PORT}`,
      `--user-data-dir=/tmp/chromium-profile-${Date.now()}`,
      '--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36',
      '--window-size=1366,768',
      '--lang=en-US,en',
      ...(process.env.OBSCURA_PROXY ? [`--proxy-server=${process.env.OBSCURA_PROXY}`] : []),
      'about:blank',
    ];
    
    console.log(`[browser] Launching Chromium (${CHROMIUM_BIN}) on port ${CHROMIUM_PORT}...`);
    chromiumProc = spawn(CHROMIUM_BIN, args, {
      stdio: ['ignore', 'pipe', 'pipe'],
      detached: false,
    });
    
    chromiumProc.stderr.on('data', (data) => {
      const chunk = data.toString();
      if (chunk.includes('FATAL')) console.error(`[browser] CHROMIUM FATAL: ${chunk}`);
      else if (chunk.includes('ERROR')) console.error(`[browser] CHROMIUM ERROR: ${chunk}`);
    });
    
    chromiumProc.stdout.on('data', (data) => {
      const chunk = data.toString();
      if (chunk.includes('Listening')) console.log(`[browser] CHROMIUM READY on port ${CHROMIUM_PORT}`);
    });
    
    chromiumProc.on('error', (err) => {
      chromiumProc = null;
      throw new Error(`Failed to spawn Chromium: ${err.message}`);
    });

    // Fail fast if Chromium dies during startup instead of polling a dead port
    chromiumProc.on('exit', (code) => {
      if (code !== 0) console.error(`[browser] Chromium exited early with code ${code} (likely a FATAL error above)`);
    });
    
    // Wait for Chromium to expose the CDP endpoint (bounded, fail fast if it dies)
    await new Promise((resolve, reject) => {
      let tries = 0;
      const checkPort = () => {
        if (chromiumProc && chromiumProc.exitCode !== null) {
          return reject(new Error(`Chromium exited during startup (code ${chromiumProc.exitCode})`));
        }
        const client = net.createConnection({ port: CHROMIUM_PORT, host: '127.0.0.1' }, () => {
          client.destroy();
          resolve();
        });
        client.on('error', () => {
          if (++tries > 60) return reject(new Error(`Chromium CDP port ${CHROMIUM_PORT} never opened`));
          setTimeout(checkPort, 500);
        });
      };
      setTimeout(checkPort, 1000);
    });
    
    return chromiumProc;
  }

  // fallback to obscura
  if (obscuraProc) return obscuraProc;
  throw new Error('No browser backend available');
}

/* Stop the browser backend */
function stopBrowser() {
  if (chromiumProc) {
    chromiumProc.kill('SIGTERM');
    setTimeout(() => chromiumProc.kill('SIGKILL'), 3000);
    chromiumProc = null;
  }
  if (obscuraProc) {
    obscuraProc.on('exit', () => {});
    obscuraProc.kill('SIGTERM');
    setTimeout(() => {
      if (obscuraProc) obscuraProc.kill('SIGKILL');
    }, 3000);
  }
}

/* Backwards-compatible alias */
const startObscura = startBrowser;

/* Resolve the exact browser WS URL from /json/version (Chrome 111+ rejects the bare path) */
async function resolveChromiumWSEndpoint() {
  const res = await fetch(`http://127.0.0.1:${CHROMIUM_PORT}/json/version`);
  const info = await res.json();
  return info.webSocketDebuggerUrl;
}

/* CDP connection helper */
async function connectPuppeteer({ retries = 30, delayMs = 1000 } = {}) {
  let endpoint = cdpEndpoint();
  if (backend === 'chromium') endpoint = await resolveChromiumWSEndpoint();
  const headers = backend === 'kitesurf' ? kitesurfHeaders() : undefined;

  let lastErr;
  for (let i = 0; i < retries; i++) {
    try {
      const browser = await connect({
        browserWSEndpoint: endpoint,
        defaultViewport: { width: 1280, height: 800 },
        ...(headers && Object.keys(headers).length ? { headers } : {}),
      });
      return browser;
    } catch (err) {
      lastErr = err;
      // The browser WS URL contains a per-launch UUID; re-resolve it on retry
      if (backend === 'chromium') { try { endpoint = await resolveChromiumWSEndpoint(); } catch (e) { /* browser may be restarting */ } }
      await new Promise((r) => setTimeout(r, delayMs));
    }
  }
  throw new Error(`Could not connect to CDP at ${endpoint}: ${lastErr && lastErr.message}`);
}

/* Stop Obscura (used by stopBrowser) */
function stopObscura() {
  return new Promise((resolve) => {
    if (!obscuraProc) return resolve();
    obscuraProc.on('exit', () => resolve());
    obscuraProc.kill('SIGTERM');
    setTimeout(() => {
      if (obscuraProc) obscuraProc.kill('SIGKILL');
      resolve();
    }, 3000);
  });
}

module.exports = {
  startBrowser,
  startObscura,
  connectPuppeteer,
  stopBrowser,
  stopObscura,
  cdpEndpoint,
};