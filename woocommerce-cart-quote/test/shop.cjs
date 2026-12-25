// Starts a throwaway WooCommerce shop in WordPress Playground (it runs inside the browser page) and opens it with Playwright.
// Nothing is installed: Playground downloads WordPress, WooCommerce and the theme from wordpress.org into the page's memory.
const fs = require('fs'), path = require('path');
const { chromium } = require(process.env.PLAYWRIGHT || 'playwright');

// The made-up shop: an office plant company.
const setup = `<?php require '/wordpress/wp-load.php';
foreach (array(
  'woocommerce_coming_soon' => 'no',
  'woocommerce_store_address' => '18 Example Street',
  'woocommerce_store_address_2' => 'Unit 4',
  'woocommerce_store_city' => 'Columbus',
  'woocommerce_store_postcode' => '43004',
  'woocommerce_default_country' => 'US:OH',
  'woocommerce_currency' => 'USD',
  'woocommerce_onboarding_profile' => array('skipped' => true),
  'woocommerce_enable_coupons' => 'yes',
) as $k => $v) { update_option($k, $v); }
WC_Install::create_pages();
$ids = $cats = array();
foreach (array('Plants', 'Pots and walls', 'Care') as $name) { $cats[$name] = wp_insert_term($name, 'product_cat')['term_id']; }
foreach (array(
  'Snake plant, 80 cm' => array('64.00', 'Plants'), 'ZZ plant, 60 cm' => array('58.50', 'Plants'), 'Boston fern' => array('32.00', 'Plants'),
  'Self-watering pot, 30 cm' => array('41.25', 'Pots and walls'), 'Moss wall panel & frame, 60 x 90 cm' => array('189.00', 'Pots and walls'), 'Fern "Älva", 25 cm' => array('19.90', 'Plants'),
) as $name => list($price, $cat)) {
  $p = new WC_Product_Simple(); $p->set_name($name); $p->set_category_ids(array($cats[$cat])); $p->set_regular_price($price); $p->set_status('publish'); $ids[] = $p->save();
}
$a = new WC_Product_Attribute(); $a->set_name('Visits'); $a->set_options(array('Every two weeks', 'Every month')); $a->set_visible(true); $a->set_variation(true);
$v = new WC_Product_Variable(); $v->set_name('Plant care'); $v->set_category_ids(array($cats['Care'])); $v->set_attributes(array($a)); $v->set_status('publish'); $vid = $v->save();
$vars = array();
foreach (array('Every two weeks' => '90', 'Every month' => '55') as $opt => $price) {
  $w = new WC_Product_Variation(); $w->set_parent_id($vid); $w->set_attributes(array('visits' => $opt)); $w->set_regular_price($price); $w->set_virtual(true); $w->set_status('publish'); $vars[] = $w->save();
}
$c = new WC_Coupon(); $c->set_code('WELCOME10'); $c->set_discount_type('percent'); $c->set_amount(10); $c->save();
wp_insert_post(array('post_type' => 'page', 'post_status' => 'publish', 'post_title' => 'Cart classic', 'post_name' => 'cart-classic', 'post_content' => '<!-- wp:shortcode -->[woocommerce_cart]<!-- /wp:shortcode -->'));
if (!username_exists('buyer')) { wp_insert_user(array('user_login' => 'buyer', 'user_pass' => wp_generate_password(), 'user_email' => 'buyer@example.com', 'role' => 'customer', 'first_name' => 'Rosa', 'last_name' => 'Kim')); }
flush_rewrite_rules();
file_put_contents('/wordpress/ids.json', json_encode(array('simple' => $ids, 'care' => $vars, 'wc' => WC()->version, 'wp' => get_bloginfo('version'), 'php' => PHP_VERSION)));`;

// Test-only switches: /?t_user=admin|buyer|0 signs in or out, /?t_classic=1 makes the shortcode page the cart page, /?t_empty=1 empties the cart, /?t_opt=name&v=value sets an option.
const helper = `<?php add_action('wp_loaded', function () {
  if (isset($_GET['t_user'])) { wp_logout(); if ($_GET['t_user'] !== '0') { $u = get_user_by('login', $_GET['t_user']); wp_set_auth_cookie($u->ID, true); } echo 'user ok'; exit; }
  if (isset($_GET['t_classic'])) { update_option('woocommerce_cart_page_id', get_page_by_path('cart-classic')->ID); echo 'classic ok'; exit; }
  if (isset($_GET['t_empty'])) { WC()->cart->empty_cart(); echo 'empty ok'; exit; }
  if (isset($_GET['t_opt'])) { update_option(sanitize_key($_GET['t_opt']), wp_unslash($_GET['v'])); echo 'option ok'; exit; }
}, 99);`;

const blueprint = opt => ({
  preferredVersions: { php: opt.php || '8.3', wp: opt.wp || 'latest' },
  features: { networking: true },
  landingPage: '/',
  steps: [
    ...(opt.theme ? [{ step: 'installTheme', themeData: { resource: 'wordpress.org/themes', slug: opt.theme }, options: { activate: true } }] : []),
    { step: 'installPlugin', pluginData: { resource: 'wordpress.org/plugins', slug: opt.woo ? `woocommerce.${opt.woo}.zip` : 'woocommerce' }, options: { activate: true } },
    { step: 'setSiteOptions', options: { permalink_structure: '/%postname%/', blogname: 'Wednesday Fern', blogdescription: 'Office plants, supplied and looked after' } },
    { step: 'runPHP', code: setup },
    { step: 'mkdir', path: '/wordpress/wp-content/mu-plugins' },
    { step: 'writeFile', path: '/wordpress/wp-content/mu-plugins/t-helper.php', data: helper },
    { step: 'mkdir', path: '/wordpress/wp-content/plugins/cart-quote' },
    { step: 'writeFile', path: '/wordpress/wp-content/plugins/cart-quote/cart-quote.php', data: fs.readFileSync(path.join(__dirname, '..', 'cart-quote.php'), 'utf8') },
    { step: 'activatePlugin', pluginPath: '/wordpress/wp-content/plugins/cart-quote/cart-quote.php' },
    ...(opt.steps || []),
  ],
});

// open({theme, woo, wp, php, viewport, touch, scale, steps}) -> {browser, context, page, frame(), go(path), errors, base}
async function open(opt = {}) {
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  const context = await browser.newContext({ viewport: opt.viewport || { width: 1280, height: 900 }, hasTouch: !!opt.touch, deviceScaleFactor: opt.scale || 1, acceptDownloads: true });
  const page = await context.newPage();
  const errors = [];
  page.on('console', m => { if (m.type() === 'error') errors.push(m.text().slice(0, 200)); });
  page.on('pageerror', e => errors.push('pageerror ' + String(e).slice(0, 200)));
  await page.goto('https://playground.wordpress.net/?mode=seamless#' + Buffer.from(JSON.stringify(blueprint(opt))).toString('base64'));
  const wp = page.frameLocator('iframe#playground-viewport, iframe.playground-viewport').first().frameLocator('iframe#wp');
  await wp.locator('body.home, body.blog, body.page, .wp-site-blocks').first().waitFor({ timeout: 240000 });
  const frame = () => page.frames().find(f => /scope:/.test(f.url()) && !/remote\.html/.test(f.url()));
  const base = frame().url().replace(/(scope:[^/]+).*/, '$1');
  const go = p => frame().goto(base + p, { waitUntil: 'load', timeout: 120000 });
  await go('/?t_user=0'); // Playground signs in by itself: start as a visitor.
  return { browser, context, page, frame, go, errors, base };
}
module.exports = { open };
