// Checks the plugin from the outside, in throwaway shops. Prints one PASS or FAIL line per check; the exit code is 1 if anything failed.
//   node check.cjs                   every part, three shops at the same time (about six minutes)
//   node check.cjs desktop:amounts   one part     node check.cjs classic   all parts of one setup
// Needs Playwright with Edge (PLAYWRIGHT=<folder of the package>) and pdftotext (PDFTOTEXT=<path>, or on the PATH).
const fs = require('fs'), os = require('os'), path = require('path');
const { execFileSync } = require('child_process');
const { open } = require('./shop.cjs');

const setups = {
  desktop: {},
  phone: { viewport: { width: 390, height: 844 }, touch: true },
  classic: { theme: 'storefront' }, // with the [woocommerce_cart] shortcode
  old: { woo: '9.9.5', wp: '6.8', php: '7.4' },
};

// Test-only: runs PHP in the shop, a fee, item details on several lines, and what other plugins do: a price struck through, no entry for visitors. WordPress writes notices to debug.log.
const helper = `<?php
add_action('wp_loaded', function () { if (isset($_GET['t_php'])) { header('Content-Type: text/plain'); eval(base64_decode($_POST['code'])); exit; } }, 98);
add_action('woocommerce_cart_calculate_fees', function ($cart) { if (get_option('t_fee')) { $cart->add_fee('Potting & soil', 15, true); } });
add_filter('woocommerce_get_item_data', function ($data, $line) { if (get_option('t_details') && $line['product_id'] % 3 === 0) { foreach (array('Pot', 'Stand', 'Card') as $k) { $data[] = array('key' => $k, 'value' => 'Clay & cork'); } } return $data; }, 10, 2);
add_filter('woocommerce_cart_item_price', function ($html) { return get_option('t_sale') ? wc_format_sale_price(80, 64) : $html; });
add_action('template_redirect', function () { if (get_option('t_private') && !is_user_logged_in()) { wp_die('Members only', '', array('response' => 403)); } });`;
const steps = [
  { step: 'writeFile', path: '/wordpress/wp-content/mu-plugins/t-check.php', data: helper },
  { step: 'defineWpConfigConsts', consts: { WP_DEBUG: true, WP_DEBUG_LOG: true, WP_DEBUG_DISPLAY: false } },
];
// On a long cart WooCommerce swaps the checkout button for a bar at the bottom of the screen until somebody scrolls down to its place.
const checkout = '.wc-block-cart__submit-container:not(.wc-block-cart__submit-container--sticky) .wc-block-cart__submit-button, .checkout-button';
const count = `count(get_posts(array('post_type' => 'cartquote', 'post_status' => get_post_stati(), 'numberposts' => -1)))`;

const cents = text => { const n = Math.round(parseFloat(String(text).replace(/[^\d.]/g, '')) * 100); return /[-−]/.test(text) ? -n : n; };
const money = text => text.match(/[-−]?\$\s?[\d,]+(\.\d+)?/g) || [];
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const strip = html => html.replace(/<[^>]+>/g, ' ').replace(/&#0?39;/g, "'").replace(/&quot;/g, '"').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&#0?36;/g, '$').replace(/&amp;/g, '&').replace(/\s+/g, ' ');

async function shop(setup) {
  const s = await open({ ...setups[setup], steps });
  s.post = (q, data) => s.frame().evaluate(async ([u, d]) => {
    const f = new FormData(); for (const k in d) f.append(k, d[k]);
    const r = await fetch(u, { method: 'POST', body: f }); return { status: r.status, text: await r.text() };
  }, [s.base + q, data]);
  s.get = q => s.frame().evaluate(async u => { const r = await fetch(u); return { status: r.status, text: await r.text() }; }, s.base + q);
  s.php = async code => (await s.post('/?t_php=1', { code: Buffer.from(code).toString('base64') })).text;
  s.ids = JSON.parse((await s.get('/ids.json')).text);
  if (setup === 'classic') await s.get('/?t_classic=1');
  s.user = async who => { await s.get('/?t_user=' + who); };
  s.fill = async lines => { await s.get('/?t_empty=1'); for (const [id, n] of lines) await s.get(`/?add-to-cart=${id}&quantity=${n}`); };
  s.few = () => s.fill([[s.ids.simple[0], 4], [s.ids.simple[4], 2], [s.ids.simple[5], 1], [s.ids.care[0], 3]]);
  s.cart = async () => JSON.parse((await s.get('/?rest_route=/wc/store/v1/cart')).text);
  // Opens the cart page and waits until it shows what is in the cart.
  s.openCart = async () => {
    await s.go(setup === 'classic' ? '/cart-classic/' : '/cart/');
    await s.frame().locator(`.wc-block-cart__submit-button, .checkout-button, .wp-block-woocommerce-empty-cart-block, .wc-empty-cart-message, .cart-empty`).first().waitFor({ state: 'attached', timeout: 60000 });
    await s.page.waitForTimeout(900);
  };
  s.button = () => s.frame().locator('.cartquote a').first().isVisible();
  s.field = name => s.frame().locator(`[name="cartquote[${name}]"]`);
  // Opens the quote page with a print window that only writes down what it would have printed.
  s.quote = async (q = 'new') => {
    await s.go('/?cart-quote=' + q);
    await s.frame().evaluate(() => { window.prints = []; window.print = () => prints.push({ title: document.title, number: document.querySelector('.cartquote-number').textContent, text: document.querySelector('main').innerText }); });
  };
  s.save = async () => {
    const n = await s.frame().evaluate(() => prints.length);
    await s.frame().locator('.cartquote-bar button').click();
    await s.frame().waitForFunction(n => prints.length > n, n, { timeout: 30000 });
    return s.frame().evaluate(() => prints[prints.length - 1]);
  };
  s.paper = () => s.frame().evaluate(() => {
    const cells = q => [...document.querySelectorAll(q)].map(r => [...r.cells].map(c => c.innerText.trim()));
    return { items: cells('.cartquote-items tbody tr'), rows: cells('.cartquote-sums tr'), number: document.querySelector('.cartquote-number').textContent, text: document.querySelector('main').innerText, page: document.body.innerText, title: document.title };
  });
  s.nonce = () => s.frame().locator('[name=cartquote_nonce]').inputValue();
  // Posts by hand, the way somebody without the page would do it.
  s.byHand = async (data, save) => {
    const answer = await s.post('/?cart-quote=new', { cartquote_nonce: await s.nonce(), ...(save ? { cartquote_save: 1 } : {}), ...data });
    const json = JSON.parse(answer.text); return { status: answer.status, ...json, text: json.data && json.data.html ? strip(json.data.html) : String(json.data) };
  };
  return s;
}
const sideways = s => s.frame().evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);

const parts = {
  // The button on the cart page, and who gets it.
  async button(s, check, setup) {
    await s.get('/?t_empty=1'); await s.openCart();
    check('empty cart: no button', !(await s.button()));
    const empty = await s.get('/?cart-quote=new');
    check('empty cart: the quote page refuses', empty.status === 400 && /cart is empty/.test(empty.text) && !/cartquote-paper/.test(empty.text), empty.status);
    if (setup !== 'classic') {
      await s.frame().locator('.add_to_cart_button.ajax_add_to_cart').first().click();
      await s.frame().locator('.wc-block-cart__submit-button').first().waitFor({ state: 'attached', timeout: 30000 });
      check('first item added on the cart page itself: button there', await s.frame().locator('.cartquote a').first().waitFor({ timeout: 5000 }).then(() => true, () => false));
    }
    for (const user of ['0', 'buyer', 'admin']) {
      await s.user(user); await s.fill([[s.ids.simple[1], 2]]);
      for (const who of ['everyone', 'users', 'staff']) {
        await s.get(`/?t_opt=cartquote_who&v=${who}`); await s.openCart();
        const allowed = user === 'admin' || who === 'everyone' || (who === 'users' && user === 'buyer');
        const there = await s.button(), { status } = await s.get('/?cart-quote=new');
        check(`setting "${who}", ${user === '0' ? 'visitor' : user}: button and quote page ${allowed ? 'there' : 'not there'}`, there === allowed && status === (allowed ? 200 : 403), `button ${there}, page ${status}`);
      }
    }
    await s.get('/?t_opt=cartquote_who&v=everyone'); await s.user('0'); await s.fill([[s.ids.simple[1], 2]]); await s.openCart();
    await s.frame().locator('.cartquote').first().scrollIntoViewIfNeeded(); await s.page.waitForTimeout(600);
    const box = await s.frame().evaluate(q => [document.querySelector(q), document.querySelector('.cartquote a')].map(e => { const r = e.getBoundingClientRect(); return { left: r.left, right: r.right, top: r.top, bottom: r.bottom, text: e.innerText.trim() }; }), checkout);
    check('the button is under the checkout button, as wide, and at least 40 px high', box[1].top >= box[0].bottom && box[1].top - box[0].bottom < 40 && Math.abs(box[0].left - box[1].left) < 2 && Math.abs(box[0].right - box[1].right) < 2 && box[1].bottom - box[1].top >= 40, JSON.stringify(box));
    check('its text is "Get a PDF quote"', /^get a pdf quote$/i.test(box[1].text), box[1].text);
    check('the cart page does not scroll sideways', (await sideways(s)) <= 0, await sideways(s));
    await s.frame().locator('.cartquote a').first().click(); await s.frame().locator('main.cartquote-paper').waitFor({ timeout: 30000 });
    check('a click opens the quote page', /ZZ plant/.test((await s.paper()).text));
    await s.php(`update_option('cartquote_button', 'Print an <i>offer</i> & go');`); await s.openCart();
    const text = await s.frame().locator('.cartquote a').first().innerText();
    check('the button text comes from the settings, HTML in it is dropped', /^print an offer & go$/i.test(text), text);
    await s.php(`update_option('t_private', 1);`); const shut = await s.get('/?cart-quote=new');
    check('a plugin that keeps visitors out of the shop keeps them out of the quote page too', shut.status === 403 && /Members only/.test(shut.text) && !/cartquote-paper/.test(shut.text), shut.text.slice(0, 200));
  },

  // The money in the paper against the cart's own numbers, and what is typed.
  async amounts(s, check, setup) {
    await s.php(`$p = wc_get_product(${s.ids.simple[0]}); $p->set_sku('SNAKE-80'); $p->save();
      foreach (array(array('State tax', '5.7500', 1), array('County tax', '1.7500', 2)) as $r) { WC_Tax::_insert_tax_rate(array('tax_rate_country' => 'US', 'tax_rate_state' => 'OH', 'tax_rate' => $r[1], 'tax_rate_name' => $r[0], 'tax_rate_priority' => $r[2], 'tax_rate_compound' => 0, 'tax_rate_shipping' => 1, 'tax_rate_order' => 1, 'tax_rate_class' => '')); }
      update_option('woocommerce_tax_based_on', 'base');
      update_option('cartquote_address', "hello@example.com\\nTax no. 12-3456 & <co>"); update_option('cartquote_terms', "Prices hold until the date above.\\nPay within 30 days & no later.");`);
    await s.few(); await s.openCart(); // Older versions of WooCommerce make a draft order when somebody opens the cart page.
    const orders = () => s.php(`echo json_encode(array_map(function ($o) { return $o->get_id() . ' ' . $o->get_status() . ' ' . $o->get_created_via(); }, wc_get_orders(array('limit' => -1))));`), ordersBefore = await orders();
    const tax = (on, prices, show, lines) => s.php(`foreach (array('calc_taxes' => '${on}', 'prices_include_tax' => '${prices}', 'tax_display_cart' => '${show}', 'tax_display_shop' => '${show}', 'tax_total_display' => '${lines}') as $k => $v) { update_option('woocommerce_' . $k, $v); } WC_Cache_Helper::get_transient_version('product', true);`);
    // Compares every row with the numbers of the Store API (what the Cart block shows) and the total with the one on the cart page.
    const compare = async (name, labels) => {
      const cart = await s.cart(), t = cart.totals, n = k => Number(t[k] || 0), withTax = labels.some(l => /^Includes/.test(l));
      await s.openCart();
      const onPage = await s.frame().locator('.wc-block-components-totals-footer-item .wc-block-components-totals-item__value, .order-total .amount').first().innerText();
      await s.quote(); const p = await s.paper(); p.rows.forEach(r => { r[0] = r[0].replace('WELCOME10', 'welcome10'); }); // Older versions keep the capitals.
      const want = {
        Subtotal: n('total_items') + (withTax ? n('total_items_tax') : 0), 'Coupon: welcome10': -n('total_discount') - (withTax ? n('total_discount_tax') : 0),
        'Potting & soil': n('total_fees') + (withTax ? n('total_fees_tax') : 0), 'Shipping: Van delivery': n('total_shipping') + (withTax ? n('total_shipping_tax') : 0),
        Tax: n('total_tax'), 'Includes Tax': n('total_tax'), Total: n('total_price'),
      };
      for (const l of t.tax_lines || []) want[l.name] = want['Includes ' + l.name] = Number(l.price);
      check(`${name}: the rows are ${labels.join(', ')}`, p.rows.map(r => r[0]).join('|') === labels.join('|'), p.rows.map(r => r[0]).join('|'));
      check(`${name}: every row equals the cart to the cent`, p.rows.every(r => cents(r[1]) === want[r[0]]), p.rows.map(r => `${r[0]} ${cents(r[1])}/${want[r[0]]}`).join(' '));
      const lines = [[4, 6400], [2, 18900], [1, 1990], [3, 9000]]; // Quantity and price in cents, as in shop.cjs.
      check(`${name}: quantity, price and total of all ${cart.items.length} items`, p.items.length === cart.items.length && lines.every(([n, price], i) => cart.items[i].quantity === n && +p.items[i][1] === n && cents(p.items[i][2]) === price && cents(p.items[i][3]) === n * price), JSON.stringify([p.items, cart.items.map(i => i.quantity)]));
      check(`${name}: the total ${p.rows[p.rows.length - 1][1]} is the one on the cart page`, cents(onPage) === n('total_price') && cents(p.rows[p.rows.length - 1][1]) === n('total_price'), onPage);
      return p;
    };
    let p = await compare('no tax', ['Subtotal', 'Total']);
    check('the variation, a name with quotes and a name with "&" are in the paper', /Every two weeks/.test(p.text) && /Fern "Älva", 25 cm/.test(p.text) && /Moss wall panel & frame/.test(p.text), p.text);
    check('SKU only where there is one', (p.text.match(/SKU: /g) || []).length === 1 && /SKU: SNAKE-80/.test(p.text));
    check('shop name, address, extra lines and terms are in the paper', ['Wednesday Fern', '18 Example Street', 'Columbus, OH 43004', 'hello@example.com', 'Tax no. 12-3456 & <co>', 'Pay within 30 days & no later.'].every(t => p.text.includes(t)), p.text);
    await s.php(`WC()->cart->apply_coupon('welcome10');`); await compare('coupon', ['Subtotal', 'Coupon: welcome10', 'Total']);
    await tax('yes', 'no', 'excl', 'single'); await compare('coupon and tax', ['Subtotal', 'Coupon: welcome10', 'Tax', 'Total']);
    await s.php(`update_option('t_fee', 1); $z = new WC_Shipping_Zone(0); $i = $z->add_shipping_method('flat_rate'); update_option('woocommerce_flat_rate_' . $i . '_settings', array('title' => 'Van delivery', 'tax_status' => 'taxable', 'cost' => '24.50')); WC_Cache_Helper::get_transient_version('shipping', true);`);
    await tax('yes', 'no', 'excl', 'itemized'); await compare('coupon, fee, shipping and two taxes', ['Subtotal', 'Coupon: welcome10', 'Potting & soil', 'Shipping: Van delivery', 'State tax', 'County tax', 'Total']);
    await tax('yes', 'yes', 'incl', 'single'); await compare('prices with tax in them', ['Subtotal', 'Coupon: welcome10', 'Potting & soil', 'Shipping: Van delivery', 'Includes Tax', 'Total']);
    const order = await s.php(`$id = WC()->checkout()->create_order(array('payment_method' => 'cod', 'billing_email' => 'buyer@example.com')); $o = wc_get_order($id); echo $o->get_total_tax() . ' ' . $o->get_total(); $o->delete(true);`);
    const included = (await s.paper()).rows.slice(-2).map(r => cents(r[1]) / 100).join(' ');
    check(`the included tax and the total are those of an order from this cart (${order})`, included === order, included);
    await tax('yes', 'yes', 'incl', 'itemized'); await compare('prices with two taxes in them', ['Subtotal', 'Coupon: welcome10', 'Potting & soil', 'Shipping: Van delivery', 'Includes State tax', 'Includes County tax', 'Total']);

    // What is typed.
    const cart = await s.cart(); await s.quote(); const before = await s.paper(), odd = "O'Neil & Söhne <b>";
    check('nothing typed: no "Prepared for", "Reference" or "Note"', !/Prepared for|Reference|Note/.test(before.text), before.text);
    await s.field('name').fill('Rosa Kim'); await s.field('company').fill(odd); await s.field('reference').fill('PO-7731');
    p = await s.paper();
    check('typed texts are in the paper at once, the odd one as plain text', /Prepared for\s+Rosa Kim\s+O'Neil & Söhne <b>/.test(p.text) && /Reference\s+PO-7731/.test(p.text) && (await s.frame().locator('main p b').count()) === 0, p.text);
    const done = await s.save();
    check('after saving they are still there, and in the title', done.text.includes(odd) && done.title === `Quote ${done.number} ${odd}`, done.title);
    await s.field('name').fill(''); await s.field('company').fill(' '); await s.field('reference').fill('');
    check('emptied fields leave no line and no label', (await s.paper()).text === before.text);
    await s.frame().getByLabel('Hide line prices').check(); p = await s.paper();
    const total = before.rows[before.rows.length - 1][1];
    check(`"Hide line prices": the only money in the page text is the total ${total}`, money(p.page).join() === total && !/Subtotal|\bPrice\b|Includes|Coupon/.test(p.text), money(p.page).join() + p.text);
    await s.save(); p = await s.paper();
    check('"Hide line prices": the same after saving', money(p.page).join() === total, money(p.page).join());
    const mark = await s.frame().evaluate(() => getComputedStyle(document.querySelector('.cartquote-total td'), '::before').content);
    check('"Hide line prices": no mark in front of the total', mark === 'none', mark);
    await s.field('reference').fill('W'.repeat(100)); await s.field('company').fill('Averyverylongcompanynamewithoutaspace'.repeat(3).slice(0, 100));
    check('very long texts do not make the page scroll sideways', (await sideways(s)) <= 0, await sideways(s));
    await s.field('hide').uncheck();
    check('with the line prices neither', (await sideways(s)) <= 0, await sideways(s));
    const small = await s.frame().evaluate(() => Math.min(...[...document.querySelectorAll('main *, form *')].filter(e => e.offsetParent && [...e.childNodes].some(n => n.nodeType === 3 && n.data.trim())).map(e => parseFloat(getComputedStyle(e).fontSize))));
    check('no text is smaller than 12 px and the fields have 16 px', small >= 12 && (await s.frame().evaluate(() => [...document.querySelectorAll('.cartquote-fields input:not([type=checkbox])')].every(e => getComputedStyle(e).fontSize === '16px'))), small);
    const left = await s.cart(), ordersAfter = await orders(), essence = c => [c.items_count, c.coupons.map(x => x.code), c.totals.total_price];
    check(`the cart (${essence(left).join(', ')}) and the orders (${ordersAfter}) are as before`, left.items_count === 10 && same(essence(left), essence(cart)) && ordersAfter === ordersBefore, JSON.stringify([essence(cart), essence(left), ordersBefore, ordersAfter]));

    // A staff discount and the tax. Everything in this cart has the same two rates, 5.75 % and 1.75 %, so the tax inside a smaller total is easy to work out another way.
    await s.user('admin'); await s.few(); await s.php(`WC()->cart->apply_coupon('welcome10');`);
    const cut = async typed => { await s.quote(); await s.field('discount').fill(typed); await s.frame().waitForFunction(() => /Discount/.test(document.querySelector('main').innerText), null, { timeout: 15000 }); return (await s.paper()).rows.slice(4).map(r => [r[0], cents(r[1])]); };
    const due = Number((await s.cart()).totals.total_price), names = r => r.map(x => x[0]).join('|'), near = (got, rate) => Math.abs(got - (due - 6000) * rate / 107.5) <= 1;
    let r = await cut('60');
    check('two taxes in the prices, discount 60: both taxes are those of the smaller total', names(r) === 'Discount|Includes State tax|Includes County tax|Total' && r[0][1] === -6000 && near(r[1][1], 5.75) && near(r[2][1], 1.75) && r[3][1] === due - 6000, JSON.stringify([due, r]));
    await tax('yes', 'yes', 'incl', 'single'); r = await cut('60');
    check('tax in the prices, discount 60: the tax is that of the smaller total', names(r) === 'Discount|Includes Tax|Total' && r[0][1] === -6000 && near(r[1][1], 7.5) && r[2][1] === due - 6000, JSON.stringify([due, r]));
    r = await cut('999999'); check('tax in the prices, everything taken off: no tax is left', same(r, [['Discount', -due], ['Includes Tax', 0], ['Total', 0]]), JSON.stringify(r));
    await tax('yes', 'no', 'excl', 'single'); const top = (await s.cart()).totals; r = await cut('60');
    check('tax on top of the prices, discount 60: the tax stays and the paper says "Discount (after tax)"', Number(top.total_tax) > 0 && same(r, [['Tax', Number(top.total_tax)], ['Discount (after tax)', -6000], ['Total', Number(top.total_price) - 6000]]), JSON.stringify([top, r]));

    // The cart needs shipping, but has no rate for it.
    await tax('no', 'no', 'excl', 'single'); let kept;
    for (const [why, code] of [
      ['the shop waits for an address', `update_option('woocommerce_shipping_cost_requires_address', 'yes');`],
      ['no shipping zone fits', `update_option('woocommerce_shipping_cost_requires_address', 'no'); $z = new WC_Shipping_Zone(0); foreach ($z->get_shipping_methods() as $m) { $z->delete_shipping_method($m->instance_id); } $z = new WC_Shipping_Zone(); $z->set_zone_name('Canada'); $z->add_location('CA', 'country'); $z->save(); $z->add_shipping_method('flat_rate'); WC_Cache_Helper::get_transient_version('shipping', true);`],
    ]) {
      await s.php(code); await s.quote(); p = await s.paper(); const [row, sum] = p.rows.slice(-2);
      check(`${why}: "Shipping: Not included" is right above the total`, same(row, ['Shipping', 'Not included']) && cents(sum[1]) === Number((await s.cart()).totals.total_price), JSON.stringify(p.rows));
      await s.frame().getByLabel('Hide line prices').check(); kept = await s.save();
      check(`${why}, line prices hidden and saved: the row is still there, the total is the only money`, /Shipping\s+Not included\s+Total/.test(kept.text) && money((await s.paper()).page).join() === sum[1], kept.text);
    }
    await s.quote(await s.php(`echo get_posts(array('post_type' => 'cartquote', 'post_status' => 'any', 'title' => '${kept.number}', 'fields' => 'ids'))[0];`));
    check('the stored quote says so too', (await s.paper()).text === kept.text, (await s.paper()).text);
    await s.fill([[s.ids.care[0], 3]]); await s.quote();
    check('only a service in the cart: not a word about shipping', !/Shipping/.test((await s.paper()).text), (await s.paper()).text);
    await s.php(`update_option('t_sale', 1);`); await s.quote(); p = await s.paper();
    check('an old price that another plugin shows struck through stays off the paper', p.items.length === 1 && p.items[0][2] === '$64.00', JSON.stringify(p.items));
  },

  // The rules for the paper: groups by category, space for a signature, no line prices.
  async rules(s, check, setup) {
    const [snake, zz, , pot, moss, alva] = s.ids.simple, [Snake, Zz, Pot, Moss, Alva, Care] = ['Snake plant, 80 cm', 'ZZ plant, 60 cm', 'Self-watering pot, 30 cm', 'Moss wall panel & frame, 60 x 90 cm', 'Fern "Älva", 25 cm', 'Plant care - Every two weeks'];
    const set = (group, sign) => s.php(`update_option('cartquote_group', '${group}'); update_option('cartquote_sign', '${sign}');`);
    // Every group in the paper: its heading, if there is one, and the names of its items.
    const groups = () => s.frame().evaluate(() => [...document.querySelectorAll('.cartquote-items tbody')].map(g => [...g.querySelectorAll('th[scope=rowgroup], td b')].map(e => e.innerText.trim())));
    const items = p => p.items.filter(r => r.length === 4).sort();
    await s.user('admin'); await s.fill([[snake, 4], [moss, 2], [alva, 1], [s.ids.care[0], 3], [pot, 5], [zz, 6]]);
    await s.quote(); const plain = await s.paper(); let now = await groups();
    check('both settings off: the items in the order of the cart without headings, nothing to sign', same(now, [[Snake, Moss, Alva, Care, Pot, Zz]]) && !/Accepted by|Signature/.test(plain.text), JSON.stringify(now));
    await set('yes', 'no'); await s.quote(); let p = await s.paper(); now = await groups();
    check('groups: categories and their items in the order of the cart, a variation under the category of its product', same(now, [['Plants', Snake, Alva, Zz], ['Pots and walls', Moss, Pot], ['Care', Care]]), JSON.stringify(now));
    check('groups: every amount is the same as without them', same(items(p), items(plain)) && same(p.rows, plain.rows), JSON.stringify([p.items, p.rows]));
    await s.php(`$id = function ($name) { return get_term_by('name', $name, 'product_cat')->term_id; }; update_term_meta($id('Plants'), 'order', 1); update_term_meta($id('Care'), 'order', 9);
      wp_set_object_terms(${snake}, array($id('Plants'), $id('Care')), 'product_cat'); wp_update_term($id('Pots and walls'), 'product_cat', array('name' => 'Pots & walls')); global $wpdb; $wpdb->delete($wpdb->term_relationships, array('object_id' => ${pot}));`);
    await s.quote(); now = await groups();
    check('groups: with two categories the first by name, a "&" in a name, and "Other items" without a category', same(now, [['Care', Snake, Care], ['Pots & walls', Moss], ['Plants', Alva, Zz], ['Other items', Pot]]), JSON.stringify(now));
    check('groups: the page does not scroll sideways', (await sideways(s)) <= 0, await sideways(s));
    await set('yes', 'yes'); await s.quote(); await s.field('company').fill('Acme Ltd'); await s.frame().getByLabel('Hide line prices').check(); const saved = await s.save(); p = await s.paper();
    check('space for a signature: at the end, with lines for name, date and signature', /Accepted by\s+Name\s+Date\s+Signature$/.test(p.text.trim()) && (await s.frame().locator('.cartquote-sign p').evaluateAll(all => all.every(e => parseFloat(getComputedStyle(e).borderTopWidth) >= 1 && parseFloat(getComputedStyle(e).marginTop) >= 45))), p.text.slice(-80));
    check('groups, signature and hidden line prices together: the total is the only money', money(p.page).join() === plain.rows.pop()[1] && same(await groups(), now), money(p.page).join());
    check('and no sideways scrolling', (await sideways(s)) <= 0, await sideways(s));
    await set('no', 'no'); await s.php(`wp_update_term(get_term_by('name', 'Plants', 'product_cat')->term_id, 'product_cat', array('name' => 'Green things'));`);
    const id = await s.php(`echo get_posts(array('post_type' => 'cartquote', 'post_status' => 'any', 'title' => '${saved.number}', 'fields' => 'ids'))[0];`);
    await s.quote(id); p = await s.paper();
    check('settings off and a category renamed later: the stored quote is as it was made', p.text === saved.text && same(await groups(), now) && money(p.page).length === 1, p.text);
    await s.quote(); now = await groups();
    check('and a new quote follows the settings of today', same(now, [[Snake, Moss, Alva, Care, Pot, Zz]]) && !/Accepted by/.test((await s.paper()).text), JSON.stringify(now));
  },

  // Numbers, storing, and everything somebody could try by hand.
  async saving(s, check, setup) {
    await s.few(); await s.quote();
    const total = (await s.paper()).rows.pop()[1], all = async () => +(await s.php(`echo ${count};`));
    await s.field('name').fill('Zoltan Quill'); await s.field('company').fill('Acme Ltd'); const draft = await s.paper();
    check('before saving: "Draft", nothing stored', draft.number === 'Draft' && (await all()) === 0);
    let p = await s.save();
    check('saving puts the number into paper and title before the print window opens', p.number === 'Q-1001' && p.title === 'Quote Q-1001 Acme Ltd' && /Q-1001/.test(p.text), JSON.stringify([p.number, p.title]));
    p = await s.save();
    check('pressing again keeps the number and stores nothing new', p.number === 'Q-1001' && (await all()) === 1, p.number);
    await s.field('reference').fill('PO-1');
    check('a change makes it a draft again', (await s.paper()).number === 'Draft' && !/Q-1001/.test((await s.paper()).title));
    p = await s.save(); check('the next save gets the next number', p.number === 'Q-1002' && (await all()) === 2, p.number);
    const pair = await Promise.all(['One', 'Two'].map(c => s.byHand({ 'cartquote[company]': c }, true)));
    check('two saves fired together get two numbers', pair.map(a => a.data.number).sort().join() === 'Q-1003,Q-1004', pair.map(a => a.data.number).join());
    const ten = await Promise.all([...Array(10)].map((_, i) => s.byHand({ 'cartquote[company]': 'Ten ' + i }, true)));
    check('ten saves fired together get ten numbers', new Set(ten.map(a => a.data.number)).size === 10 && (await all()) === 14, ten.map(a => a.data.number).join());
    const race = await s.php(`$other = ''; $busy = false; add_filter('query', function ($sql) use (&$other, &$busy) { if (!$busy && !$other && stripos($sql, 'UPDATE') === 0 && strpos($sql, 'cartquote_next')) { $busy = true; $other = cartquote_number(); $busy = false; } return $sql; }); $mine = cartquote_number(); echo $mine . ',' . $other;`);
    check('somebody taking the number between reading and writing gets another one', race === 'Q-1016,Q-1015', race);
    await s.php(`update_option('cartquote_next', 1001);`); p = await s.byHand({}, true);
    check('counter set back: used numbers are skipped', p.data.number === 'Q-1015', p.data.number);
    await s.php(`delete_option('cartquote_next');`); p = await s.byHand({}, true);
    check('counter gone: saving still works and skips used numbers', p.data.number === 'Q-1016', p.data.number);

    // By hand, as a visitor and as a buyer.
    const forged = { 'cartquote[discount]': '50', 'cartquote[note]': 'FORGED', 'cartquote[total]': '1', 'cartquote[items][0][price]': '1', total: '1', discount: '50', price: '1' };
    for (const user of ['0', 'buyer']) {
      const name = user === '0' ? 'visitor' : user;
      await s.user(user); await s.few(); await s.quote();
      check(`${name}: no fields for discount and note`, (await s.field('discount').count()) + (await s.field('note').count()) === 0);
      const a = await s.byHand(forged, true), sums = money(a.text);
      check(`${name}: a discount, note or total posted by hand changes nothing`, sums[sums.length - 1] === total && !/Discount|FORGED/.test(a.text), a.text);
      const n = await all(), bad = await s.post('/?cart-quote=new', { cartquote_nonce: '0123456789', cartquote_save: 1 }), none = await s.post('/?cart-quote=new', { cartquote_save: 1 });
      check(`${name}: without the right nonce nothing is stored`, bad.status === 403 && none.status === 403 && (await all()) === n, [bad.status, none.status].join());
      const arrays = await s.post('/?cart-quote=new', { cartquote_nonce: await s.nonce(), 'cartquote[name][]': 'x', 'cartquote[hide][]': 'x', 'cartquote[company]': 'a\u0007b' });
      check(`${name}: lists and control characters instead of texts are harmless`, arrays.status === 200 && /ab/.test(arrays.text) && !/Array/.test(arrays.text), arrays.text.slice(0, 200));
      const id = await s.php(`echo get_posts(array('post_type' => 'cartquote', 'post_status' => 'any', 'title' => 'Q-1001', 'fields' => 'ids'))[0];`);
      const doors = ['/?cart-quote=' + id, '/?p=' + id, `/?post_type=cartquote&p=${id}`, '/?post_type=cartquote', '/?s=Acme', '/?s=Q-1001', `/?rest_route=/wp/v2/cartquote/${id}`, `/?rest_route=/wp/v2/posts/${id}`, '/?rest_route=/wp/v2/search&search=Q-1001', '/wp-admin/edit.php?post_type=cartquote', `/wp-admin/post.php?post=${id}&action=edit`, '/feed/?post_type=cartquote'];
      await s.get('/?t_empty=1'); // So that the total can only come from the quote. The customer's name is in none of the addresses.
      const seen = []; for (const d of doors) { const r = await s.get(d), i = r.text.search(/Zoltan/) + 1 || r.text.indexOf(total) + 1; if (i || (d === doors[0] && r.status !== 403)) seen.push(`${d} ${r.status} ${r.text.slice(Math.max(0, i - 80), i + 60)}`); }
      check(`${name}: a stored quote cannot be opened (${doors.length} addresses, no data in any answer)`, seen.length === 0, seen.join());
    }

    // Shop staff.
    await s.user('admin'); await s.few(); await s.quote();
    const cut = async d => { const a = await s.byHand({ 'cartquote[discount]': d }); const sums = money(a.text); return { off: /Discount/.test(a.text) ? sums[sums.length - 2] : '', total: sums[sums.length - 1] }; };
    const dollars = c => '$' + (c / 100).toLocaleString('en-US', { minimumFractionDigits: 2 });
    for (const [typed, off] of [['50', 5000], ['0.1', 10], ['12.345', 1235], ['999999', cents(total)], ['-20', 0], ['abc', 0], ['', 0]]) {
      const r = await cut(typed);
      check(`staff: discount "${typed}" takes off ${dollars(off)}`, r.total === dollars(cents(total) - off) && r.off === (off ? '-' + dollars(off) : ''), JSON.stringify(r));
    }
    await s.field('company').fill('Bright Desk Co.'); await s.field('note').fill('Second floor.\nRing first.'); await s.field('discount').fill('50');
    await s.frame().waitForFunction(() => /Discount/.test(document.querySelector('main').innerText), null, { timeout: 15000 });
    check('staff: the discount shows in the paper without saving', (await s.paper()).rows.pop()[1] === dollars(cents(total) - 5000) && (await s.paper()).number === 'Draft');
    p = await s.save(); const saved = p.text, number = p.number;
    check('staff: the note keeps its lines', /Second floor\.\nRing first\./.test(saved), saved);
    await s.field('discount').fill('60'); await s.field('discount').fill('50'); await s.page.waitForTimeout(1500); p = await s.save();
    check('staff: changed and changed back is the same quote', p.number === number && p.text === saved, p.number);
    await s.php(`$p = wc_get_product(${s.ids.simple[0]}); $p->set_regular_price('99.00'); $p->save(); update_option('cartquote_prefix', 'X-'); update_option('cartquote_terms', 'New terms');`);

    // The list and the stored paper.
    await s.get('/wp-admin/'); // The first visit of an administrator goes to WooCommerce's own welcome page.
    await s.go('/wp-admin/edit.php?post_type=cartquote');
    const list = await s.frame().evaluate(() => ({ head: [...document.querySelectorAll('thead th')].map(e => (e.querySelector('a span') || e).innerText.trim()), row: [...document.querySelector('#the-list tr').cells].slice(1).map(c => c.innerText.trim()), menu: !!document.querySelector('#toplevel_page_woocommerce a[href*="post_type=cartquote"]') }));
    check('list under WooCommerce with number, customer, total, made by, date', list.menu && list.head.join('|') === 'Number|Customer|Total|Made by|Date' && list.row[0].startsWith(number) && list.row[1] === 'Bright Desk Co.' && list.row[2] === dollars(cents(total) - 5000) && list.row[3] === 'admin' && !/Private|Edit/.test(list.row.join()), JSON.stringify(list));
    await s.frame().locator('#the-list .row-title').first().click(); await s.frame().locator('main.cartquote-paper').waitFor({ timeout: 30000 });
    p = await s.paper();
    check('a click opens the same paper, also after a new price and new terms', p.text === saved && p.title === `Quote ${number} Bright Desk Co.`, p.text);
    check('the stored paper is read-only and can be printed', (await s.frame().locator('input, textarea, select').count()) === 0 && (await s.frame().locator('button').innerText()) === 'Save as PDF');
    check('a number that does not exist gives 404', (await s.get('/?cart-quote=999999')).status === 404 && (await s.get('/?cart-quote=1')).status === 404);
    const hosts = await s.frame().evaluate(() => performance.getEntriesByType('resource').map(e => e.name).filter(u => !u.startsWith(location.origin)));
    check('the quote page asks no other site for anything', hosts.length === 0, hosts.join());

    // The settings, typed and saved like somebody would do it.
    await s.go('/wp-admin/admin.php?page=wc-settings&tab=cartquote');
    const names = await s.frame().evaluate(() => [...document.querySelectorAll('[name^=cartquote_]')].map(e => e.name.slice(10)));
    check('ten settings in one tab', names.join() === 'who,prefix,next,days,address,group,terms,sign,button,color', names.join());
    await s.frame().locator('#cartquote_group').check(); await s.frame().locator('#cartquote_sign').check();
    await s.frame().locator('#cartquote_prefix').fill('WF-'); await s.frame().locator('#cartquote_next').fill('7'); await s.frame().locator('#cartquote_days').fill('0');
    await s.frame().locator('#cartquote_address').fill('Tel. 555-0100\nsales@example.com'); await s.frame().locator('#cartquote_terms').fill('Pots & plants <b>stay</b> ours until paid.\nQuestions? < 5 days is best.');
    await Promise.all([s.frame().waitForNavigation({ timeout: 60000 }), s.frame().locator('.woocommerce-save-button').click()]);
    check('settings are kept as typed, without HTML', (await s.frame().locator('#cartquote_terms').inputValue()) === 'Pots & plants stay ours until paid.\nQuestions? < 5 days is best.' && (await s.frame().locator('#cartquote_next').inputValue()) === '7');
    await s.quote(); p = await s.save(); const heads = await s.frame().locator('.cartquote-items tbody th').allInnerTexts();
    check('and used: WF-7, extra lines, terms, no "Valid until", groups, space for a signature', p.number === 'WF-7' && heads.join() === 'Plants,Pots and walls,Care' && /Accepted by/.test(p.text) && /Tel\. 555-0100\nsales@example\.com/.test(p.text) && /Pots & plants stay ours/.test(p.text) && !/Valid until/.test(p.text), p.text);
    await s.go('/?t_user=buyer'); check('a buyer cannot open the settings', !/cartquote_prefix/.test((await s.get('/wp-admin/admin.php?page=wc-settings&tab=cartquote')).text)); await s.user('admin');

    // Without WooCommerce, and deleted.
    const n = await all();
    await s.php(`require_once ABSPATH . 'wp-admin/includes/plugin.php'; deactivate_plugins('woocommerce/woocommerce.php');`);
    const off = [await s.get('/'), await s.get('/?cart-quote=new'), await s.get('/wp-admin/plugins.php')];
    check('WooCommerce off: the site works', off.every(r => r.status === 200 && !/critical error/.test(r.text)), off.map(r => r.status).join());
    const gone = await s.php(`require_once ABSPATH . 'wp-admin/includes/plugin.php'; deactivate_plugins('cart-quote/cart-quote.php'); uninstall_plugin('cart-quote/cart-quote.php'); global $wpdb; echo $wpdb->get_var("SELECT COUNT(*) FROM $wpdb->options WHERE option_name LIKE 'cartquote%'") . ',' . $wpdb->get_var("SELECT COUNT(*) FROM $wpdb->posts WHERE post_type = 'cartquote'");`);
    check('plugin deleted: no option left, every stored quote still there', gone === '0,' + n, gone);
  },

  // The PDF of a cart with 40 lines.
  async print(s, check, setup) {
    await s.php(`update_option('t_details', 1); update_option('cartquote_terms', "Prices hold until the date above.");
      WC()->cart->empty_cart(); for ($i = 1; $i <= 40; $i++) { $k = sprintf('%02d', $i); $p = new WC_Product_Simple(); $p->set_name("Plant $k" . ($i % 4 ? '' : ' with a long name that needs a second line on the paper, in a pot of recycled glass')); $p->set_sku("T-$k"); $p->set_regular_price(10 + $i * 1.37); $p->set_status('publish'); $p->save(); }`);
    const ids = JSON.parse(await s.php(`echo json_encode(array_map(function ($i) { return wc_get_product_id_by_sku(sprintf('T-%02d', $i)); }, range(1, 40)));`));
    await s.fill(ids.map((id, i) => [id, i % 3 + 1]));
    const tab = await s.context.newPage(), dir = fs.mkdtempSync(path.join(os.tmpdir(), 'cartquote-'));
    try {
      await tab.goto(s.base + '/?cart-quote=new');
      await tab.evaluate(() => { window.n = 0; window.print = () => { n++; }; });
      const save = async () => { const n = await tab.evaluate(() => window.n); await tab.locator('.cartquote-bar button').click(); await tab.waitForFunction(n => window.n > n, n, { timeout: 60000 }); };
      const pdf = async (format, css = '/**/', displayHeaderFooter = false) => { // The text of every page. css: more rules for this one PDF.
        const file = path.join(dir, format + '.pdf'), style = await tab.addStyleTag({ content: css });
        await tab.pdf({ path: file, format, preferCSSPageSize: true, displayHeaderFooter }); await style.evaluate(e => e.remove());
        return execFileSync(process.env.PDFTOTEXT || 'pdftotext', ['-layout', '-enc', 'UTF-8', file, '-'], { encoding: 'utf8' }).split('\f').slice(0, -1);
      };
      await tab.locator('[name="cartquote[company]"]').fill('Acme Ltd'); await save();
      const total = await tab.locator('.cartquote-total td').innerText();
      for (const format of ['A4', 'Letter']) {
        const pages = await pdf(format), found = (page, re) => [...page.matchAll(re)].map(m => m[1]).join();
        const names = pages.map(p => found(p, /Plant (\d\d)/g)), ends = pages.map(p => found(p, /SKU: T-(\d\d)/g));
        check(`${format}: 40 lines on ${pages.length} pages, the table header on every page`, pages.length > 1 && pages.every(p => /Item\s+Quantity\s+Price\s+Total/.test(p)), pages.length);
        check(`${format}: all 40 lines once, none split over two pages`, names.join() === ends.join() && names.join() === [...Array(40)].map((_, i) => String(i + 1).padStart(2, '0')).join(), names.join(' / ') + ' ## ' + ends.join(' / '));
        check(`${format}: number and total ${total} as on the page, nothing of the bar`, /Q-1001/.test(pages[0]) && money(pages[pages.length - 1]).pop() === total && !/Save as PDF|Back to cart|Customer name/.test(pages.join()), money(pages[pages.length - 1]).join());
      }
      // "Headers and footers" switched on in the print window: the browser wants to add the date, the title and the web address.
      const foreign = pages => pages.filter(p => p.includes(new URL(s.base).host) || /\d:\d\d/.test(p)).length;
      const boxes = await pdf('A4', undefined, true), bare = await pdf('A4', '@page{@top-left{content:normal}@bottom-right{content:normal}}', true);
      check(`page numbers, and the browser's own lines stay off the paper (without our boxes: on ${foreign(bare)} of ${bare.length} pages)`, foreign(boxes) === 0 && foreign(bare) === bare.length && boxes.every((p, i) => new RegExp(`\\s${i + 1} ?/ ?${boxes.length}\\s`).test(p)), boxes.map(p => p.trim().slice(-60)).join(' ## '));
      await tab.getByLabel('Hide line prices').check(); await save();
      const only = (await pdf('A4')).join('\n');
      check('"Hide line prices": the total is the only money in the PDF', money(only).join() === total && /Q-1002/.test(only), money(only).join());
      const id = await s.php(`echo get_posts(array('post_type' => 'cartquote', 'post_status' => 'any', 'title' => 'Q-1002', 'fields' => 'ids'))[0];`);
      await s.user('admin'); await tab.goto(s.base + '/?cart-quote=' + id);
      check('the stored quote prints the same', (await pdf('A4')).join('\n') === only);
      check('no logo in the theme: the shop name is there', (await tab.locator('.cartquote-shop').innerText()) === 'Wednesday Fern' && (await tab.locator('.cartquote-logo').count()) === 0);
      await s.php(`$f = wp_upload_bits('logo.png', null, base64_decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==')); $id = wp_insert_attachment(array('post_mime_type' => 'image/png', 'post_title' => 'Logo', 'post_status' => 'inherit'), $f['file']); wp_update_attachment_metadata($id, array('width' => 1, 'height' => 1, 'file' => _wp_relative_upload_path($f['file']))); set_theme_mod('custom_logo', $id);`);
      await tab.reload();
      check('logo in the theme: it takes the place of the shop name', (await tab.locator('.cartquote-shop').count()) === 0 && (await tab.locator('.cartquote-logo').evaluate(e => e.naturalWidth === 1 && e.alt === 'Wednesday Fern')));

      // Groups of two items and the space for a signature, with the items or the sums at 26 different heights on the page. Then the same without the one rule, to see that these heights would show a mistake.
      await s.php(`foreach (array(${ids}) as $i => $id) { wp_set_object_terms($id, sprintf('Group %02d', intdiv($i, 2) + 1), 'product_cat'); } update_option('cartquote_group', 'yes'); update_option('cartquote_sign', 'yes');`);
      await s.fill(ids.map(id => [id, 1])); await tab.goto(s.base + '/?cart-quote=new');
      const wrong = async (part, css, test) => { let n = 0; for (let h = 0; h < 26; h++) if (test(await pdf('A4', `@page{@bottom-right{content:normal}} .cartquote-paper .cartquote-${part}{margin-top:${h * 40}px} ${css}`))) n++; return n; };
      for (const [name, part, css, test] of [
        ['groups: no heading stays alone at the bottom of a page', 'items', '.cartquote-items tr{break-after:auto!important}', pages => pages.some(p => /Group \d\d\s*$/.test(p))],
        ['subtotal and total are never on two pages', 'sums', '.cartquote-sums{break-inside:auto!important}', pages => pages.findIndex(p => /Subtotal\s+\$/.test(p)) !== pages.findIndex(p => /\sTotal\s+\$/.test(p))],
        ['the space for a signature is never on two pages or alone on a page', 'items', '.cartquote-sign{break-inside:auto!important;break-before:auto!important}', pages => pages.filter(p => /Accepted by|Signature/.test(p)).length !== 1 || pages.some(p => /^\s*Accepted by/.test(p))],
      ]) {
        const ours = await wrong(part, '', test), without = await wrong(part, css, test);
        check(`${name}, in 26 PDFs (without our rule: in ${without})`, ours === 0 && without > 0, `${ours} / ${without}`);
      }
      const order = [...Array(60)].map((_, i) => String(i % 3 ? i - Math.floor(i / 3) : i / 3 + 1).padStart(2, '0'));
      const mixed = await wrong('items', '', pages => !same([...pages.join().matchAll(/Group (\d\d)|Plant (\d\d)/g)].map(m => m[1] || m[2]), order) || pages.some(p => /Plant \d\d/.test(p) && !/Item\s+Quantity\s+Price\s+Total/.test(p)));
      check('groups: 20 headings and 40 items in the right order and the table header on every page, in all 26', mixed === 0, mixed);
    } finally { fs.rmSync(dir, { recursive: true, force: true }); await tab.close(); }
  },
};

(async () => {
  const jobs = [];
  for (const setup in setups) for (const part in parts) if (part !== 'print' || setup === 'desktop' || setup === 'old') jobs.push([setup, part]);
  const wanted = process.argv[2] ? jobs.filter(([a, b]) => process.argv[2] === a || process.argv[2] === b || process.argv[2] === `${a}:${b}`) : jobs;
  const sum = {}; let failed = wanted.length ? 0 : 1;
  const run = async ([setup, part]) => {
    const name = `${setup}:${part}`, t = Date.now(); sum[name] = [0, 0]; let s;
    const check = (what, ok, more) => { sum[name][ok ? 0 : 1]++; if (!ok) failed++; console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}  ${what}${ok || more === undefined ? '' : '  >> ' + String(more).slice(0, 600)}`); };
    try {
      s = await shop(setup); sum[name].version = `WooCommerce ${s.ids.wc}, WordPress ${s.ids.wp}, PHP ${s.ids.php}`;
      await parts[part](s, check, setup);
      const log = (await s.php(`echo is_file(WP_CONTENT_DIR . '/debug.log') ? file_get_contents(WP_CONTENT_DIR . '/debug.log') : '';`)).split('\n').filter(l => /cart-?quote|PHP Fatal/i.test(l));
      check('no PHP notice from the plugin', log.length === 0, log[0]);
      // Not counted: the refusals above, and what the browser says when the default theme, which fades from page to page, leads to a page without that (also to a plain file).
      const errors = s.errors.filter(e => !/status of (400|403|404)|ViewTransition opt-in disabled/.test(e));
      check('no console error', errors.length === 0, errors.join(' | '));
    } catch (e) { check('the part ran to its end', false, e.stack || e); } finally { if (s) await s.browser.close(); }
    sum[name].time = Math.round((Date.now() - t) / 1000);
  };
  await Promise.all([0, 1, 2].map(async () => { while (wanted.length) await run(wanted.shift()); }));
  console.log(); for (const k in sum) console.log(`${k}: ${sum[k][0]} passed, ${sum[k][1]} failed  (${sum[k].version}, ${sum[k].time} s)`);
  process.exit(failed ? 1 : 0);
})();
