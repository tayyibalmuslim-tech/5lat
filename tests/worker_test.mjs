// اختبار سيرفر QP: npm i miniflare@3  ثم  node tests/worker_test.mjs   (QP وGoogle وهميين، وقاعدة D1 محلية حقيقية)
import { createRequire } from 'node:module'; import { readFileSync } from 'node:fs'; import { generateKeyPairSync, createSign } from 'node:crypto'; import { createServer } from 'node:http';
const { Miniflare, Response } = createRequire(process.cwd() + '/')('miniflare');
const P = 'mixers-x', { publicKey, privateKey } = generateKeyPairSync('rsa', { modulusLength:2048 }), jwk = { ...publicKey.export({ format:'jwk' }), kid:'k1', alg:'RS256' };
const e = o => Buffer.from(JSON.stringify(o)).toString('base64url'), sign = (c = {}, key = privateKey) => { const n = Math.floor(Date.now() / 1000), b = e({ alg:'RS256', kid:'k1' }) + '.' + e({ aud:P, iss:'https://securetoken.google.com/' + P, sub:'u1', iat:n - 5, exp:n + 3600, ...c }); return b + '.' + createSign('RSA-SHA256').update(b).sign(key).toString('base64url'); };
const Q = { orders:[{ serial:777, referenceID:1, full_name:'طلب عطور', status:'Pending', phone:'01000000000', total_amount:500 }], next:14801912, mode:'', logins:0, posts:0, status:{ u1:'active', u2:'pending', u3:'active', u4:'active' }, perms:{ u3:{ mixers:2, orders:1 }, u4:{ mixers:2 } } };
async function outbound(req) {
  const u = new URL(req.url), J = (o, status = 200) => new Response(JSON.stringify(o), { status, headers:{ 'Content-Type':'application/json' } });
  if (u.host === 'www.googleapis.com') return J({ keys:[jwk] });
  if (u.host === 'firestore.googleapis.com') { const id = u.pathname.split('/').pop(); return Q.status[id] ? J({ fields:{ status:{ stringValue:Q.status[id] }, role:{ stringValue:'staff' }, ...(Q.perms[id] ? { perms:{ mapValue:{ fields:Object.fromEntries(Object.entries(Q.perms[id]).map(([k, v]) => [k, { integerValue:String(v) }])) } } } : {}) } }) : J({}, 404); }
  const p = u.pathname.replace('/integration/', ''), b = ['POST', 'PATCH'].includes(req.method) ? await req.json() : null;
  if (p === 'token') { Q.logins++; return b.password === 'pw' ? J({ token:'T' + Q.logins }) : J({ detail:'bad' }, 400); }
  if (req.headers.get('Authorization') !== 'Bearer T' + Q.logins) return J({}, 401);
  if (p === 'cities') return J([{ id:1, name:'القاهره' }, { id:2, name:'اسكندريه' }]);
  if (p === 'order' && req.method === 'POST') { Q.posts++; if (Q.mode === 'reject') return J({ phone:['غلط'] }, 400); const o = { serial:Q.next++, ...b, status:'Pending' }; Q.orders.push(o); return Q.mode === 'lost' ? J({}, 502) : J(o); }
  if (p === 'order') return J({ results:Q.orders.filter(o => String(o.referenceID) === u.searchParams.get('referenceID')) });
  if (p.startsWith('order/')) { const i = Q.orders.findIndex(o => String(o.serial) === p.slice(6)); if (i < 0) return J({}, 404); if (req.method === 'DELETE') { if (Q.orders[i].status !== 'Pending') return J({ message:'Only pending' }, 400); Q.orders.splice(i, 1); return J({}); } return J(Q.orders[i]); }
  if (p === 'waybills') { Q.printed = u.searchParams.get('serials'); return new Response('%PDF-1.4', { headers:{ 'Content-Type':'application/pdf' } }); }
  return J({}, 404);
}
const mf = new Miniflare({ modules:true, script:readFileSync(new URL('../server/worker.js', import.meta.url), 'utf8'), compatibilityDate:'2025-01-01', d1Databases:['DB'], outboundService:outbound, bindings:{ QP_USERNAME:'u', QP_PASSWORD:'pw', FIREBASE_PROJECT_ID:P, QP_PRICES:'{"القاهرة":85,"الإسكندرية":100}', EXTRA_KG:'4', MAX_SHIPS_PER_DAY:'4' } });
let n = 0, bad = 0; const ok = (t, c, x) => { n++; console.log((c ? '✓ ' : '✗ ') + t, c ? '' : JSON.stringify(x)); if (!c) bad++; };
const T = sign(), api = async (p, b = {}, t = T) => { const r = await mf.dispatchFetch('http://w/api/' + p, { method:'POST', body:JSON.stringify(b), headers:t ? { Authorization:'Bearer ' + t } : {} }); return { s:r.status, h:r.headers, b:p === 'waybills' && r.ok ? await r.text() : await r.json() }; };
const O = { ref:'K-abc-111', name:'كريم', phone:'٠١٢١٢٣٤٥٦٧٨', city:'الإسكندرية', address:'سموحة شارع 14 مايو', cod:1000, weight:3, desc:'خلاط براون مجدد' }; let r;
r = await (await mf.dispatchFetch('http://w/')).text(); ok('صفحة الحالة جاهزة', r.includes('جاهز'), r);
ok('من غير دخول بيترفض', (await api('status', {}, '')).s === 401); ok('توكن مزوّر بيترفض', (await api('status', {}, sign({}, generateKeyPairSync('rsa', { modulusLength:2048 }).privateKey))).s === 401); ok('توكن مشروع تاني بيترفض', (await api('status', {}, sign({ aud:'other' }))).s === 401); ok('توكن منتهي بيترفض', (await api('status', {}, sign({ exp:100 }))).s === 401);
ok('المستني موافقة بيترفض', (await api('status', {}, sign({ sub:'u2' }))).s === 403); r = await api('status'); ok('الموافق عليه بيدخل', r.s === 200 && r.b.ok, r); ok('CORS للموقع بتاعنا بس', r.h.get('access-control-allow-origin') === 'https://tayyibalmuslim-tech.github.io');
r = await api('ship', O, sign({ sub:'u3' })); ok('اللي من غير صلاحية شحن مايسجّلش شحنة', r.s === 403 && Q.posts === 0, r); ok('ولا يلغي ولا يطبع', (await api('stop', { ref:'x' }, sign({ sub:'u3' }))).s === 403 && (await api('waybills', { refs:[] }, sign({ sub:'u3' }))).s === 403); ok('اللي بيحجز بيشوف المدن', (await api('cities', {}, sign({ sub:'u3' }))).s === 200); ok('الفني مايشوفش المدن', (await api('cities', {}, sign({ sub:'u4' }))).s === 403);
r = await api('cities'); ok('المدن بأسعارها', r.b.list[1].p === 100 && r.b.extraKg === 4, r.b);
r = await api('ship', { ...O, phone:'010' }); ok('موبايل غلط بيترفض قبل QP', r.s === 400 && Q.posts === 0, r); r = await api('ship', { ...O, city:'المريخ' }); ok('مدينة مش عند QP بتترفض', r.s === 400 && Q.posts === 0, r);
r = await api('ship', O); const last = Q.orders.at(-1); ok('الشحنة اتسجلت بتقدير الوزن', r.s === 200 && r.b.serial === '14801912' && r.b.cost === 108, r); ok('رقم المرجع بعيد عن أرقام العطور', last.referenceID > 5000000, last); ok('المدينة اتبعتت بالاسم اللي عند QP', last.city === 'اسكندريه' && last.phone === '01212345678' && last.weight === '3.00', last);
await api('ship', O); ok('نفس الطلب مرتين = شحنة واحدة', Q.posts === 1, Q.posts);
r = await api('track', { refs:['K-abc-111', 'S-777', '777'] }); ok('المتابعة بترجّع شحنات الخلاطات بس', r.b.list.length === 1 && r.b.list[0].st === 1, r.b); r = await api('stop', { ref:'777' }); ok('إلغاء برقم شحنة عطور مش بيعمل حاجة', Q.orders.some(o => o.serial === 777));
Q.logins++; r = await api('track', { refs:['K-abc-111'] }); ok('لو جلسة QP انتهت بيدخل تاني لوحده', r.b.list.length === 1, r);
r = await api('waybills', { refs:['K-abc-111'] }); ok('البوليصة PDF', r.b.startsWith('%PDF') && Q.printed === '14801912', r);
last.status = 'Out For Delivery'; r = await api('stop', { ref:'K-abc-111' }); ok('إلغاء شحنة خرجت بيترفض', r.s === 409, r); last.status = 'Pending'; r = await api('stop', { ref:'K-abc-111' }); ok('إلغاء شحنة لسه ما خرجتش', r.b.ok && Q.orders.length === 1, r);
Q.mode = 'reject'; r = await api('ship', { ...O, ref:'K-rej-1' }); ok('رفض QP بيوصل بسببه', r.s === 400 && r.b.error.includes('غلط'), r); Q.mode = 'lost'; r = await api('ship', { ...O, ref:'K-lost-1' }); ok('رد ضايع بيقول جرّب تاني', r.s === 502, r); Q.mode = '';
r = await api('ship', { ...O, ref:'K-lost-1' }); ok('إعادة فورية بتستنى', r.s === 409, r); const d1 = await mf.getD1Database('DB'); await d1.prepare('UPDATE mixer_ships SET at = 0 WHERE serial IS NULL').run(); const before = Q.posts; r = await api('ship', { ...O, ref:'K-lost-1' }); ok('بعدها لقى الشحنة القديمة وما كررهاش', r.s === 200 && Q.posts === before, r);
await api('ship', { ...O, ref:'K-day-2' }); await api('ship', { ...O, ref:'K-day-3' }); r = await api('ship', { ...O, ref:'K-day-4' }); ok('حد الشحنات اليومي شغال', r.s === 429, r);
await mf.dispose(); console.log(`\n${n - bad} من ${n} نجحوا`); process.exit(bad ? 1 : 0);
