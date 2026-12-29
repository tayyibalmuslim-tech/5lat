// محاكي صغير لـ Firebase للاختبارات بس: دخول + Firestore، وكل عملية بتعدّي على ملف firestore.rules الحقيقي.
// مش بديل عن محاكي Google الرسمي، بس بيفهم كل الصيغ المستخدمة في ملفنا، وأي حقل ناقص بيرفض زي الأصل.
(() => {
  const K = 'fake_fb', load = () => JSON.parse(localStorage.getItem(K) || '{"docs":{},"users":{}}'), store = s => localStorage.setItem(K, JSON.stringify(s));
  const deny = () => Object.assign(new Error('Missing or insufficient permissions.'), { code:'permission-denied' });
  // ── قارئ القواعد ──
  const src = window.RULES_TEXT.replace(/\/\/[^\n]*/g, ''), FN = {}, MATCH = [];
  const js = e => e.replace(/\$\(([^)]+)\)/g, '${$1}').replace(/(getAfter|get|exists)\(\/databases\/\$\{database\}\/documents\/([^)]*)\)/g, (_, f, p) => `${f}(\`${p}\`)`).replace(/(\S+) in (\[[^\]]*\])/g, '$2.includes($1)').replace(/(\S+) is string/g, "(typeof $1 === 'string')").replace(/(\S+) is number/g, "(typeof $1 === 'number')").replace(/([^=!<>])==([^=])/g, '$1===$2').replace(/!=([^=])/g, '!==$1');
  for (const m of src.matchAll(/function (\w+)\(([^)]*)\)\s*\{\s*return ([\s\S]*?);\s*\}/g)) FN[m[1]] = { a:m[2], e:js(m[3]) };
  for (const m of src.matchAll(/match \/(meta|users|mixers|customers|prices|purchases|buyPrices|catalog|photos|costs|floors|moves|finance)\/(\{?\w+\}?)\s*\{([\s\S]*?)\n?\s*\}(?=\s*(?:match|\/\/|\}|$))/g)) MATCH.push({ col:m[1], doc:m[2], allow:[...m[3].matchAll(/allow ([\w, ]+): if ([\s\S]*?);/g)].map(a => ({ ops:a[1].split(',').map(x => x.trim()).flatMap(o => o === 'read' ? ['get', 'list'] : o === 'write' ? ['create', 'update', 'delete'] : [o]), e:js(a[2]) })) });
  const wrap = d => new Proxy(d, { get(t, k) { if (k === 'keys') return () => ({ hasOnly:a => Object.keys(t).every(x => a.includes(x)) }); if (k === 'diff') return o => ({ affectedKeys:() => { const r = o.__raw, ks = [...new Set([...Object.keys(t), ...Object.keys(r)])].filter(x => JSON.stringify(t[x]) !== JSON.stringify(r[x])); return { hasOnly:a => ks.every(x => a.includes(x)), hasAny:a => ks.some(x => a.includes(x)) }; } }); if (k === 'get') return (x, d) => { const v = x in t ? t[x] : d; return v && typeof v === 'object' ? wrap(v) : v; }; if (k === '__raw') return t; if (typeof k === 'symbol') return t[k]; if (!(k in t)) throw new Error('no field ' + k); const v = t[k]; return typeof v === 'string' ? Object.assign(new String(v), {}) && v : v; } });
  String.prototype.size = function () { return this.length; };
  function allowed(op, path, before, after, uid, email, q) {
    const [col, id] = path.split('/'), get = src => p => { if (!src[p]) throw new Error('missing ' + p); return { data:wrap(src[p]) }; };
    const env = { request:{ auth:uid ? { uid, token:{ email } } : null, resource:{ data:after[path] ? wrap(after[path]) : null } }, resource:{ data:q ? wrap(q) : before[path] ? wrap(before[path]) : null }, get:get(before), getAfter:get(after), exists:p => !!before[p] };
    for (const m of MATCH) { if (m.col !== col || (m.doc[0] !== '{' && m.doc !== id)) continue; const v = m.doc[0] === '{' ? m.doc.slice(1, -1) : '_'; for (const a of m.allow) if (a.ops.includes(op)) try { const fns = Object.entries(FN).map(([n, b]) => `const ${n} = (${b.a}) => (${b.e});`).join(''); if (new Function(...Object.keys(env), v, `${fns} return (${a.e});`)(...Object.values(env), id) === true) return true; } catch (e) { /* خطأ في القاعدة = رفض */ } }
    return false;
  }
  window.__rules = { MATCH, FN };
  // ── الدخول ──
  let cur = null; const subs = new Set(), authSubs = [], sess = 'fake_uid', mk = (uid, email) => ({ uid, email, getIdToken:async () => 'tok-' + uid, reauthenticateWithCredential:async c => { if (load().users[c.e].p !== c.p) throw { code:'auth/wrong-password' }; } });
  const setU = (uid, email) => { cur = uid ? mk(uid, email) : null; uid ? localStorage.setItem(sess, JSON.stringify([uid, email])) : localStorage.removeItem(sess); setTimeout(() => authSubs.forEach(f => f(cur)), 0); return { user:cur }; };
  const auth = () => ({ get currentUser() { return cur; }, onAuthStateChanged(f) { authSubs.push(f); const s = JSON.parse(localStorage.getItem(sess) || 'null'); if (s) cur = mk(...s); setTimeout(() => f(cur), 0); },
    async createUserWithEmailAndPassword(e, p) { const s = load(); if (s.users[e]) throw { code:'auth/email-already-in-use' }; const uid = 'u' + (Object.keys(s.users).length + 1); s.users[e] = { uid, p }; store(s); return setU(uid, e); },
    async signInWithEmailAndPassword(e, p) { const u = load().users[e]; if (!u || u.p !== p) throw { code:'auth/invalid-credential' }; return setU(u.uid, e); }, async signOut() { setU(null); }, async sendPasswordResetEmail() {} });
  auth.EmailAuthProvider = { credential:(e, p) => ({ e, p }) };
  // ── Firestore ──
  const can = (op, p, b, a, q) => allowed(op, p, b, a, cur && cur.uid, cur && cur.email, q), clone = o => JSON.parse(JSON.stringify(o));
  function commit(ops) { const s = load(), before = s.docs, after = clone(before); for (const [k, p, d] of ops) { if (k === 'del') delete after[p]; else if (k === 'update') { if (!after[p]) throw { code:'not-found', message:'no doc ' + p }; Object.assign(after[p], clone(d)); } else after[p] = k === 'merge' ? { ...after[p], ...clone(d) } : clone(d); } for (const [k, p] of ops) if (!can(k === 'del' ? 'delete' : before[p] ? 'update' : 'create', p, before, after)) throw deny(); s.docs = after; store(s); subs.forEach(f => f()); }
  const snap = (p, docs) => ({ id:p.split('/')[1], exists:!!docs[p], data:() => docs[p] && clone(docs[p]) });
  const watch = f => { subs.add(f); setTimeout(f, 0); return () => subs.delete(f); };
  addEventListener('storage', () => subs.forEach(f => f()));
  const fs = { enablePersistence:async () => {}, waitForPendingWrites:async () => {}, terminate:async () => {}, clearPersistence:async () => {},
    doc:p => ({ p, async get() { const d = load().docs; if (!can('get', p, d, d)) throw deny(); return snap(p, d); }, async set(v) { commit([['set', p, v]]); }, onSnapshot(cb, bad) { return watch(() => { const d = load().docs; can('get', p, d, d) ? cb(snap(p, d)) : bad && bad(deny()); }); } }),
    collection:c => { const Q = w => ({ onSnapshot(cb, bad) { return watch(() => { const d = load().docs, ks = Object.keys(d).filter(k => k.startsWith(c + '/') && (!w || d[k][w[0]] === w[1])); can('list', c + '/~', d, d, w ? { [w[0]]:w[1] } : {}) ? cb({ forEach:f => ks.forEach(k => f(snap(k, d))) }) : bad && bad(deny()); }); }, get() { return new Promise((res, rej) => { const u = this.onSnapshot(q => { u(); res(q); }, rej); }); } }); return { ...Q(), where:(a, _, v) => Q([a, v]) }; },
    batch() { const o = []; return { set:(r, d, x) => o.push([x && x.merge ? 'merge' : 'set', r.p, d]), update:(r, d) => o.push(['update', r.p, d]), delete:r => o.push(['del', r.p]), async commit() { commit(o); } }; } };
  window.__try = async (k, p, d) => { try { commit([[k, p, d]]); return 'ok'; } catch (e) { return e.code; } };
  window.__read = async p => { try { await fs.doc(p).get(); return 'ok'; } catch (e) { return e.code; } };
  window.__list = (c, f, v) => new Promise(r => { const q = f ? fs.collection(c).where(f, '==', v) : fs.collection(c); q.get().then(x => { let n = 0; x.forEach(() => n++); r(n); }, e => r(e.code)); });
  window.firebase = { initializeApp() {}, auth, firestore:() => fs };
})();
