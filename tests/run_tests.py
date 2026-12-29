#!/usr/bin/env python3
"""اختبارات الداش بورد: python3 tests/run_tests.py  (محتاج playwright)
بتشغّل index.html الحقيقي مع tests/fake_firebase.js، وكل عملية بتعدّي على firestore.rules."""
import http.server, threading, functools, pathlib, json, sys, re
from playwright.sync_api import sync_playwright
ROOT = pathlib.Path(__file__).resolve().parent.parent; SHOTS = sys.argv[1] if len(sys.argv) > 1 else None
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(H, directory=str(ROOT))); threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f'http://127.0.0.1:{srv.server_port}/'; FAKE = 'window.RULES_TEXT=' + json.dumps((ROOT/'firestore.rules').read_text()) + ';\n' + (ROOT/'tests/fake_firebase.js').read_text()
bad = []; n = 0
def ok(name, cond, extra=''):
    global n; n += 1; print(('✓ ' if cond else '✗ ') + name + ('' if cond else f'   {extra}')); cond or bad.append(name)
def route(ctx):
    def h(r):
        u = r.request.url
        if u.startswith(URL): return r.fulfill(body="window.FIREBASE_CONFIG={apiKey:'x',projectId:'t'}", content_type='text/javascript') if u.endswith('config.js') else r.continue_()
        if 'firebase-app-compat' in u: return r.fulfill(body=FAKE, content_type='text/javascript')
        if 'gstatic.com/firebasejs' in u: return r.fulfill(body='', content_type='text/javascript')
        if 'qp.test.dev' in u: return qp(r)
        return r.abort()
    ctx.route('**/*', h)
QP = {'st': 1, 'calls': [], 'fail': False}
def qp(r):
    a = {'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': '*'}
    if r.request.method == 'OPTIONS': return r.fulfill(status=200, headers=a)
    p = r.request.url.split('/api/')[1]; b = json.loads(r.request.post_data or '{}'); QP['calls'].append((p, b, r.request.headers.get('authorization')))
    if QP['fail']: return r.fulfill(status=502, headers=a, json={'error': 'QP ما ردتش على التسجيل'})
    o = {'status': {'ok': True}, 'cities': {'list': [{'n': 'القاهرة', 'p': 85}, {'n': 'الإسكندرية', 'p': 100}], 'extraKg': 4}, 'ship': {'ref': b.get('ref'), 'serial': '14801912', 'st': 1, 'cost': 108}, 'stop': {'ok': True}, 'track': {'list': [{'ref': x, 'serial': '14801912', 'st': QP['st'], 'cost': 108} for x in b.get('refs', [])]}}[p]
    r.fulfill(status=200, headers=a, json=o)
IDENT = '''() => { const c = calc(), a = c.cash + c.stock + c.loose + c.recv - c.held, b = c.capital - c.drawn + c.profit; return [Math.round(a*100)/100, Math.round(b*100)/100]; }'''

with sync_playwright() as pw:
    br = pw.chromium.launch(); ctx = br.new_context(viewport={'width': 390, 'height': 844}, locale='ar-EG', timezone_id='Africa/Cairo'); route(ctx); pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: m.type == 'error' and 'ERR_FAILED' not in m.text and 'Failed to load' not in m.text and errs.append(m.text)); pg.set_default_timeout(6000)
    dlg = lambda: pg.locator('dialog').last
    def fill(**k):
        for a, v in k.items(): dlg().locator(f'[name={a}]').fill(str(v))
    def submit(): dlg().locator('.df button').first.click(); pg.wait_for_timeout(150)
    act = lambda a, scope='#mx': pg.locator(f'{scope} [data-act={a}]').first.click()
    seg = lambda t: dlg().locator('.seg span', has_text=t).first.click()
    tab = lambda t: pg.locator(f'nav [data-id={t}]').click()
    def close(): 
        while pg.locator('dialog').count(): pg.locator('dialog').last.locator('[data-x]').first.click(); pg.wait_for_timeout(80)
    calc = lambda: pg.evaluate('() => { const c = calc(); return {cash:c.cash,profit:c.profit,stock:c.stock,loose:c.loose,recv:c.recv,held:c.held,ppl:Object.fromEntries(Object.values(c.ppl).map(p=>[p.name,Math.round(p.balance*100)/100]))}; }')
    def ident(where): a, b = pg.evaluate(IDENT); ok(f'الميزان مظبوط: {where}', a == b, (a, b))
    mix = lambda i: pg.evaluate('n => Object.values(S.mixers).find(m => m.no === n)', i)
    def join(name, email):
        pg.wait_for_selector('[data-form=login]'); pg.click('[data-act=gate][data-id=join]'); pg.fill('#i_name', name); pg.fill('#i_email', email); pg.fill('#i_pass', 'password1'); pg.click('[data-form=join] button')
    def login(email): pg.wait_for_selector('[data-form=login]'); pg.fill('#i_email', email); pg.fill('#i_pass', 'password1'); pg.click('[data-form=login] button')
    def logout(): pg.click('#accBtn'); act('logout', 'dialog'); pg.wait_for_selector('[data-form=login]')

    print('— الدخول والأدمن'); pg.goto(URL); join('صاحب الورشة', 'a@x.com'); pg.wait_for_selector('body.in')
    ok('أول حساب بقى أدمن', pg.evaluate('S.me.role') == 'admin'); ok('الأدمن شايف 6 تبويبات', pg.locator('nav button').count() == 6)
    logout(); join('موظف', 'b@x.com'); pg.wait_for_selector('text=مستني موافقة الأدمن'); ok('تاني حساب مستني موافقة', True)
    ok('المستني مش بيقرا الخلاطات', pg.evaluate("__read('mixers/z')") == 'permission-denied')
    ok('المستني مايقدرش يوافق على نفسه', pg.evaluate("__try('update','users/u2',{status:'active'})") == 'permission-denied')
    ok('محدش يقدر ياخد مكان الأدمن', pg.evaluate("__try('set','meta/app',{admin:'u2',at:1})") == 'permission-denied')
    pg.click('[data-act=logout]'); login('a@x.com'); pg.wait_for_selector('body.in'); pg.wait_for_selector('text=عايز يدخل التطبيق')
    tab('ctl'); act('perms', 'main'); submit(); ok('الأدمن وافق على الموظف', pg.evaluate("S.users.u2.status") == 'active')
    ok('الأدمن مايقدرش يوقّف نفسه', pg.evaluate("__try('update','users/u1',{status:'blocked'})") == 'permission-denied')

    print('— المساهمين ورأس المال'); tab('people'); act('shares', 'main'); dlg().locator('[data-add]').click(); fill(n_0='علي', p_0='60', n_1='سعيد', p_1='30'); submit(); ok('90% بترفض', 'لازم يبقى 100' in dlg().locator('.err').inner_text())
    fill(p_1='٤٠'); submit(); ok('الأرقام العربي بتتقبل', pg.evaluate("Object.values(calc().pct).sort().join()") == '40,60')
    for i, a in ((0, 3000), (1, 2000)): act('move', 'main') if False else pg.locator('main [data-act=move][data-id=cap]').first.click(); dlg().locator('[name=partnerId]').select_option(index=i); fill(amount=a); submit()
    ok('رأس المال دخل السيولة', calc()['cash'] == 5000, calc())

    print('— الخلاطات والمشتريات التلقائية'); tab('mixers')
    need = lambda k: dlg().locator(f'[data-comp={k}] [data-need]').click()
    pick = lambda label, n=-1: dlg().locator('select[data-item]').nth(n).select_option(label=label)
    def newpart(name, spec=''): pick('+ ضيف قطعة جديدة للقايمة'); dlg().locator('[name^=nn_]').last.fill(name); dlg().locator('[name^=ns_]').last.fill(spec)
    def new(name, price, buy, spec='', cost=0, first=False):
        pg.locator('main [data-act=mixerNew]').first.click(); fill(name=name, price=price, buy=buy)
        if spec:
            fill(cp_motor=10, cn_motor='محروق', cp_jug='٩٠'); need('motor')
            newpart('ماتور', spec) if first else pick('ماتور ' + spec)
            dlg().locator('[name^=fc_]').last.fill(str(cost))
        else: seg('تم الإصلاح')
        submit()
    pg.locator('main [data-act=mixerNew]').first.click(); ok('الخمس أجزاء موجودين', [dlg().locator('.comp b').nth(i).inner_text() for i in range(5)] == ['الشاسيه', 'الماتور', 'الشفشق', 'الشفرة', 'الكهرباء']); fill(name='x', cp_motor=120); submit(); ok('نسبة فوق 100 بتترفض', 'من 0 لـ100' in dlg().locator('.err').inner_text()); fill(cp_motor=50); need('blade'); submit(); ok('قطعة من غير اختيار بتترفض', 'اختار من القايمة' in dlg().locator('.err').inner_text()); close()
    new('مولينكس', 900, 250, '500 وات', 220, True); ok('القطعة الجديدة اتضافت للقايمة', pg.evaluate("catalog('part').some(x => x.name === 'ماتور' && x.spec === '500 وات' && x.comp === 'motor')")); new('براون', 1100, 300, '500 وات', 220); new('تورنيدو', 800, 200); c_ = mix(1)['comps']; ok('النسب والملاحظات اتحفظت', (c_['motor'], c_['jug']['pct'], c_['blade']['pct']) == ({'pct': 10, 'note': 'محروق'}, 90, None), c_)
    ok('خلاط بعيب نزل تحت الإصلاح', mix(1)['stage'] == 'repair'); ok('خلاط اتسجل «تم الإصلاح» نزل جاهز', mix(3)['stage'] == 'ready')
    pg.locator('.mixers [data-act=mixer]', has_text='مولينكس').click(); ok('الربح المتوقع طارح القطعة الناقصة (900−250−220)', '430' in pg.locator('#mx .kv', has_text='الربح المتوقع').inner_text()); close()
    tab('buys'); g = pg.locator('[data-group]'); ok('ماتورين من نفس النوع في مجموعة واحدة', g.count() == 1 and 'محتاج 2' in g.inner_text(), g.all_inner_texts()); ok('المجموعة فيها اسم الخلاطين', '#1' in g.inner_text() and '#2' in g.inner_text())
    ok('القطعة المطلوبة لسه ما اتخصمتش', calc()['cash'] == 5000 - 750, calc())
    g.locator('[data-act=bought]').first.click(); fill(price=210); submit(); ok('شراء الاتنين مع بعض اتخصم', calc()['cash'] == 4250 - 420, calc()); ok('القايمة فضيت', pg.locator('[data-group]').count() == 0); ident('بعد الشراء')
    pg.locator('main [data-act=buyNew][data-id=part]').click(); newpart('شفرة', '4 ريش'); dlg().locator('[name=nc_0]').select_option('blade'); fill(price=60); dlg().locator('[name=mixerId]').select_option(label='مولينكس #1'); submit(); ok('قطعة من المشتريات ظهرت تحت الشفرة', pg.evaluate("needed()[0].comp") == 'blade' and not mix(1)['faults'])
    pg.locator('main [data-act=buyNew][data-id=part]').click(); pick('غطا'); fill(price=20); dlg().locator('[name=mixerId]').select_option(label='مولينكس #1'); submit(); ok('قطعة بره الخمسة اتسجلت عيب', mix(1)['faults'][-1]['text'] == 'محتاج غطا')
    pg.locator('main [data-act=buyNew][data-id=part]').click(); pick('جوان'); fill(price=10, qty=5); seg('اشتريتها'); submit(); ok('قطعة من غير خلاط راحت المخزن', calc()['loose'] == 50, calc())
    pg.locator('main [data-act=buyNew][data-id=expense]').click(); pick('+ ضيف نوع جديد للقايمة'); dlg().locator('[name=nn_0]').fill('كراتين وفوم'); fill(price=100); submit(); ok('المصروف الحر نزل من الربح', calc()['profit'] == -100, calc()); ok('نوع المصروف الجديد اتضاف للقايمة', pg.evaluate("catalog('cat').some(x => x.name === 'كراتين وفوم')")); ident('بعد المصروف')
    if SHOTS: pg.screenshot(path=SHOTS + '/buys.png', full_page=True)
    tab('mixers'); pg.locator('.mixers [data-act=mixer]', has_text='مولينكس').click(); pg.locator('#mx [data-fault]').first.click(); pg.wait_for_timeout(100); act('mixerEdit'); ok('التعديل بيبيّن القطعة اللي اتشترت', 'اتشترى: ماتور 500 وات' in dlg().inner_text()); fill(cn_elec='السلك قصير')
    submit(); ok('التعديل من غير لمس القطع ما غيّرهاش', pg.evaluate("needed().length") == 2); act('mixerEdit'); dlg().locator('[data-comp=blade] [data-rmp]').click(); submit(); ok('«مش محتاج القطعة» شالتها من المشتريات', pg.evaluate("needed().length") == 1); ok('علامة «خلص» فضلت بعد التعديل', mix(1)['faults'][0]['done'])
    act('mixerEdit'); dlg().locator('.fault [data-rmf]').click(); submit(); ok('شيل العيب شال قطعته', pg.evaluate("needed().length") == 0 and not mix(1)['faults'])
    act('ready'); fill(cp_motor=95); submit(); ok('بقى تم الإصلاح والنسبة اتحدثت', mix(1)['stage'] == 'ready' and mix(1)['comps']['motor'] == {'pct': 95, 'note': 'محروق'}, mix(1)['comps'])
    print('— الصور'); import io, os; from PIL import Image as I
    def pic(name, w, h, c): b = io.BytesIO(); (I.effect_noise((w, h), 90).convert('RGB') if c == 'noise' else I.new('RGB', (w, h), c)).save(b, 'JPEG', quality=95); return {'name': name, 'mimeType': 'image/jpeg', 'buffer': b.getvalue()}
    act('mixerEdit'); dlg().locator('[data-file=main]').set_input_files(pic('a.jpg', 3000, 4000, 'noise')); pg.wait_for_selector('#mainPh img'); dlg().locator('[data-file=more]').set_input_files([pic('b.jpg', 800, 600, 'red'), pic('c.jpg', 800, 600, 'blue')]); pg.wait_for_selector('#morePh button >> nth=1'); dlg().locator('[data-rmph]').first.click(); submit(); pg.wait_for_selector('#mx .photos button >> nth=1')
    ok('الرئيسية وصورة تانية اتحفظوا (واللي اتشالت لأ)', pg.locator('#mx .photos button').count() == 2); sz = pg.evaluate("Object.values(S.photos).map(x => x.data.length)"); ok('صورة 12 ميجابكسل اتصغّرت', max(sz) <= 500000, sz); ok('الصورة المصغّرة خفيفة', len(mix(1)['thumb']) < 40000, len(mix(1)['thumb']))
    close(); ok('الصورة ظهرت بدل شكل الخلاط', pg.locator('.mixers .row', has_text='مولينكس').locator('img.ph').count() == 1); ok('اللي من غير صورة فضل بالشكل', pg.locator('.mixers .row', has_text='براون').locator('svg.jug').count() == 1)
    if SHOTS: pg.screenshot(path=SHOTS + '/ph.png')
    pg.locator('.mixers [data-act=mixer]', has_text='مولينكس').click(); pg.wait_for_selector('#mx .photos button >> nth=1'); old = mix(1)['mainPhoto']; pg.locator('#mx .photos button').nth(1).click(); dlg().locator('[data-x=main]').click(); pg.wait_for_timeout(300); ok('تغيير الصورة الرئيسية', mix(1)['mainPhoto'] != old)
    with pg.expect_file_chooser() as fc: act('addPh')
    fc.value.set_files([pic('d.jpg', 500, 500, 'green')]); pg.wait_for_selector('#mx .photos button >> nth=2'); ok('إضافة صورة من الكارت', True); pg.locator('#mx .photos button').first.click(); dlg().locator('[data-x=del]').click(); submit(); pg.wait_for_timeout(200); ok('مسح الرئيسية رجّع الشكل', mix(1)['thumb'] is None and pg.locator('#mx .photos button').count() == 2)
    with pg.expect_file_chooser() as fc: act('addPh')
    fc.value.set_files([{'name': 'x.txt', 'mimeType': 'text/plain', 'buffer': b'no'}]); pg.wait_for_selector('text=الملف ده مش صورة'); ok('ملف مش صورة بيترفض', True)

    print('— الحجز والتوصيل والمرتجع'); act('reserve'); fill(name='أحمد', phone='0109312505', address='شارع 9 عمارة 3', price=1000, deposit=200, shipCost=90); dlg().locator('[name=city]').select_option('القاهرة'); submit(); ok('موبايل ناقص رقم بيترفض', '11 رقم' in dlg().locator('.err').inner_text())
    fill(phone='٠١٠٩٣١٢٥٠٥١'); seg('توصيل بإيدنا'); submit(); m = mix(1); ok('اتحجز وبقى بيتجهز', (m['group'], m['stage']) == ('reserved', 'prep')); ok('الموبايل اتحوّل أرقام عادية', m['order']['phone'] == '01093125051'); c0 = calc(); ok('العربون دخل السيولة', c0['held'] == 200, c0); ident('بعد الحجز')
    act('go'); act('return'); seg('محتاج شغل'); fill(text='خدش في الجسم', loss=90); seg('فضل معانا'); submit(); m = mix(1); ok('المرتجع بقى متاح وتحت الإصلاح', (m['group'], m['stage'], m['order']) == ('avail', 'repair', None)); c1 = calc(); ok('خسارة الشحن والعربون اتحسبوا', c1['profit'] == -100 - 90 + 200, c1); ident('بعد المرتجع')
    close(); pg.locator('.mixers [data-act=mixer]', has_text='تورنيدو').click(); act('reserve'); fill(name='منى', phone='01112345678', address='شارع النيل عمارة 7', price=800, shipCost=50); dlg().locator('[name=city]').select_option('الجيزة'); seg('توصيل بإيدنا'); submit(); act('go'); act('delivered'); submit()
    c = calc(); ok('البيع اتحسب ربح والفلوس مستنية', (c['recv'], c['profit']) == (750, 10 + 800 - 50 - 200), c); ident('بعد التسليم'); act('collect'); fill(shipCost=60); submit(); c = calc(); ok('التحصيل بالشحن الفعلي', (c['recv'], c['profit']) == (0, 550), c); ident('بعد التحصيل'); ok('الربح اتقسم 60/40', c['ppl'] == {'علي': 3330, 'سعيد': 2220}, c['ppl'])
    act('return'); fill(loss=60); submit(); c = calc(); ok('رجع بعد التحصيل: البيعة اتشالت والشحن خسارة', c['profit'] == 10 - 60, c); ident('بعد مرتجع متحصّل'); close()

    print('— النسب والسحب'); tab('people'); act('shares', 'main'); dlg().locator('[data-rm]').nth(1).click(); fill(p_0=100); submit(); c = calc(); ok('النسب الجديدة ما غيّرتش القديم', c['ppl']['سعيد'] == 2000 - 20, c['ppl']); ok('المساهم اللي خرج وليه رصيد فضل ظاهر', 'خرج' in pg.locator('table').inner_text())
    pg.locator('main [data-act=move][data-id=draw]').first.click(); fill(amount=99999); ok('تحذير السحب الكبير', dlg().locator('.warn').count() == 2); fill(amount=500); submit(); ident('بعد السحب')

    print('— QP Express'); tab('ctl'); act('worker', 'main'); fill(u='http://qp.test.dev'); submit(); ok('رابط من غير https بيترفض', dlg().locator('.err').inner_text() != ''); fill(u='https://qp.test.dev'); submit(); pg.wait_for_selector('text=QP مربوطة وشغالة')
    tab('mixers'); pg.locator('.mixers [data-act=mixer]', has_text='براون').click(); act('reserve'); pg.wait_for_selector('dialog option[value="الإسكندرية"]', state='attached'); fill(name='كريم', phone='01212345678', address='سموحة شارع 14 مايو', price=1200, deposit=200, weight=3); dlg().locator('[name=city]').select_option('الإسكندرية'); ok('تكلفة الشحن اتحسبت بالوزن (100 + 2×4)', dlg().locator('[name=shipCost]').input_value() == '108'); submit()
    QP['fail'] = True; act('ship'); submit(); pg.wait_for_selector('text=QP ما ردتش على التسجيل'); ref1 = QP['calls'][-1][1]['ref']; ok('لو QP وقعت الخلاط بيفضل بيتجهز', mix(2)['stage'] == 'prep'); QP['fail'] = False; act('ship'); submit(); pg.wait_for_selector('#mx >> text=14801912'); s = [x for x in QP['calls'] if x[0] == 'ship'][-1]
    ok('المحاولة التانية بنفس الرقم (مفيش تكرار)', s[1]['ref'] == ref1); ok('التحصيل = السعر − العربون', s[1]['cod'] == 1000, s); ok('البوليصة مكتوب عليها مجدد', 'مجدد' in s[1]['desc']); ok('الطلب ماشي بتوكن الحساب', s[2] == 'Bearer tok-u1'); ok('بقى بيتشحن', mix(2)['stage'] == 'ship')
    QP['st'] = 6; act('trackOne'); pg.wait_for_selector('#mx >> text=العميل رفضه'); ok('الرفض بيظهر ومش بيرجّع الخلاط لوحده', mix(2)['stage'] == 'ship'); 
    if SHOTS: pg.screenshot(path=SHOTS + '/mixer.png')
    QP['st'] = 3; act('trackOne'); pg.wait_for_function("Object.values(S.mixers).find(m=>m.no===2).stage==='sold'"); ident('بعد تسليم QP'); close()

    print('— صلاحيات الموظف'); sold = mix(2)['id']; av = mix(1)['id']; logout(); login('b@x.com'); pg.wait_for_selector('body.in'); ok('الموظف شايف 3 تبويبات بس', pg.locator('nav button').count() == 3); ok('الموظف مش شايف «الفلوس» في الرئيسية', 'في الإيد' not in pg.locator('main').inner_text())
    for what in ('costs/' + av, 'moves/x', 'finance/partners', 'users/u1'): ok('الموظف مش بيقرا ' + what.split('/')[0], pg.evaluate('p=>__read(p)', what) == 'permission-denied')
    t = lambda k, p, d=None: pg.evaluate('([k,p,d])=>__try(k,p,d)', [k, p, d]); D = 'permission-denied'
    ok('الموظف مايقدرش يسجّل تحصيل', t('update', 'mixers/' + sold, {'collectedAt': 1}) == D); ok('الموظف مايمسحش خلاط', t('del', 'mixers/' + av) == D); ok('الموظف مايخليش نفسه أدمن', t('update', 'users/u2', {'role': 'admin'}) == D)
    bought = pg.evaluate("Object.values(S.purchases).find(p=>p.status==='bought').id"); ok('الموظف مايعدّلش اللي اتشترى', t('update', 'purchases/' + bought, {'price': 1}) == D and t('del', 'purchases/' + bought) == D); ok('الموظف مايمسحش من القايمة', t('set', 'catalog/zz', {'hidden': True}) == D); ok('صورة كبيرة قوي بتترفض', t('set', 'photos/zz', {'mixerId': av, 'data': 'x' * 700001, 'at': 1, 'by': ''}) == D); ok('مبلغ بالسالب بيترفض', t('set', 'buyPrices/zz', {'price': -5}) == D)
    tab('mixers'); pg.locator('main [data-act=mixerNew]').click(); ok('الموظف مش بيشوف خانة سعر الشراء', dlg().locator('[name=buy]').count() == 0); fill(name='فيليبس <b>x</b>', price=700); need('elec'); newpart('سلك', '2 متر'); dlg().locator('[name^=fc_]').last.fill('30'); submit(); ok('الموظف سجّل خلاط وقطعته نزلت', pg.evaluate('needed().length') == 1); ok('الاسم متأمّن من HTML', pg.locator('.mixers h3 b').count() == 0)
    tab('buys'); pg.locator('[data-group] [data-act=bought]').first.click(); submit(); ok('الموظف سجّل شراء قطعة', pg.evaluate('needed().length') == 0); logout()
    login('a@x.com'); pg.wait_for_selector('body.in'); pg.wait_for_selector('text=من غير سعر شراء'); ok('الأدمن بيتنبّه لسعر الشراء الناقص', True)
    print('— القوايم'); tab('buys'); act('catalog', 'main'); dlg().locator('.kv', has_text='كاوتش').locator('[data-x^=d]').click(); submit(); pg.wait_for_timeout(200); ok('مسح من القايمة', pg.evaluate("!catalog('part').some(x => x.name === 'كاوتش')")); dlg().locator('.kv', has_text='سلك 2 متر').locator('[data-x^=e]').click(); fill(spec='3 متر'); submit(); pg.wait_for_timeout(200); ok('تعديل في القايمة ما غيّرش المشتريات القديمة', pg.evaluate("catalog('part').some(x => x.spec === '3 متر') && Object.values(S.purchases).some(p => p.spec === '2 متر')")); close()
    pg.locator('main [data-act=buyNew][data-id=part]').click(); pick('ماتور 500 وات'); ok('السعر بيتكتب من آخر شراء', dlg().locator('[name=price]').input_value() == '210', dlg().locator('[name=price]').input_value()); close()
    tab('mixers'); pg.locator('main [data-act=mixerNew]').click(); fill(name='غلطة'); dlg().locator('[data-file=main]').set_input_files(pic('z.jpg', 300, 300, 'red')); pg.wait_for_selector('#mainPh img'); submit(); cnt = "Object.keys(JSON.parse(localStorage.fake_fb).docs).filter(k => k.startsWith('photos/')).length"; a_ = pg.evaluate(cnt); pg.locator('.mixers [data-act=mixer]', has_text='غلطة').click(); act('scrap'); seg('اتسجل بالغلط'); submit(); pg.wait_for_timeout(300); ok('مسح الخلاط مسح صوره', pg.evaluate(cnt) == a_ - 1, (a_, pg.evaluate(cnt))); close()
    print('— ماركت بليس'); ctx.grant_permissions(['clipboard-read', 'clipboard-write']); clip = lambda: pg.evaluate('navigator.clipboard.readText()').replace('\r', ''); card = lambda t: (tab('mixers'), pg.locator('.mixers [data-act=mixer]', has_text=t).first.click(), pg.wait_for_timeout(150)); mpk = lambda: pg.evaluate("Object.values(S.mixers).find(m => m.name === 'كينوود').mp")
    tab('mixers'); pg.locator('main [data-act=mixerNew]').first.click(); fill(name='كينوود', price=950, buy=333, desc='جاي من عم سيد', cp_motor=40, cn_motor='صوته عالي'); need('motor'); pick('ماتور 500 وات'); dlg().locator('[name^=fc_]').last.fill('217')
    dlg().locator('[data-file=main]').set_input_files(pic('m1.jpg', 300, 300, 'red')); pg.wait_for_selector('#mainPh img'); dlg().locator('[data-file=more]').set_input_files([pic('m2.jpg', 300, 300, 'blue')]); pg.wait_for_selector('#morePh img'); submit(); pg.wait_for_timeout(200)
    card('كينوود'); ok('الزرار مش بيظهر تحت الإصلاح', pg.locator('#mx [data-act=market]').count() == 0); close(); tab('buys'); pg.locator('[data-group] [data-act=bought]').first.click(); submit()
    card('كينوود'); act('ready'); fill(cp_motor=95); submit(); act('market'); txt = lambda k: dlg().locator(f'[name={k}]').input_value(); t_ = txt('title') + txt('mdesc')
    ok('العنوان والسعر والوصف جاهزين', txt('title') == 'خلاط كينوود مستعمل' and txt('price') == '950' and 'اتغيّر فيه: ماتور 500 وات' in t_ and '- الماتور: 95%' in t_, t_); ok('مفيش تكلفة ولا ملاحظات داخلية في الإعلان', not any(x in t_ for x in ('333', '217', 'عم سيد', 'صوته', 'صاحب')), t_); ok('الملاحظات الداخلية بتتعرض للمراجعة', 'عم سيد' in dlg().locator('.warn').inner_text())
    if SHOTS: pg.screenshot(path=SHOTS + '/market.png'); dlg().evaluate("d => d.scrollTop = 9999; d => d.querySelector('form').scrollTop = 9999" if False else "d => { for (const e of [d, ...d.querySelectorAll('*')]) e.scrollTop = 9999; }"); pg.screenshot(path=SHOTS + '/market2.png')
    dlg().locator('[data-act=mpCopy][data-id=title]').click(); ok('نسخ العنوان', clip() == 'خلاط كينوود مستعمل', clip()); dn = []; pg.on('download', lambda d: dn.append(d.suggested_filename)); act('mpPics', 'dialog:last-of-type'); pg.wait_for_timeout(1200); ok('الصورتين نزلوا', len(dn) == 2 and dn[0].endswith('-1.jpg'), dn)
    dlg().locator('[name=mdesc]').fill('وصف معدّل')
    with pg.expect_popup() as pp: act('mpGo', 'dialog:last-of-type')
    pg.wait_for_timeout(200); ok('زرار النشر بيفتح صفحة فيسبوك الصح', dlg().locator('[data-act=mpGo]').get_attribute('href') == 'https://www.facebook.com/marketplace/create/item'); pp.value.close(); pg.bring_to_front(); ok('زرار النشر نسخ الوصف المعدّل', clip() == 'وصف معدّل', clip()); ok('مفيش حاجة اتسجلت قبل التأكيد', not mpk())
    for bad_ in ('https://evil.com/facebook.com/x', 'javascript:alert(1)', 'https://facebook.com.evil.com/x'): fill(url=bad_); submit(); ok('لينك غريب بيترفض', 'من فيسبوك' in dlg().locator('.err').inner_text(), bad_)
    fill(url='https://www.facebook.com/marketplace/item/123/', price=990); submit(); ok('الإعلان اتسجل', mpk()['price'] == 990 and mpk()['base'] == 950 and mpk()['url'].endswith('/123/'), mpk()); ok('اللينك ظهر في الكارت', pg.locator('#mx a[href*="item/123"]').count() == 1 and pg.locator('#mx [data-act=market]').inner_text() == 'عدّل الإعلان')
    if SHOTS: pg.screenshot(path=SHOTS + '/market3.png')
    act('mixerEdit'); fill(price=900); submit(); ok('تنبيه لما السعر يتغيّر', 'اتغيّر من' in pg.locator('#mx .warn').inner_text()); act('market'); submit(); ok('التنبيه راح بعد المراجعة', pg.locator('#mx .warn').count() == 0)
    act('scrap'); seg('اتسجل بالغلط'); submit(); ok('مش بيتمسح وعليه إعلان', bool(mpk())); act('reserve'); fill(name='هاني', phone='01112345679', address='شارع النيل عمارة 7', price=900, shipCost=0); dlg().locator('[name=city]').select_option('القاهرة'); seg('توصيل بإيدنا'); submit()
    ok('الحجز بيطلب شيل الإعلان', 'اتحجز' in pg.locator('#mx .warn', has_text='الإعلان').inner_text()); close(); tab('home'); ok('التنبيه في الرئيسية', 'شيل إعلانه من ماركت بليس' in pg.locator('main').inner_text()); pid = pg.evaluate("Object.values(S.mixers).find(m => m.name === 'كينوود').id")
    logout(); login('b@x.com'); pg.wait_for_selector('body.in'); pg.wait_for_selector('text=شيل إعلانه'); card('كينوود'); act('mpOff'); submit(); ok('الموظف قدر يشيل الإعلان', mpk() is None); act('go'); act('delivered'); submit(); ok('الموظف مايلمسش المتباع', pg.evaluate('i => __try("update", "mixers/" + i, {name:"x"})', pid) == 'permission-denied'); close(); logout(); login('a@x.com'); pg.wait_for_selector('body.in'); pg.wait_for_timeout(200)
    pg.evaluate('i => __try("update", "mixers/" + i, {mp:{url:"",price:1,base:900,at:1,by:""}})', pid); pg.wait_for_timeout(200); ok('المتباع بإعلانه بينبّه الأدمن', 'اتباع، شيل إعلانه' in pg.locator('main').inner_text()); ident('بعد ماركت بليس')
    card_ = pg.evaluate("i => { const m = S.mixers[i]; return mpText({ ...m, name:'<img src=x onerror=1>' }).title; }", pid); ok('الاسم الغريب بيفضل نص', card_.startswith('خلاط <img')); pg.evaluate('i => __try("update", "mixers/" + i, {mp:null})', pid)
    print('— صلاحيات بالتفصيل'); JS = pg.evaluate; D = 'permission-denied'; tr = lambda k, p, d=None: JS('([k,p,d])=>__try(k,p,d)', [k, p, d]); docs = lambda: JS('JSON.parse(localStorage.fake_fb).docs')
    def setp(name, preset=None, **kw):
        tab('ctl'); pg.locator('.acc', has_text=name).locator('[data-act=perms]').click()
        if preset: dlg().locator(f'[data-set={preset}]').click()
        for k, v in kw.items(): dlg().locator(f'.seg label:has([name=pm_{k}][value="{v}"])').click()
    radio = lambda k: dlg().locator(f'[name=pm_{k}]:checked').get_attribute('value')
    logout(); join('فني', 'c@x.com'); pg.wait_for_selector('text=مستني موافقة الأدمن'); pg.click('[data-act=logout]'); login('a@x.com'); pg.wait_for_selector('body.in'); pg.wait_for_selector('nav [data-id=ctl] .dot'); ok('علامة على التحكم لما حساب يستنى', True)
    act_ = [x for x in docs() if x.startswith('customers/')]; ok('بيانات العملاء في مكان لوحدها', len(act_) > 0 and not any('phone' in json.dumps(v) for k, v in docs().items() if k.startswith('mixers/')), act_)
    ok('مفيش أي سعر جوه بيانات الخلاط أو القطعة', not any('price' in json.dumps(v).lower() or 'deposit' in json.dumps(v) or 'shipCost' in json.dumps(v) or '"loss"' in json.dumps(v) for k, v in docs().items() if k.split('/')[0] in ('mixers', 'purchases'))); ok('السجل مفيهوش اسم عميل', not any(n in json.dumps([v.get('log') for k, v in docs().items() if k.startswith('mixers/')], ensure_ascii=False) for n in ('أحمد', 'منى', 'كريم', 'هاني')))
    setp('فني', 'tech', cash=1); ok('تشغيل السيولة شغّل اللي محتاجاه', [radio(k) for k in ('profit', 'costs', 'prices', 'buyPrices', 'expenses', 'buys', 'sales')] == ['1'] * 7, [radio(k) for k in ('profit', 'costs', 'prices', 'buyPrices', 'expenses', 'buys', 'sales')])
    dlg().locator('.seg label:has([name=pm_prices][value="0"])').click(); ok('قفل الأسعار قفل السيولة والأرباح', [radio(k) for k in ('cash', 'profit', 'prices', 'mixers')] == ['0', '0', '0', '2']); dlg().locator('[data-set=tech]').click()
    if SHOTS: pg.screenshot(path=SHOTS + '/perm.png')
    submit(); pg.wait_for_timeout(200); u3 = docs()['users/u3']; ok('الصلاحيات اتحفظت', u3['status'] == 'active' and u3['perms']['mixers'] == 2 and sum(u3['perms'].values()) == 2, u3)
    new_id = JS("Object.values(S.mixers).find(m => m.name.startsWith('فيليبس')).id"); act('viewAs', '[data-acc=u3]'); pg.wait_for_selector('text=زي ما فني بيشوفها'); pg.wait_for_selector('.shelf'); ok('المعاينة بتوري شاشة الفني', pg.locator('nav button').count() == 2 and 'في الإيد' not in pg.locator('main').inner_text()); b4 = json.dumps(docs(), sort_keys=True); JS("i => ACT.unready(i) || upd(S.mixers[i], { stage:'ready' }, 'x')", new_id); pg.wait_for_timeout(100); ok('المعاينة مش بتحفظ حاجة', json.dumps(docs(), sort_keys=True) == b4); pg.click('[data-act=viewEnd]'); pg.wait_for_timeout(200); ok('رجع أدمن', pg.locator('nav button').count() == 6)
    # حجز لعميل عشان الفني يحاول يوصله
    tab('mixers'); pg.locator('.mixers [data-act=mixer]', has_text='فيليبس').first.click(); act('reserve'); fill(name='ليلى السرية', phone='01099988877', address='عنوان سري شارع 5', price=777, deposit=77, shipCost=0); dlg().locator('[name=city]').select_option('القاهرة'); seg('توصيل بإيدنا'); submit(); close()
    logout(); login('c@x.com'); pg.wait_for_selector('.shelf'); pg.wait_for_timeout(200); ok('الفني شايف الرئيسية والخلاطات بس', pg.locator('nav button').count() == 2)
    mem = JS("JSON.stringify([S, RAW])"); ok('بيانات العميل والأسعار مش واصلة لجهاز الفني أصلاً', not any(x in mem for x in ('ليلى', '01099988877', 'عنوان سري', '777'))); ok('ولا الخلاطات المتباعة', JS("Object.values(S.mixers).every(m => m.group !== 'sold')"))
    ok('سحب العملاء بالكود مرفوض', JS("__list('customers')") == D and JS('i => __read("customers/" + i)', new_id) == D); ok('سحب الأسعار بالكود مرفوض', all(JS('c => __list(c)', c) == D for c in ('prices', 'buyPrices', 'costs', 'moves', 'finance', 'users'))); ok('سحب كل الخلاطات بالكود مرفوض', JS("__list('mixers')") == D and isinstance(JS("__list('mixers', 'sold', false)"), int)); ok('المصروفات مرفوضة', JS("__list('purchases')") == D and JS("__list('purchases', 'type', 'expense')") == D)
    ok('الفني مايقدرش يزوّد صلاحياته بالكود', tr('update', 'users/u3', {'perms': {'cash': 2}}) == D and tr('update', 'users/u3', {'role': 'admin'}) == D); ok('الفني مايحجزش ولا يبيع بالكود', tr('update', 'mixers/' + new_id, {'group': 'avail', 'sold': False, 'order': None}) == D and tr('update', 'mixers/' + new_id, {'group': 'sold', 'sold': True}) == D); ok('تلاعب بخانة sold مرفوض', tr('update', 'mixers/' + new_id, {'sold': True}) == D); ok('الفني مايكتبش سعر ولا إعلان', tr('merge', 'prices/' + new_id, {'price': 1}) == D and tr('update', 'mixers/' + new_id, {'mp': {'url': ''}}) == D)
    tab('mixers'); pg.locator('.mixers [data-act=mixer]', has_text='فيليبس').first.click(); tx = pg.locator('#mx').inner_text(); ok('الكارت عنده من غير عميل ولا سعر ولا زراير بيع', 'محجوز لعميل' in tx and 'ج' not in [w.strip() for w in tx.split()] and pg.locator('#mx [data-act=reserve], #mx [data-act=cancel], #mx [data-act=go]').count() == 0, tx)
    act('mixerEdit'); fill(cp_blade=70); need('jug'); pick('شفشق'); ok('خانة سعر القطعة مش ظاهرة', dlg().locator('[name^=fc_], [name=price], [name=buy]').count() == 0); submit(); pg.wait_for_timeout(200); ok('الفني عدّل وطلب قطعة من غير ما يشوف سعر', docs()['mixers/' + new_id]['comps']['blade']['pct'] == 70 and any(v.get('name') == 'شفشق' and v['mixerId'] == new_id for k, v in docs().items() if k.startswith('purchases/'))); ok('تعديل الفني ما لمسش سعر البيع', docs()['prices/' + new_id]['price'] == 700 and docs()['prices/' + new_id]['oPrice'] == 777, docs()['prices/' + new_id]); close()
    logout(); login('a@x.com'); pg.wait_for_selector('.shelf'); setp('فني', 'buyer'); submit(); logout(); login('c@x.com'); pg.wait_for_selector('nav [data-id=buys]'); pg.wait_for_timeout(200); ok('مسؤول المشتريات: الرئيسية والمشتريات بس', pg.locator('nav button').count() == 2 and pg.locator('nav [data-id=mixers]').count() == 0); ok('ومايقراش الخلاطات بالكود', JS("__list('mixers', 'sold', false)") == D); tab('buys'); ok('القطعة ظاهرة من غير اسم الخلاط', 'لخلاط' in pg.locator('[data-group]').first.inner_text() and 'فيليبس' not in pg.locator('main').inner_text()); pg.locator('[data-group] [data-act=bought]').first.click(); fill(price=55); submit(); pg.wait_for_timeout(200); ok('سجّل الشراء بسعره', any(v.get('price') == 55 for k, v in docs().items() if k.startswith('buyPrices/')))
    logout(); login('a@x.com'); pg.wait_for_selector('.shelf'); setp('فني', 'partner'); submit(); logout(); login('c@x.com'); pg.wait_for_selector('.shelf'); pg.wait_for_timeout(250); ok('الشريك شايف السيولة والمساهمين', pg.locator('nav button').count() == 5); tab('cash'); ok('الشريك من غير زراير تعديل', pg.locator('main [data-act=move], main [data-act=collect]').count() == 0); ident('عند الشريك'); ok('الشريك مايسجّلش حركة بالكود', tr('set', 'moves/z', {'type': 'draw', 'amount': 1}) == D)
    # الصلاحية بتتغيّر وهو فاتح
    JS("() => { const s = JSON.parse(localStorage.fake_fb); s.docs['users/u3'].perms = { mixers:1 }; localStorage.fake_fb = JSON.stringify(s); dispatchEvent(new Event('storage')); }"); pg.wait_for_selector('text=الأدمن غيّر صلاحياتك'); pg.wait_for_timeout(200); ok('التغيير بيتطبق فوراً والبيانات بتتمسح من الشاشة', pg.locator('nav button').count() == 2 and JS("Object.keys(S.moves).length + Object.keys(RAW.prices).length + Object.keys(S.costs).length") == 0)
    logout(); login('a@x.com'); pg.wait_for_selector('.shelf'); tab('ctl'); pg.locator('.acc', has_text='فني').locator('[data-act=perms]').click(); seg('أدمن كامل'); submit(); submit(); pg.wait_for_timeout(200); ok('صاحب التطبيق رقّى أدمن', docs()['users/u3']['role'] == 'admin')
    logout(); login('c@x.com'); pg.wait_for_selector('.shelf'); pg.wait_for_timeout(200); ok('الأدمن التاني مايلمسش صاحب التطبيق', tr('update', 'users/u1', {'status': 'blocked'}) == D and tr('update', 'users/u1', {'role': 'staff'}) == D); ok('الأدمن التاني مايرقّيش حد', tr('update', 'users/u2', {'role': 'admin'}) == D and tr('update', 'users/u2', {'status': 'active'}) == 'ok'); tab('ctl'); ok('زراير صاحب التطبيق مش ظاهرة له', pg.locator('[data-acc=u1] button').count() == 0 and pg.locator('[data-acc=u2] [data-act=perms]').count() == 1)
    logout(); login('a@x.com'); pg.wait_for_selector('.shelf')
    print('— البيانات القديمة'); JS("() => { const s = JSON.parse(localStorage.fake_fb); s.docs['mixers/old1'] = { no:90, name:'قديم', price:640, desc:'', faults:[], group:'reserved', stage:'prep', order:{ name:'عميل قديم', phone:'01011112222', phone2:'', city:'الجيزة', address:'شارع قديم', price:700, deposit:50, depositAt:Date.now(), shipCost:20, weight:2, via:'self', notes:'', at:Date.now(), was:'ready' }, qp:null, soldAt:null, collectedAt:null, scrapAt:null, closed:[{ k:'return', at:Date.now(), name:'قديم جدا', loss:30, kept:0 }], log:[], at:Date.now(), by:'x' }; s.docs['purchases/oldp'] = { type:'expense', name:'شحن', spec:'', price:45, qty:1, mixerId:null, status:'bought', boughtAt:Date.now(), note:'', at:Date.now(), by:'x' }; localStorage.fake_fb = JSON.stringify(s); }"); pg.reload(); pg.wait_for_selector('.shelf'); pg.wait_for_timeout(400); d_ = docs()
    ok('القديم اتقسم لوحده', 'price' not in d_['mixers/old1'] and d_['mixers/old1']['sold'] is False and 'name' not in d_['mixers/old1']['order'] and d_['customers/old1']['phone'] == '01011112222' and d_['prices/old1']['oPrice'] == 700 and d_['prices/old1']['price'] == 640 and d_['buyPrices/oldp']['price'] == 45 and 'price' not in d_['purchases/oldp'], [d_.get(k) for k in ('mixers/old1', 'customers/old1', 'prices/old1', 'buyPrices/oldp')]); ok('ومفيش رقم ضاع', JS("(() => { const m = S.mixers.old1; return [m.price, m.order.price, m.order.name, m.closed[0].loss, S.purchases.oldp.price]; })()") == [640, 700, 'عميل قديم', 30, 45]); ident('بعد التقسيم')
    print('— الرئيسية والتقويم'); m_ = pg.locator('main'); ok('مواعيد التسليم ظاهرة', pg.locator('[data-due=old1]').count() == 1 and 'الباقي عليه 650' in pg.locator('[data-due=old1]').inner_text(), pg.locator('[data-due=old1]').inner_text())
    tab('mixers'); pg.locator('.mixers [data-act=mixer]', has_text='قديم').click(); act('reserve'); past = JS('dkey(Date.now() - 2 * 864e5)'); fill(due=past); submit(); close(); tab('home'); pg.wait_for_timeout(150); ok('الميعاد اللي عدّى بيبقى متأخر وأول واحد', 'تأخير' in pg.locator('[data-due]').first.inner_text() and pg.locator('[data-due]').first.get_attribute('data-due') == 'old1' and 'متأخر: 1' in m_.inner_text())
    ok('التقويم فيه أيام الشهر كلها', pg.locator('.cg button').count() == JS('new Date(new Date().getFullYear(), new Date().getMonth() + 1, 0).getDate()')); act('calGo', '.cal .bar >> nth=0 >> [data-id="0"] >> xpath=..') if False else pg.locator('.cal [data-act=calGo][data-id="0"]').click(); dd = pg.locator('#calDay').inner_text(); ok('تفاصيل النهارده فيها الحركات', 'رأس مال' in dd and 'اتسجل' in dd, dd[:200]); tin = JS("calc().C.filter(e => dkey(e.at) === dkey(Date.now())).reduce((a, e) => a + e.amt, 0)"); vis = JS("[...document.querySelectorAll('#calDay .row > .n')].map(e => { const t = e.innerText.replace(/[^0-9.−]/g, ''); return t.startsWith('−') ? -t.slice(1) : +t; }).reduce((a, b) => a + b, 0)"); ok('مجموع حركات اليوم مظبوط', abs(tin - vis) < .01, (tin, vis))
    pg.locator('.cal [data-act=calGo][data-id="1"]').click(); ok('الشهر الجاي', JS('mshow(mkey(new Date(new Date().getFullYear(), new Date().getMonth() + 1, 15)))') in pg.locator('.cal .bar').inner_text()); pg.locator('.cal [data-act=calGo][data-id="0"]').click()
    JS("() => { const s = JSON.parse(localStorage.fake_fb); s.docs['users/u3'].role = 'staff'; s.docs['users/u3'].perms = { mixers:1 }; localStorage.fake_fb = JSON.stringify(s); }"); logout(); login('c@x.com'); pg.wait_for_selector('.shelf'); pg.wait_for_timeout(200); hx = pg.locator('main').inner_text(); ok('رئيسية الموظف المحدود من غير فلوس ولا أسماء', pg.locator('[data-due]').count() >= 1 and 'الباقي عليه' not in hx and 'عميل قديم' not in hx and 'ربح' not in hx and pg.locator('.cg .pos, .cg .neg').count() == 0); logout(); login('a@x.com'); pg.wait_for_selector('.shelf')
    print('— القفل'); pg.click('#accBtn'); act('lockNow', 'dialog'); pg.wait_for_selector('[data-form=unlock]'); pg.fill('#i_pass', 'wrong'); pg.click('[data-form=unlock] button'); pg.wait_for_selector('text=الباسورد غلط'); ok('باسورد غلط مش بيفتح', not pg.locator('body.in').count()); pg.fill('#i_pass', 'password1'); pg.click('[data-form=unlock] button'); pg.wait_for_selector('body.in'); ok('الباسورد الصح بيفتح', True)
    pg.evaluate("localStorage.setItem('5lat_active', '1')"); pg.reload(); pg.wait_for_selector('[data-form=unlock]'); ok('بيقفل لوحده بعد مدة', True); pg.fill('#i_pass', 'password1'); pg.click('[data-form=unlock] button'); pg.wait_for_selector('body.in'); pg.wait_for_timeout(200)
    tab('ctl'); act('block', '[data-acc=u2]'); pg.wait_for_timeout(200); logout(); login('b@x.com'); pg.wait_for_selector('text=الحساب ده موقوف'); ok('الموقوف مش بيدخل', True)

    print('— التجربة والشكل'); p2 = br.new_context(viewport={'width': 390, 'height': 844}, locale='ar-EG', timezone_id='Africa/Cairo').new_page(); p2.on('pageerror', lambda e: errs.append(str(e)))
    p2.route('**/*', lambda r: r.continue_() if r.request.url.startswith(URL) else r.abort()); p2.goto(URL); p2.wait_for_selector('.gcard h1'); p2.goto(URL + '?demo'); p2.wait_for_selector('.shelf'); a, b = p2.evaluate(IDENT); ok('ميزان التجربة مظبوط', a == b, (a, b))
    for w in (360, 390, 1280):
        p2.set_viewport_size({'width': w, 'height': 844})
        for t_ in ('home', 'mixers', 'buys', 'cash', 'people', 'ctl'):
            p2.locator(f'nav [data-id={t_}]').click(); p2.wait_for_timeout(60); o = p2.evaluate('document.documentElement.scrollWidth - innerWidth'); ok(f'{t_} على {w}: من غير سحب جانبي', o <= 0, o)
            if SHOTS and w != 360: p2.screenshot(path=f'{SHOTS}/{t_}-{w}.png', full_page=True)
    ok('مفيش أخطاء في الصفحة', not errs, errs[:4]); br.close()
print(f'\n{n - len(bad)} من {n} نجحوا'); sys.exit(bool(bad))
