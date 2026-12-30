// 操作ページの確認。  node viewer/test.js [shots]   shots を付けると viewer/shots/ に画面の写しも作る
const { chromium } = require('playwright');
const fs = require('fs');
const http = require('http');
const path = require('path');
const { answer } = require('./serve.js');

const models = path.join(__dirname, '../models');
const pictures = path.join(__dirname, 'shots');
const font = path.dirname(require.resolve('@fontsource/zen-maru-gothic/package.json'));
const ALL = ['Idle', 'Walk', 'Run', 'Jump', 'Wave', 'Bow', 'Talk', 'Dance', 'HatToss', 'SitDown', 'SitIdle', 'StandUp'];
const LOOPS = ['Idle', 'Walk', 'Run', 'Talk', 'Dance', 'SitIdle'];

let pass = 0;
const bad = [];
const ok = (c, label, info = '') => {
  if (c) pass++;
  else {
    bad.push(label);
    console.log('NG', label, info);
  }
};

(async () => {
  const server = http
    .createServer((q, r) => {
      if (q.url === '/favicon.ico') {
        r.writeHead(204);
        return r.end();
      }
      return answer(q, r);
    })
    .listen(0, 'localhost');
  await new Promise((done) => server.once('listening', done));
  const url = `http://localhost:${server.address().port}/viewer/`;
  const browser = await chromium.launch({
    args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'],
  });
  const errors = [],
    hosts = new Set();

  async function open(w, h, opt = {}) {
    const ctx = await browser.newContext({
      viewport: { width: w, height: h },
      hasTouch: !!opt.touch,
      isMobile: !!opt.touch,
      deviceScaleFactor: opt.scale || 1,
      reducedMotion: opt.still ? 'reduce' : 'no-preference',
    });
    const p = await ctx.newPage();
    if (!opt.quiet) {
      p.on('console', (m) => {
        if (['error', 'warning'].includes(m.type()) && !/GL Driver|GPU stall/.test(m.text()))
          errors.push(m.text().slice(0, 200));
      });
      p.on('pageerror', (e) => errors.push(e.message));
    }
    p.on('request', (q) => {
      if (/^http/.test(q.url())) hosts.add(new URL(q.url()).host);
    });
    if (opt.noLibrary) await p.route('**/three/**', (r) => r.abort());
    if (opt.noModel) await p.route('**/*.glb', (r) => r.fulfill({ status: 404 }));
    await p.route('https://fonts.googleapis.com/**', (r) => {
      const css = [500, 700, 900]
        .map((x) => fs.readFileSync(path.join(font, x + '.css'), 'utf8'))
        .join('\n')
        .replace(/url\(\.\//g, 'url(https://fonts.gstatic.com/');
      return r.fulfill({ body: css, contentType: 'text/css' });
    });
    await p.route('https://fonts.gstatic.com/**', (r) => {
      const f = path.join(font, 'files', path.basename(r.request().url()));
      return fs.existsSync(f)
        ? r.fulfill({ path: f, contentType: 'font/woff2', headers: { 'access-control-allow-origin': '*' } })
        : r.abort();
    });
    await p.goto(url);
    if (!opt.quiet)
      await p.waitForFunction('window.viewer && document.getElementById("loading").hidden', null, { timeout: 30000 });
    return p;
  }
  const close = (p) => p.context().close();
  const until = (p, f, a, t = 9000) =>
    p.waitForFunction(f, a, { timeout: t }).then(
      () => true,
      () => false,
    );
  const now = (p) => p.evaluate(() => viewer.player.current);
  const press = (p, name) => p.click(`[data-motion=${name}]`);
  const overflow = (p) => p.evaluate(() => document.documentElement.scrollWidth - innerWidth);
  const shots = process.argv.includes('shots');
  const shot = async (p, name, opt) => {
    if (shots) await p.screenshot({ path: path.join(pictures, name + '.png'), ...opt });
  };

  async function wide() {
    /* 動き */
    const p = await open(1280, 800);
    ok((await overflow(p)) <= 0, '横はみ出し 1280');
    await p.setViewportSize({ width: 980, height: 560 }); // 小さくして速く確かめる
    ok((await p.locator('#motions button').count()) === ALL.length, '動きのボタンの数');
    ok((await now(p)) === 'Idle', 'はじめは待機');
    // 実際に骨が動くか：選んだ動きの重みが1になり、その動きの時刻が進み、頭か手の骨が変わる
    await p.evaluate(() => {
      viewer.player.speed = 4;
    });
    for (const name of ALL.filter((n) => !/Sit|Stand/.test(n))) {
      await press(p, name);
      const heavy = await until(
        p,
        (n) => {
          const v = viewer;
          return (
            v.player.current === n &&
            v.player.action.getClip().name.startsWith(n) &&
            v.player.action.getEffectiveWeight() > 0.98 &&
            v.player.action.time > 0.05
          );
        },
        name,
        5000,
      );
      const moved = await p.evaluate(async () => {
        const pick = () => Object.values(viewer.bones).flatMap((b) => b.quaternion.toArray());
        let a = pick(),
          sum = 0;
        for (let k = 0; k < 6; k++) {
          await new Promise((r) => setTimeout(r, 40));
          const b = pick();
          sum += a.reduce((s, x, i) => s + Math.abs(x - b[i]), 0);
          a = b;
        }
        return sum;
      });
      const back = LOOPS.includes(name) || (await until(p, () => viewer.player.current === 'Idle'));
      ok(
        (heavy || !LOOPS.includes(name)) && moved > 0.02 && back,
        '動き ' + name,
        JSON.stringify({ heavy, moved, back }),
      );
    }
    /* 立つ・すわるの順番 */
    await p.evaluate(() => {
      window.order = [];
      let was;
      const look = () => {
        const c = viewer.player.current;
        if (c !== was) {
          was = c;
          order.push(c);
        }
        requestAnimationFrame(look);
      };
      look();
    });
    const order = async (want, label) => {
      const good = await until(p, (w) => order.join() === w, want.join());
      ok(good, label, await p.evaluate(() => order.join()));
      await p.evaluate(() => {
        order.length = 0;
      });
    };
    await press(p, 'Idle');
    await p.waitForTimeout(200);
    await p.evaluate(() => {
      order.length = 0;
    });
    ok(await p.locator('[data-motion=StandUp]').isDisabled(), '立っているとき 立ちあがる は押せない');
    await press(p, 'SitDown');
    await order(['SitDown', 'SitIdle'], 'すわる→すわって待機');
    await press(p, 'Walk');
    await order(['StandUp', 'Walk'], 'すわる→立ちあがる→歩く');
    await p.evaluate(() => {
      viewer.player.speed = 1;
      document.querySelector('[data-motion=SitDown]').click();
      document.querySelector('[data-motion=Dance]').click();
    });
    await order(['SitDown', 'StandUp', 'Dance'], 'すわる途中→おどる');
    await press(p, 'SitIdle');
    await order(['SitDown', 'SitIdle'], 'すわって待機の前にすわる');
    await press(p, 'StandUp');
    await order(['StandUp', 'Idle'], '立ちあがる→待機');
    /* 速さと停止 */
    const rate = async () =>
      p.evaluate(async () => {
        const a = viewer.mixer.time,
          t = performance.now();
        await new Promise((r) => setTimeout(r, 500));
        return (viewer.mixer.time - a) / ((performance.now() - t) / 1000);
      });
    const got = [];
    for (const s of ['0.5', '1', '1.6']) {
      await p.click(`[data-speed="${s}"]`);
      got.push(await rate());
    }
    ok(
      Math.abs(got[0] - 0.5) < 0.15 && Math.abs(got[1] - 1) < 0.25 && Math.abs(got[2] - 1.6) < 0.4,
      '速さ',
      got.map((x) => x.toFixed(2)).join(),
    );
    await p.click('#playpause');
    await p.waitForTimeout(150);
    ok((await rate()) === 0, '止める');
    await until(p, () => viewer.asleep);
    ok(await p.evaluate(() => viewer.asleep), '止めると描くのも休む');
    /* ポーズ（止めたまま、骨の向きを読む） */
    const quats = () =>
      p.evaluate(() => Object.fromEntries(Object.entries(viewer.bones).map(([n, b]) => [n, b.quaternion.toArray()])));
    const degrees = (a, b) =>
      (2 * Math.acos(Math.min(1, Math.abs(a.reduce((s, x, i) => s + x * b[i], 0)))) * 180) / Math.PI;
    const base = await quats();
    const expect = {
      headTurn: ['Head', 'Neck'],
      headNod: ['Head', 'Neck'],
      headTilt: ['Head', 'Neck'],
      twist: ['Spine', 'Chest'],
      lean: ['Spine', 'Chest'],
      armR: ['RightUpperArm'],
      armL: ['LeftUpperArm'],
      ears: ['LeftEar', 'RightEar'],
      tail: ['Tail1', 'Tail3'],
    };
    const set = (id, v) =>
      p.evaluate(
        ([i, x]) => {
          const e = document.getElementById('pose-' + i);
          e.value = x;
          e.dispatchEvent(new Event('input', { bubbles: true }));
        },
        [id, v],
      );
    const handY = (s) =>
      p.evaluate((x) => {
        const b = viewer.bones[x + 'Hand'];
        b.updateWorldMatrix(true, false);
        return b.matrixWorld.elements[13];
      }, s);
    for (const [id, names] of Object.entries(expect)) {
      const low = id.startsWith('arm') ? await handY(id === 'armR' ? 'Right' : 'Left') : 0;
      await set(id, 100);
      await p.waitForTimeout(120);
      const q = await quats(),
        d = names.map((n) => degrees(base[n], q[n]));
      const others = Object.keys(q).filter(
        (n) =>
          degrees(base[n], q[n]) > 0.2 &&
          !names.some((x) => n.replace(/Left|Right|\d|Tip/g, '') === x.replace(/Left|Right|\d|Tip/g, '')) &&
          !(id.startsWith('arm') && /Arm|Hand/.test(n)),
      );
      ok(d.every((x) => x > 1 && x < 175) && !others.length, 'つまみ ' + id, d.map((x) => x.toFixed(0)) + ' ' + others);
      if (id.startsWith('arm')) {
        const high = await handY(id === 'armR' ? 'Right' : 'Left');
        ok(high > low + 0.02, id + ' 手が上がる', low + ' ' + high);
      }
      await set(id, 0);
    }
    await set('headTurn', 80);
    await set('armR', 100);
    await p.waitForTimeout(100);
    await p.click('#poseReset');
    await p.waitForTimeout(150);
    const again = await quats();
    ok(
      Object.keys(base).every((n) => degrees(base[n], again[n]) < 0.1),
      'ポーズを元に戻す',
    );
    /* 表情 */
    const morph = (n) =>
      p.evaluate(
        (x) => Math.max(...viewer.morphMeshes.map((m) => m.morphTargetInfluences[m.morphTargetDictionary[x]] || 0)),
        n,
      );
    const faces = await p.evaluate(() => [...document.querySelectorAll('[data-face]')].map((b) => b.dataset.face));
    const inFile = await p.evaluate(() => [
      ...new Set(viewer.morphMeshes.flatMap((m) => Object.keys(m.morphTargetDictionary))),
    ]);
    ok(faces.length === inFile.filter((n) => n !== 'Blink_R').length, '表情のボタンの数', faces.join());
    for (const n of faces.filter((f) => f !== 'Blink_L')) {
      await p.click(`[data-face=${n}]`);
      ok(
        await until(
          p,
          (x) => viewer.morphMeshes.some((m) => m.morphTargetInfluences[m.morphTargetDictionary[x]] > 0.99),
          n,
          3000,
        ),
        '表情 ' + n,
      );
      await p.click(`[data-face=${n}]`);
      await p.waitForTimeout(300);
      ok((await morph(n)) < 0.99, '表情をやめる ' + n);
    }
    await p.evaluate(() => {
      window.peak = 0;
      const l = () => {
        for (const m of viewer.morphMeshes)
          peak = Math.max(peak, m.morphTargetInfluences[m.morphTargetDictionary.Blink_L] || 0);
        requestAnimationFrame(l);
      };
      l();
    });
    await p.click('[data-face=Blink_L]');
    await p.waitForTimeout(700);
    ok((await p.evaluate(() => peak)) > 0.9 && viewerOpen(await morph('Blink_L')), 'まばたき');
    function viewerOpen(v) {
      return v < 0.5;
    }
    /* 向き・拡大 */
    for (const az of [0, 32, 90, 146, 180]) {
      await p.click(`[data-view="${az}"]`);
      ok(
        (await until(
          p,
          (a) => {
            const c = viewer.camera.position;
            const d = (Math.atan2(c.x, c.z) * 180) / Math.PI - a;
            return Math.abs(((d + 540) % 360) - 180) < 1;
          },
          az,
          4000,
        )) && (await p.locator(`[data-view="${az}"]`).getAttribute('aria-pressed')) === 'true',
        '向き ' + az,
      );
    }
    const far = () => p.evaluate(() => viewer.camera.position.length());
    const box = await p.locator('#canvas').boundingBox(),
      cx = box.x + box.width / 2,
      cy = box.y + box.height / 2;
    const d0 = await far();
    await p.mouse.move(cx, cy);
    await p.mouse.wheel(0, -500);
    await p.waitForTimeout(700);
    const d1 = await far();
    ok(d1 < d0 * 0.9, 'ホイールで近づく', d0 + ' ' + d1);
    const a0 = await p.evaluate(() => viewer.goal.az);
    await p.mouse.down();
    await p.mouse.move(cx + 120, cy, { steps: 6 });
    await p.waitForTimeout(150);
    await p.mouse.up();
    ok(Math.abs((await p.evaluate(() => viewer.goal.az)) - a0) > 20, 'ドラッグで回る');
    await p.mouse.dblclick(cx, cy);
    ok(
      await until(p, () => Math.abs(viewer.view.zoom - 1) < 0.01 && Math.abs(viewer.goal.el - 7) < 0.1, null, 4000),
      'ダブルクリックで戻る',
    );
    await p.focus('#canvas');
    const k0 = await p.evaluate(() => viewer.goal.az);
    await p.keyboard.press('ArrowRight');
    ok((await p.evaluate(() => viewer.goal.az)) === k0 + 15, '矢印キー');
    /* 保存 */
    const files = await p.evaluate(() => [...document.querySelectorAll('[data-file]')].map((b) => b.dataset.file));
    ok(files.length === 8, '保存ボタンの数', files.join());
    for (const f of files) {
      const [got] = await Promise.all([p.waitForEvent('download', { timeout: 10000 }), p.click(`[data-file="${f}"]`)]);
      const same = fs.readFileSync(await got.path()).equals(fs.readFileSync(path.join(models, f)));
      ok(got.suggestedFilename() === f && same, '保存 ' + f, got.suggestedFilename());
    }
    const before = errors.length;
    await p.route('**/graduate-mouse.fbx', (r) => r.abort());
    await p.click('[data-file="graduate-mouse.fbx"]');
    ok(
      await until(p, () => /読みこめませんでした/.test(document.getElementById('saveNote').textContent), null, 3000),
      '保存するファイルが届かないとき',
    );
    errors.length = before;
    if (shots) await p.setViewportSize({ width: 1280, height: 800 });
    await p.evaluate(() => scrollTo(0, 0));
    await p.click('#playpause');
    await p.click('[data-speed="1"]');
    await press(p, 'Idle');
    await p.waitForTimeout(700);
    await shot(p, 'shot-1280');
    if (shots) {
      await p.click('[data-view="146"]');
      await press(p, 'Walk');
      await set('tail', 60);
      await p.waitForTimeout(1000);
      await p.click('#playpause');
      await p.evaluate(() => scrollTo(0, 9999));
      await p.waitForTimeout(300);
      await shot(p, 'shot-1280-end');
    }
    await close(p);
  }

  async function small() {
    /* スマホ */
    let p = await open(360, 740, { touch: true, scale: shots ? 2 : 1 });
    ok((await overflow(p)) <= 0, '横はみ出し 360');
    const look = await p.evaluate(() => {
      const seen = [...document.querySelectorAll('button,input')].filter((e) => e.offsetParent);
      const tiny = seen
        .filter((e) => {
          const r = e.getBoundingClientRect();
          return r.width < 43.9 || r.height < 43.9;
        })
        .map((e) => e.textContent || e.id);
      const type = [...document.querySelectorAll('body *')]
        .filter((e) => e.offsetParent && parseFloat(getComputedStyle(e).fontSize) < 13)
        .map((e) => e.tagName);
      const cut = seen
        .filter((e) => e.scrollWidth > e.clientWidth + 1 && e.tagName === 'BUTTON')
        .map((e) => e.textContent);
      const label = [...document.querySelectorAll('input')].filter((e) => !e.labels.length).length;
      return {
        tiny,
        type,
        cut,
        label,
        last: document.querySelector('#motions').getBoundingClientRect().bottom,
        body: getComputedStyle(document.body).fontSize,
      };
    });
    ok(
      !look.tiny.length && !look.type.length && !look.cut.length && !look.label && look.body === '16px',
      '押せる大きさと文字',
      JSON.stringify(look),
    );
    ok(look.last <= 740, '最初の画面に動きのボタンが入る', look.last);
    const cdp = await p.context().newCDPSession(p),
      touch = (t, pts) =>
        cdp.send('Input.dispatchTouchEvent', { type: t, touchPoints: pts.map(([x, y], id) => ({ x, y, id })) });
    const g0 = await p.evaluate(() => [viewer.goal.az, viewer.goal.zoom]);
    await touch('touchStart', [[180, 220]]);
    for (let i = 1; i <= 6; i++) await touch('touchMove', [[180 - i * 15, 220]]);
    await p.waitForTimeout(120);
    await touch('touchEnd', []);
    const g1 = await p.evaluate(() => [viewer.goal.az, viewer.goal.zoom, scrollY]);
    ok(g1[0] - g0[0] > 25 && g1[2] === 0, '指で回す', g0 + ' ' + g1);
    await touch('touchStart', [
      [150, 220],
      [210, 220],
    ]);
    for (let i = 1; i <= 5; i++)
      await touch('touchMove', [
        [150 - i * 8, 220],
        [210 + i * 8, 220],
      ]);
    await touch('touchEnd', []);
    ok((await p.evaluate(() => viewer.goal.zoom)) > 1.5, '指でひろげて拡大');
    await p.waitForTimeout(400);
    await Promise.all([
      touch('touchStart', [[180, 220]]),
      touch('touchEnd', []),
      touch('touchStart', [[180, 220]]),
      touch('touchEnd', []),
    ]);
    ok(await until(p, () => viewer.goal.zoom === 1, null, 1500), '2回たたいて戻る');
    await p.waitForTimeout(1200);
    await shot(p, 'shot-360');
    if (shots) {
      await p.click('[data-face=Joy]');
      await set2(p, { armR: 100, headTilt: 60, ears: -80 });
      await p.locator('#poseSection').scrollIntoViewIfNeeded();
      await p.evaluate(() => document.getElementById('faceSection').scrollIntoView());
      await p.evaluate(() => scrollBy(0, -430));
      await p.waitForTimeout(700);
      await shot(p, 'shot-360-pose');
      await p.evaluate(() => scrollTo(0, 99999));
      await p.waitForTimeout(400);
      await shot(p, 'shot-360-end');
    }
    await close(p);
    function set2(page, all) {
      return page.evaluate((a) => {
        for (const [i, x] of Object.entries(a)) {
          const e = document.getElementById('pose-' + i);
          e.value = x;
          e.dispatchEvent(new Event('input'));
        }
      }, all);
    }

    /* 720 と、動きをひかえる設定 */
    p = await open(720, 1000, { still: true });
    ok((await overflow(p)) <= 0, '横はみ出し 720');
    ok(
      await p.evaluate(() => viewer.player.paused && document.getElementById('playLabel').textContent === '動かす'),
      '動きをひかえる設定では止まって始まる',
    );
    await p.waitForTimeout(400);
    await shot(p, 'shot-720', { fullPage: true });
    await p.click('#playpause');
    ok((await rateOf(p)) > 0.5, '動かす で動く');
    await close(p);
    async function rateOf(q) {
      return q.evaluate(async () => {
        const a = viewer.mixer.time;
        await new Promise((r) => setTimeout(r, 800));
        return (viewer.mixer.time - a) / 0.8;
      });
    }
    if (shots) {
      p = await open(740, 360, { touch: true });
      ok((await overflow(p)) <= 0, '横はみ出し 740x360');
      await p.waitForTimeout(500);
      await shot(p, 'shot-land');
      await close(p);
    }

    /* 読みこめないとき */
    p = await open(360, 740, { quiet: true, noLibrary: true });
    ok(
      await until(p, () => /部品を読みこめません/.test(document.getElementById('loadText').textContent)),
      '部品が届かないとき',
    );
    await close(p);
    p = await open(360, 740, { quiet: true, noModel: true });
    ok(
      await until(p, () => /データを読みこめません/.test(document.getElementById('loadText').textContent)),
      'データが届かないとき',
    );
    await close(p);
  }

  await Promise.all([wide(), small()]);
  ok(!errors.length, 'コンソールのエラー', [...new Set(errors)].join(' | '));
  hosts.delete(new URL(url).host);
  ok(
    [...hosts].every((h) => ['fonts.googleapis.com', 'fonts.gstatic.com'].includes(h)),
    '外部の接続先',
    [...hosts].join(),
  );
  await browser.close();
  server.close();
  console.log(`合格 ${pass}  不合格 ${bad.length}`);
  process.exit(bad.length ? 1 : 0);
})().catch((e) => {
  console.error(e.message);
  process.exit(1);
});
