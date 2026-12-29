// 🚚 سيرفر الربط بين داش بورد الخلاطات و QP Express (Cloudflare Worker)
// ─────────────────────────────────────────────────────────────────────
// • ليه سيرفر؟ لأن المستودع والصفحة عامين، وباسورد QP لازم يفضل مخفي في Cloudflare.
// • كل طلب لازم ييجي من حساب مسجّل في الداش بورد والأدمن موافق عليه.
// • حساب QP ممكن يكون عليه شغل تاني، فالسيرفر ده ما بيلمسش غير الشحنات اللي هو اللي سجّلها (جدول mixer_ships).
//
// المطلوب في Settings ← Variables and Secrets:
//   QP_USERNAME , QP_PASSWORD   (Secret)
//   FIREBASE_PROJECT_ID         (Text) رقم مشروع Firebase، زي ما هو في config.js
//   QP_PRICES                   (Text، اختياري) أسعار الشحن: {"القاهرة":85,"الجيزة":85}
//   EXTRA_KG                    (Text، اختياري) سعر الكيلو الزيادة بعد أول كيلو
//   MAX_SHIPS_PER_DAY           (Text، اختياري) أقصى شحنات في اليوم، والافتراضي 30
//   ALLOWED_ORIGIN              (Text، اختياري) والافتراضي https://tayyibalmuslim-tech.github.io
// وفي Bindings: قاعدة D1 باسم DB
const QP_API = 'https://api.qpxpress.com/integration/';
const REF_BASE = 5000000;   // أرقام الخلاطات عند QP بتبدأ من هنا، عشان ما تتلخبطش مع أي سيستم تاني على نفس الحساب
const QP_ST = { pending:1, outfordeliver:2, outfordelivery:2, deliverd:3, delivered:3, hold:4, undeliverd:5, undelivered:5, rejected:6 };
class Err extends Error { constructor(m, status = 400) { super(m); this.status = status; } }

const norm = s => String(s || '').trim().replace(/[أإآ]/g, 'ا').replace(/ة/g, 'ه').replace(/ى/g, 'ي').split(/\s+/).map(w => w.replace(/^ال(?=.{2})/, '')).join('');
const clean = (v, n) => String(v == null ? '' : v).replace(/[\u0000-\u001f<>]/g, ' ').replace(/\p{Extended_Pictographic}/gu, '').replace(/\s+/g, ' ').trim().slice(0, n);
const digits = v => String(v || '').replace(/[٠-٩]/g, d => d.charCodeAt(0) - 1632).replace(/\D/g, '').replace(/^(00)?20(?=1\d{9}$)/, '').replace(/^(?=1\d{9}$)/, '0');

// ──────── 🔐 التأكد من حساب اللي بيطلب ────────
let jwks = null; const okUsers = new Map();
const b64 = s => Uint8Array.from(atob(s.replace(/-/g, '+').replace(/_/g, '/')), c => c.charCodeAt(0));
const b64json = s => JSON.parse(new TextDecoder().decode(b64(s)));
async function getJwks(force) {
  if (!force && jwks && jwks.exp > Date.now()) return jwks.keys;
  const r = await fetch('https://www.googleapis.com/service_accounts/v1/jwk/securetoken@system.gserviceaccount.com');
  if (!r.ok) throw new Err('مش قادر أتأكد من الحساب دلوقتي', 502);
  jwks = { keys: (await r.json()).keys, exp: Date.now() + 36e5 }; return jwks.keys;
}
async function auth(env, req) {
  const P = env.FIREBASE_PROJECT_ID, t = (req.headers.get('Authorization') || '').replace(/^Bearer /, ''), p = t.split('.');
  if (!P) throw new Err('FIREBASE_PROJECT_ID ناقص في Cloudflare', 500);
  let h, c; try { h = b64json(p[0]); c = b64json(p[1]); } catch (e) { throw new Err('سجّل دخول الأول', 401); }
  const now = Date.now() / 1000;
  if (p.length !== 3 || h.alg !== 'RS256' || c.aud !== P || c.iss !== 'https://securetoken.google.com/' + P || !c.sub || !(c.exp > now) || !(c.iat <= now + 60)) throw new Err('الجلسة انتهت، سجّل دخول تاني', 401);
  const key = (await getJwks()).find(k => k.kid === h.kid) || (await getJwks(true)).find(k => k.kid === h.kid);
  if (!key) throw new Err('الجلسة انتهت، سجّل دخول تاني', 401);
  const k = await crypto.subtle.importKey('jwk', key, { name: 'RSASSA-PKCS1-v1_5', hash: 'SHA-256' }, false, ['verify']);
  if (!await crypto.subtle.verify('RSASSA-PKCS1-v1_5', k, b64(p[2]), new TextEncoder().encode(p[0] + '.' + p[1]))) throw new Err('سجّل دخول الأول', 401);
  const hit = okUsers.get(c.sub); if (hit && hit.exp > Date.now()) return hit;
  // موافقة الأدمن: بنقراها من Firestore بصلاحية المستخدم نفسه
  const r = await fetch(`https://firestore.googleapis.com/v1/projects/${encodeURIComponent(P)}/databases/(default)/documents/users/${encodeURIComponent(c.sub)}`, { headers: { Authorization: 'Bearer ' + t } });
  const u = r.ok ? await r.json() : null;
  if (!u || !u.fields || !u.fields.status || u.fields.status.stringValue !== 'active') throw new Err('الحساب ده مستني موافقة الأدمن', 403);
  // نفس أرقام الصلاحيات في التطبيق. الموظف اللي لسه ما اتحددتش صلاحياته مسموح له بالشحن زي الافتراضي
  const adm = u.fields.role && u.fields.role.stringValue === 'admin', p2 = u.fields.perms && u.fields.perms.mapValue && u.fields.perms.mapValue.fields, lv = k => adm ? 9 : u.fields.perms ? Number(((p2 || {})[k] || {}).integerValue || 0) : 1;
  const me = { uid:c.sub, exp:Date.now() + 6e4, orders:lv('orders') >= 1, ship:lv('ship') >= 1 }; okUsers.set(c.sub, me); return me;
}

// ──────── QP ────────
let tok = null, cityCache = null;
const ready = env => !!(env.QP_USERNAME && env.QP_PASSWORD);
const qpMsg = (j, s) => { if (s === 429) return 'QP بتقول الطلبات كتير، استنى دقيقة'; const f = v => Array.isArray(v) ? v.map(f).join('، ') : v && typeof v === 'object' ? Object.entries(v).map(([k, x]) => `${k}: ${f(x)}`).join(' | ') : String(v); return clean(j ? f(j.message || j.detail || j) : '', 200) || `QP ردت بـ${s}`; };
class QpErr extends Err { constructor(m, qp) { super(m, qp >= 400 && qp < 500 && qp !== 401 && qp !== 403 ? qp : 502); this.qp = qp; } }
async function qpFetch(url, o) { try { return await fetch(url, { ...o, signal: AbortSignal.timeout(20000) }); } catch (e) { throw new QpErr('QP ما ردتش', 0); } }
async function login(env) {
  if (!ready(env)) throw new Err('QP لسه مش مربوطة. حط QP_USERNAME و QP_PASSWORD في Cloudflare.');
  const r = await qpFetch(QP_API + 'token', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ username: env.QP_USERNAME, password: env.QP_PASSWORD }) });
  const j = await r.json().catch(() => null);
  if (r.status >= 500) throw new QpErr('سيرفر QP واقع دلوقتي', 0);
  if (!r.ok || !j || !j.token) throw new Err('QP رفضت الدخول. راجع QP_USERNAME و QP_PASSWORD في Cloudflare.');
  return tok = { v: j.token, exp: Date.now() + 12 * 36e5 };
}
async function qp(env, method, path, body, raw) {
  for (let i = 0; ; i++) {
    const t = !i && tok && tok.exp > Date.now() ? tok : await login(env);
    const r = await qpFetch(QP_API + path, { method, headers: { Authorization: 'Bearer ' + t.v, ...(body ? { 'Content-Type': 'application/json' } : {}) }, body: body ? JSON.stringify(body) : undefined });
    if (r.status === 401 && !i) continue;
    if (raw && r.ok) return r;
    const j = await r.json().catch(() => null);
    if (!r.ok) throw new QpErr(qpMsg(j, r.status), r.status);
    return j;
  }
}
// شكل رد QP مش مكتوب في التوثيق، فبنقرا أكتر من اسم للخانة
const one = j => { const x = j && (j.order || j.data || j.result) || j; return Array.isArray(x) ? x[0] : x; };
const list = j => Array.isArray(j) ? j : (j && (j.results || j.data || j.orders)) || [];
const pick = (o, keys) => { for (const k of keys) if (o && o[k] != null && o[k] !== '') return o[k]; return null; };
const serialOf = o => { const v = pick(o, ['serial', 'order_serial', 'Serial', 'serial_number']); return v != null && /^\d+$/.test(String(v)) ? String(v) : ''; };
const feesOf = o => { const v = Number(pick(o, ['total_fees', 'totalFees', 'fees', 'shipping_fees', 'delivery_fees'])); return v > 0 ? v : null; };
const stOf = o => { let v = pick(o, ['status', 'order_status', 'status_name']); if (v && typeof v === 'object') v = v.id != null ? v.id : v.name; if (/^[1-6]$/.test(String(v))) return Number(v); return QP_ST[String(v || '').toLowerCase().replace(/[^a-z]/g, '')] || null; };

async function db(env) {
  if (!env.DB) throw new Err('قاعدة D1 باسم DB ناقصة في Bindings', 500);
  await env.DB.prepare('CREATE TABLE IF NOT EXISTS mixer_ships (id INTEGER PRIMARY KEY AUTOINCREMENT, ref TEXT UNIQUE NOT NULL, serial TEXT, cod REAL, cost REAL, st INTEGER, by_uid TEXT, at INTEGER NOT NULL, made INTEGER NOT NULL)').run();
  return env.DB;
}
const rowOf = (d, ref) => d.prepare('SELECT * FROM mixer_ships WHERE ref = ?').bind(ref).first();
const rowsOf = async (d, refs) => (await d.prepare('SELECT * FROM mixer_ships WHERE serial IS NOT NULL AND ref IN (SELECT value FROM json_each(?))').bind(JSON.stringify(refs)).all()).results || [];
const out = r => ({ ref: r.ref, serial: r.serial, st: r.st || 1, cost: r.cost, cod: r.cod });

async function cities(env) {
  if (cityCache && cityCache.exp > Date.now()) return cityCache.l;
  const l = [...new Set(list(await qp(env, 'GET', 'cities')).map(c => String(c && c.name || '').trim()).filter(Boolean))];
  if (!l.length) throw new QpErr('قايمة مدن QP رجعت فاضية', 0);
  cityCache = { l, exp: Date.now() + 864e5 }; return l;
}
function prices(env) { try { return Object.fromEntries(Object.entries(JSON.parse(env.QP_PRICES || '{}')).map(([k, v]) => [norm(k), Number(v)])); } catch (e) { return {}; } }
const estimate = (env, city, w) => { const p = prices(env)[norm(city)]; return p ? p + (Number(env.EXTRA_KG) || 0) * Math.max(0, Math.ceil(w) - 1) : null; };

async function save(d, env, row, o, cod, est) {
  const serial = serialOf(o); let x = o, cost = feesOf(o);
  if (cost == null) try { x = one(await qp(env, 'GET', 'order/' + serial)); cost = feesOf(x); } catch (e) { /* هنستخدم التقدير */ }
  await d.prepare('UPDATE mixer_ships SET serial = ?, cod = ?, cost = ?, st = ? WHERE id = ?').bind(serial, cod, cost != null ? cost : est, stOf(x) || 1, row.id).run();
  return out(await rowOf(d, row.ref));
}
async function find(env, id, phone, cod) {
  const key = o => pick(o, ['referenceID', 'reference_id', 'referenceId', 'reference']);
  return list(await qp(env, 'GET', 'order?page_size=10&referenceID=' + (REF_BASE + id))).find(o => serialOf(o) && (key(o) != null ? String(key(o)) === String(REF_BASE + id) : phone && digits(o.phone) === phone && Math.round(Number(pick(o, ['total_amount', 'total']))) === cod)) || null;
}

async function ship(env, b, uid) {
  const ref = String(b.ref || ''), phone = digits(b.phone), phone2 = digits(b.phone2), cod = Math.round(Number(b.cod)), w = Number(b.weight), name = clean(b.name, 100), address = clean(b.address, 300);
  if (!/^K-[\w-]{3,60}$/.test(ref)) throw new Err('رقم الطلب مش مظبوط');
  if (!name || !address) throw new Err('الاسم أو العنوان ناقص');
  if (!/^01[0125]\d{8}$/.test(phone)) throw new Err('رقم الموبايل مش مظبوط');
  if (!(cod >= 0 && cod <= 30000)) throw new Err('مبلغ التحصيل مش مظبوط');
  if (!(w > 0 && w <= 50)) throw new Err('الوزن مش مظبوط');
  const d = await db(env); let row = await rowOf(d, ref);
  if (row && row.serial) return out(row);
  const l = await cities(env), city = l.find(n => norm(n) === norm(b.city));
  if (!city) throw new Err(`مدينة «${clean(b.city, 40)}» مش في قايمة QP. اختارها من القايمة.`);
  const est = estimate(env, city, w);
  if (!row) {
    const max = Number(env.MAX_SHIPS_PER_DAY) || 30, n = await d.prepare('SELECT COUNT(*) AS n FROM mixer_ships WHERE made > ?').bind(Date.now() - 864e5).first();
    if (n.n >= max) throw new Err(`وصلت لأقصى عدد شحنات في اليوم (${max}). كلّم صاحب حساب QP.`, 429);
    const ins = await d.prepare('INSERT OR IGNORE INTO mixer_ships (ref, by_uid, at, made) VALUES (?, ?, ?, ?)').bind(ref, uid, Date.now(), Date.now()).run();
    if (!ins.meta.changes) throw new Err('الشحنة بتتسجل دلوقتي. استنى ثواني وجرّب تاني.', 409);
    row = await rowOf(d, ref);
  } else {
    // محاولة قديمة ما عرفناش نتيجتها: ندوّر عليها عند QP قبل ما نسجّل تاني
    const u = await d.prepare('UPDATE mixer_ships SET at = ? WHERE id = ? AND serial IS NULL AND at < ?').bind(Date.now(), row.id, Date.now() - 45000).run();
    if (!u.meta.changes) throw new Err('الشحنة بتتسجل دلوقتي. استنى دقيقة وجرّب تاني.', 409);
    const old = await find(env, row.id, phone, cod).catch(() => { throw new QpErr('مش قادر أتأكد من QP لو الشحنة اتسجلت قبل كده. جرّب بعد دقيقة.', 0); });
    if (old) return save(d, env, row, old, cod, est);
  }
  const notes = [clean(b.notes, 150), /^01[0125]\d{8}$/.test(phone2) && 'رقم تاني: ' + phone2].filter(Boolean).join(' - ');
  let o;
  try { o = one(await qp(env, 'POST', 'order', { full_name: name, phone, address, city, total_amount: cod, shipment_contents: clean(b.desc, 250) || 'خلاط مجدد', weight: w.toFixed(2), notes, order_date: new Date().toISOString(), referenceID: REF_BASE + row.id })); }
  catch (e) {
    if (e.qp === undefined || (e.qp >= 400 && e.qp < 500)) { await d.prepare('DELETE FROM mixer_ships WHERE id = ? AND serial IS NULL').bind(row.id).run(); throw e.qp === undefined ? e : new QpErr('QP رفضت الشحنة: ' + e.message, e.qp); }
    throw new QpErr('QP ما ردتش على التسجيل. جرّب بعد دقيقة، والسيستم هيتأكد الأول إنها ما اتسجلتش.', 0);
  }
  if (!serialOf(o)) o = await find(env, row.id, phone, cod).catch(() => null);
  if (!o) throw new QpErr('QP قبلت الشحنة بس ما بعتتش رقمها. جرّب بعد دقيقة عشان نجيبه، ومتسجلهاش بإيدك.', 0);
  return save(d, env, row, o, cod, est);
}
// QP بتسمح بالإلغاء للشحنة اللي لسه Pending بس
async function stop(env, b) {
  const d = await db(env), row = await rowOf(d, String(b.ref || '')); if (!row) return { ok: true };
  let serial = row.serial;
  if (!serial) { const o = await find(env, row.id); serial = o ? serialOf(o) : ''; }
  if (serial) try { await qp(env, 'DELETE', 'order/' + serial); }
  catch (e) { if (!e.qp || e.qp === 429) throw e; if (e.qp !== 404) throw new Err(e.message + ' (QP بتلغي الشحنة اللي لسه ما خرجتش بس)', 409); }
  await d.prepare('UPDATE mixer_ships SET ref = ?, serial = ? WHERE id = ?').bind(`${row.ref}~${row.id}`, serial || null, row.id).run(); return { ok: true };
}
async function track(env, b) {
  const d = await db(env), res = [], rows = await rowsOf(d, (Array.isArray(b.refs) ? b.refs : []).map(String).slice(0, 35));
  if (rows.length && !(tok && tok.exp > Date.now())) await login(env);
  for (let i = 0; i < rows.length; i += 5) await Promise.all(rows.slice(i, i + 5).map(async r => {
    try {
      const o = one(await qp(env, 'GET', 'order/' + r.serial)), st = stOf(o) || r.st, fee = feesOf(o), cost = fee != null ? fee : r.cost;
      if (st !== r.st || cost !== r.cost) await d.prepare('UPDATE mixer_ships SET st = ?, cost = ? WHERE id = ?').bind(st, cost, r.id).run();
      res.push({ ref: r.ref, serial: r.serial, st, cost });
    } catch (e) { if (e.qp === 404) res.push({ ref: r.ref, serial: r.serial, gone: true }); }
  }));
  return { list: res };
}
async function waybills(env, b) {
  const rows = await rowsOf(await db(env), (Array.isArray(b.refs) ? b.refs : []).map(String).slice(0, 100));
  if (!rows.length) throw new Err('مفيش شحنات تتطبع', 404);
  return qp(env, 'GET', 'waybills?serials=' + rows.map(r => r.serial).join(','), null, true);
}

export default {
  async fetch(req, env) {
    const origin = env.ALLOWED_ORIGIN || 'https://tayyibalmuslim-tech.github.io';
    const cors = { 'Access-Control-Allow-Origin': origin, 'Access-Control-Allow-Headers': 'Authorization, Content-Type', 'Access-Control-Allow-Methods': 'POST, OPTIONS', 'Access-Control-Max-Age': '86400', Vary: 'Origin' };
    const json = (o, status = 200) => new Response(JSON.stringify(o), { status, headers: { ...cors, 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' } });
    const path = new URL(req.url).pathname;
    if (req.method === 'OPTIONS') return new Response(null, { headers: cors });
    if (req.method === 'GET' && path === '/') {
      const miss = [!env.DB && 'DB', !env.QP_USERNAME && 'QP_USERNAME', !env.QP_PASSWORD && 'QP_PASSWORD', !env.FIREBASE_PROJECT_ID && 'FIREBASE_PROJECT_ID'].filter(Boolean);
      return new Response(miss.length ? 'ناقص: ' + miss.join(' ، ') : 'السيرفر جاهز ✅', { headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
    }
    if (req.method !== 'POST' || !path.startsWith('/api/')) return json({ error: 'مش موجود' }, 404);
    try {
      const me = await auth(env, req), uid = me.uid, b = await req.json().catch(() => ({})) || {};
      if (!me.ship && path !== '/api/status' && !(path === '/api/cities' && me.orders)) throw new Err('الشحن مش من صلاحيات حسابك. كلّم الأدمن.', 403);
      switch (path.slice(5)) {
        case 'status': return json({ ok: ready(env) });
        case 'cities': { const p = prices(env); return json({ list: (await cities(env)).map(n => ({ n, p: p[norm(n)] || null })), extraKg: Number(env.EXTRA_KG) || 0 }); }
        case 'ship': return json(await ship(env, b, uid));
        case 'stop': return json(await stop(env, b));
        case 'track': return json(await track(env, b));
        case 'waybills': { const r = await waybills(env, b); return new Response(r.body, { headers: { ...cors, 'Content-Type': 'application/pdf', 'Cache-Control': 'no-store' } }); }
        default: return json({ error: 'مش موجود' }, 404);
      }
    } catch (e) { if (!(e instanceof Err)) console.error(e); return json({ error: e instanceof Err ? e.message : 'حصل خطأ في السيرفر' }, e instanceof Err ? e.status : 500); }
  }
};
