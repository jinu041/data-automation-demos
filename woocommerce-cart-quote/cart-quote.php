<?php
/**
 * Plugin Name:          Cart Quote
 * Description:          Adds a "Get a PDF quote" button to the WooCommerce cart. Every quote gets a number, is stored under WooCommerce > Quotes and is saved as a PDF from the browser's print window.
 * Version:              1.0.0
 * Requires at least:    6.8
 * Requires PHP:         7.4
 * Requires Plugins:     woocommerce
 * WC requires at least: 9.9
 * WC tested up to:      11.4
 * License:              GPL-2.0-or-later
 * License URI:          https://www.gnu.org/licenses/gpl-2.0.html
 * Text Domain:          cart-quote
 */

defined( 'ABSPATH' ) || exit;

// The settings and their defaults. Each one is stored as the option cartquote_<name>.
const CARTQUOTE_DEFAULTS = array( 'who' => 'everyone', 'prefix' => 'Q-', 'next' => 1001, 'days' => 14, 'address' => '', 'group' => 'no', 'terms' => '', 'sign' => 'no', 'button' => '', 'color' => '#24594a' );

register_activation_hook( __FILE__, 'cartquote_add_counter' );
register_uninstall_hook( __FILE__, 'cartquote_uninstall' );
add_action( 'before_woocommerce_init', function () {
	\Automattic\WooCommerce\Utilities\FeaturesUtil::declare_compatibility( 'custom_order_tables', __FILE__, true );
	\Automattic\WooCommerce\Utilities\FeaturesUtil::declare_compatibility( 'cart_checkout_blocks', __FILE__, true );
} );
add_action( 'plugins_loaded', function () {
	if ( ! class_exists( 'WooCommerce' ) ) {
		return; // WooCommerce is off: do nothing.
	}
	add_action( 'template_redirect', 'cartquote_route', 20 ); // After the plugins that send visitors to a login page.
	add_action( 'init', 'cartquote_register_list' );
	add_filter( 'render_block_woocommerce/proceed-to-checkout-block', 'cartquote_button' );
	add_action( 'woocommerce_proceed_to_checkout', function () { echo cartquote_button(); }, 30 ); // phpcs:ignore WordPress.Security.EscapeOutput -- Escaped in the function.
	add_filter( 'woocommerce_settings_tabs_array', function ( $tabs ) { return $tabs + array( 'cartquote' => __( 'Quotes', 'cart-quote' ) ); }, 50 );
	add_action( 'woocommerce_settings_cartquote', function () { woocommerce_admin_fields( cartquote_settings() ); } );
	add_action( 'woocommerce_update_options_cartquote', function () { woocommerce_update_options( cartquote_settings() ); } );
	add_filter( 'woocommerce_admin_settings_sanitize_option', function ( $value, $option ) { // Kept as plain text, so that a "&" stays a "&".
		return in_array( $option['id'], array( 'cartquote_address', 'cartquote_terms' ), true ) ? cartquote_text( $value ) : $value;
	}, 10, 2 );
} );

/** Creates the counter of the quote numbers, if there is none. */
function cartquote_add_counter() {
	add_option( 'cartquote_next', CARTQUOTE_DEFAULTS['next'], '', false );
}

/** Runs when the plugin is deleted: the settings go, the stored quotes stay. */
function cartquote_uninstall() {
	foreach ( array_keys( CARTQUOTE_DEFAULTS ) as $name ) {
		delete_option( 'cartquote_' . $name );
	}
}

/** One setting, or its default until it is saved for the first time. */
function cartquote_option( $name ) {
	return get_option( 'cartquote_' . $name, CARTQUOTE_DEFAULTS[ $name ] );
}

/** The fields of WooCommerce > Settings > Quotes. */
function cartquote_settings() {
	$who    = array( 'everyone' => __( 'Everyone', 'cart-quote' ), 'users' => __( 'Logged-in users', 'cart-quote' ), 'staff' => __( 'Shop staff only', 'cart-quote' ) );
	$fields = array(
		'who'     => array( 'select', __( 'Who can make quotes', 'cart-quote' ), __( 'Shop staff are the people who can manage WooCommerce.', 'cart-quote' ), array( 'options' => $who ) ),
		'prefix'  => array( 'text', __( 'Number prefix', 'cart-quote' ), '' ),
		'next'    => array( 'number', __( 'Next number', 'cart-quote' ), __( 'Goes up by itself. A number that a stored quote already has is skipped.', 'cart-quote' ), array( 'autoload' => false, 'custom_attributes' => array( 'min' => 1 ) ) ),
		'days'    => array( 'number', __( 'Valid for how many days', 'cart-quote' ), __( '0 leaves "Valid until" out.', 'cart-quote' ), array( 'custom_attributes' => array( 'min' => 0 ) ) ),
		'address' => array( 'textarea', __( 'Extra lines under the address', 'cart-quote' ), __( 'For example phone, e-mail and tax number. The address itself is on the General tab.', 'cart-quote' ), array( 'css' => 'width:400px;height:75px' ) ),
		'group'   => array( 'checkbox', __( 'Group the items by category', 'cart-quote' ), __( 'Put the items of one product category together under its name', 'cart-quote' ) ),
		'terms'   => array( 'textarea', __( 'Terms text', 'cart-quote' ), __( 'Printed at the end of every new quote.', 'cart-quote' ), array( 'css' => 'width:400px;height:110px' ) ),
		'sign'    => array( 'checkbox', __( 'Space for a signature', 'cart-quote' ), __( 'Add lines for name, date and signature at the end of the paper', 'cart-quote' ) ),
		'button'  => array( 'text', __( 'Button text', 'cart-quote' ), '', array( 'placeholder' => __( 'Get a PDF quote', 'cart-quote' ) ) ),
		'color'   => array( 'color', __( 'Accent colour', 'cart-quote' ), __( 'For the lines on the paper and the save button.', 'cart-quote' ), array( 'css' => 'width:6em' ) ),
	);
	$list = array( array( 'type' => 'title', 'id' => 'cartquote_options', 'title' => __( 'PDF quotes from the cart', 'cart-quote' ) ) );
	foreach ( $fields as $name => $field ) {
		$list[] = array( 'id' => 'cartquote_' . $name, 'default' => CARTQUOTE_DEFAULTS[ $name ], 'type' => $field[0], 'title' => $field[1], 'desc' => $field[2] ) + ( $field[3] ?? array() );
	}
	$list[] = array( 'type' => 'sectionend', 'id' => 'cartquote_options' );
	return $list;
}

/** Quotes are for everyone, for logged-in users or for shop staff. */
function cartquote_allowed() {
	$who = cartquote_option( 'who' );
	return current_user_can( 'manage_woocommerce' ) || 'everyone' === $who || ( 'users' === $who && is_user_logged_in() );
}

/** Adds the button after the given HTML. In a block theme it is the theme's outline button, elsewhere its plain button. */
function cartquote_button( $html = '' ) {
	if ( ! cartquote_allowed() ) {
		return $html;
	}
	$block = wp_is_block_theme();
	$link  = '<a class="' . ( $block ? 'wp-block-button__link wp-element-button' : 'button' ) . '" href="' . esc_url( home_url( '/?cart-quote=new' ) ) . '">' . esc_html( wp_strip_all_tags( cartquote_option( 'button' ) ) ?: __( 'Get a PDF quote', 'cart-quote' ) ) . '</a>';
	if ( $block ) {
		$link = do_blocks( '<!-- wp:button {"className":"is-style-outline"} --><div class="wp-block-button is-style-outline">' . $link . '</div><!-- /wp:button -->' );
	}
	wp_register_style( 'cartquote', false, array(), '1.0.0' );
	wp_enqueue_style( 'cartquote' );
	// As wide as the checkout button. Hidden while the Cart block is loading and does not know yet if the cart is empty.
	wp_add_inline_style( 'cartquote', '.cartquote{margin-top:12px}.cartquote.woocommerce :is(div,a){display:block;float:none;width:auto;margin:0;text-align:center}.is-loading .cartquote{display:none}' );
	return $html . '<div class="cartquote woocommerce">' . $link . '</div>';
}

/** Answers /?cart-quote=new (the quote page, and saving from it) and /?cart-quote=<id> (a stored quote). */
function cartquote_route() {
	$which = $_GET['cart-quote'] ?? ''; // phpcs:ignore WordPress.Security -- Only compared or made a number.
	if ( ! $which ) {
		return;
	}
	$post = 'POST' === ( $_SERVER['REQUEST_METHOD'] ?? '' );
	$stop = function ( $code, $message ) use ( $post ) {
		if ( $post ) {
			wp_send_json_error( $message, $code );
		}
		wp_die( esc_html( $message ), '', array( 'response' => $code, 'link_url' => wc_get_cart_url(), 'link_text' => esc_html__( 'Back to cart', 'cart-quote' ) ) ); // phpcs:ignore WordPress.Security.EscapeOutput
	};
	WC_Cache_Helper::set_nocache_constants();
	nocache_headers();
	header( 'X-Robots-Tag: noindex' );
	if ( 'new' !== $which ) {
		if ( ! current_user_can( 'manage_woocommerce' ) ) {
			$stop( 403, __( 'Only shop staff can open a stored quote.', 'cart-quote' ) );
		}
		$quote = 'cartquote' === get_post_type( absint( $which ) ) ? get_post_meta( absint( $which ), '_cartquote', true ) : '';
		is_array( $quote ) ? cartquote_page( $quote, true ) : $stop( 404, __( 'There is no such quote.', 'cart-quote' ) );
	}
	if ( ! cartquote_allowed() ) {
		$stop( 403, __( 'You cannot make quotes with this account.', 'cart-quote' ) );
	}
	if ( WC()->cart->is_empty() ) {
		$stop( 400, __( 'Your cart is empty.', 'cart-quote' ) );
	}
	if ( ! $post ) {
		cartquote_page( cartquote_from_cart() );
	}
	if ( ! check_ajax_referer( 'woocommerce-cartquote', 'cartquote_nonce', false ) ) {
		$stop( 403, __( 'This page is too old. Reload it and try again.', 'cart-quote' ) );
	}
	$quote = cartquote_from_cart();
	if ( isset( $_POST['cartquote_save'] ) ) {
		$quote = cartquote_store( $quote ) ?: $stop( 500, __( 'The quote could not be saved. Please try again.', 'cart-quote' ) );
	}
	ob_start();
	cartquote_paper( $quote );
	wp_send_json_success( array( 'html' => ob_get_clean(), 'number' => $quote['number'], 'title' => cartquote_title( $quote ) ) );
}

/** The plain text of a piece of HTML. */
function cartquote_text( $html ) {
	return trim( html_entity_decode( wp_strip_all_tags( $html ), ENT_QUOTES, 'UTF-8' ) );
}

/** The page title, which the browser offers as the name of the PDF: "Quote Q-1001 Acme Ltd". */
function cartquote_title( $quote ) {
	/* translators: 1: quote number, 2: company or name of the customer */
	return trim( sprintf( __( 'Quote %1$s %2$s', 'cart-quote' ), $quote['number'], $quote['company'] ?: $quote['name'] ) );
}

/** A new quote: every amount comes from the shop's own cart, only texts and choices come from the form. */
function cartquote_from_cart() {
	$typed = isset( $_POST['cartquote'] ) && is_array( $_POST['cartquote'] ) ? wp_unslash( $_POST['cartquote'] ) : array(); // phpcs:ignore WordPress.Security -- Checked in cartquote_route(), cleaned below.
	$staff = current_user_can( 'manage_woocommerce' );
	$text  = function ( $field, $length ) use ( $typed ) { // Kept as typed, also a "<", without control characters. Escaped when printed.
		$value = isset( $typed[ $field ] ) && is_string( $typed[ $field ] ) ? wp_check_invalid_utf8( $typed[ $field ] ) : '';
		return mb_substr( trim( preg_replace( '/[^\P{Cc}\n\t]/u', '', $value ) ), 0, $length );
	};
	$price = function ( $html ) { // Without the old price that a discount plugin shows struck through.
		return cartquote_text( preg_replace( '#<del\b.*?</del>|<span class="screen-reader-text">.*?</span>#s', '', $html ) );
	};
	wc_maybe_define_constant( 'WOOCOMMERCE_CART', true ); // Plugins that add fees on the cart page add them here too.
	$cart = WC()->cart;
	$cart->calculate_totals();
	$with_tax = $cart->display_prices_including_tax();
	$items    = array();
	foreach ( $cart->get_cart() as $key => $line ) { // With the filters of the cart, so add-ons that change a line there change it here.
		$product = $line['data'];
		if ( ! $product->exists() || $line['quantity'] <= 0 || ! apply_filters( 'woocommerce_cart_item_visible', true, $line, $key ) ) {
			continue;
		}
		$items[] = array(
			'category' => cartquote_text( wc_get_product_terms( $product->get_parent_id() ?: $product->get_id(), 'product_cat', array( 'orderby' => 'name', 'fields' => 'names' ) )[0] ?? '' ), // Of a variation: that of its product.
			'name'     => cartquote_text( apply_filters( 'woocommerce_cart_item_name', $product->get_name(), $line, $key ) ),
			/* translators: %s: article number */
			'details'  => trim( cartquote_text( wc_get_formatted_cart_item_data( $line, true ) ) . "\n" . ( $product->get_sku() ? sprintf( __( 'SKU: %s', 'cart-quote' ), $product->get_sku() ) : '' ) ),
			'quantity' => $line['quantity'],
			'price'    => $price( apply_filters( 'woocommerce_cart_item_price', $cart->get_product_price( $product ), $line, $key ) ),
			'total'    => $price( apply_filters( 'woocommerce_cart_item_subtotal', $cart->get_product_subtotal( $product, $line['quantity'] ), $line, $key ) ),
		);
	}

	// The rows under the items, in the order of the cart.
	$rows = array( array( __( 'Subtotal', 'cart-quote' ), $cart->get_cart_subtotal() ) );
	foreach ( $cart->get_coupons() as $coupon ) {
		$rows[] = array( wc_cart_totals_coupon_label( $coupon, false ), wc_price( -$cart->get_coupon_discount_amount( $coupon->get_code(), ! $with_tax ) ) );
	}
	foreach ( $cart->get_fees() as $fee ) {
		$rows[] = array( $fee->name, wc_price( $fee->total + ( $with_tax ? $fee->tax : 0 ) ) );
	}
	$chosen = (array) WC()->session->get( 'chosen_shipping_methods' );
	$ways   = array();
	foreach ( $cart->needs_shipping() && $cart->show_shipping() ? WC()->shipping()->get_packages() : array() as $i => $package ) {
		if ( isset( $chosen[ $i ], $package['rates'][ $chosen[ $i ] ] ) ) {
			$ways[] = $package['rates'][ $chosen[ $i ] ]->get_label();
		}
	}
	if ( $ways ) {
		/* translators: %s: shipping method */
		$rows[] = array( sprintf( __( 'Shipping: %s', 'cart-quote' ), implode( ', ', $ways ) ), wc_price( $cart->get_shipping_total() + ( $with_tax ? $cart->get_shipping_tax() : 0 ) ) );
	}
	$total    = (float) $cart->get_total( 'edit' );
	$discount = $staff && is_numeric( $typed['discount'] ?? '' ) ? round( (float) $typed['discount'], wc_get_price_decimals() ) : 0;
	$discount = max( 0, min( $total, $discount ) );
	$taxed    = $cart->get_total_tax() > 0;
	$off      = $discount > 0 ? array( array( $taxed && ! $with_tax ? __( 'Discount (after tax)', 'cart-quote' ) : __( 'Discount', 'cart-quote' ), wc_price( -$discount ) ) ) : array();
	$taxes    = array();
	if ( wc_tax_enabled() && ( ! $with_tax || $taxed ) ) {
		$left = $with_tax && $discount > 0 ? ( $total - $discount ) / $total : 1; // A tax inside the prices gets smaller with the total, one on top of them stays.
		$one  = (object) array( 'label' => WC()->countries->tax_or_vat(), 'amount' => $cart->get_total_tax() ); // As on the order, get_taxes_total() can be a cent off.
		foreach ( 'itemized' === get_option( 'woocommerce_tax_total_display' ) ? $cart->get_tax_totals() : array( $one ) as $tax ) {
			/* translators: %s: name of a tax that the prices already include */
			$taxes[] = array( $with_tax ? sprintf( __( 'Includes %s', 'cart-quote' ), $tax->label ) : $tax->label, wc_price( $tax->amount * $left ) );
		}
	}
	$rows = $with_tax ? array_merge( $rows, $off, $taxes ) : array_merge( $rows, $taxes, $off );

	$shop    = WC()->countries;
	$address = array( 'address_1' => $shop->get_base_address(), 'address_2' => $shop->get_base_address_2(), 'city' => $shop->get_base_city(), 'state' => $shop->get_base_state(), 'postcode' => $shop->get_base_postcode(), 'country' => $shop->get_base_country() );
	$days    = absint( cartquote_option( 'days' ) );
	return array(
		'number'    => __( 'Draft', 'cart-quote' ),
		'date'      => time(),
		'until'     => $days ? current_datetime()->modify( "+$days days" )->getTimestamp() : 0,
		'shop'      => cartquote_text( get_bloginfo( 'name' ) ),
		'address'   => trim( cartquote_text( $shop->get_formatted_address( $address, "\n" ) ) . "\n" . cartquote_option( 'address' ) ),
		'terms'     => cartquote_option( 'terms' ),
		'name'      => $text( 'name', 100 ),
		'company'   => $text( 'company', 100 ),
		'reference' => $text( 'reference', 100 ),
		'note'      => $staff ? $text( 'note', 1000 ) : '',
		'hide'      => ! empty( $typed['hide'] ),
		'group'     => 'yes' === cartquote_option( 'group' ),
		'sign'      => 'yes' === cartquote_option( 'sign' ),
		'items'     => $items,
		'unshipped' => $cart->needs_shipping() && ! $ways, // No rate yet: the total is without shipping.
		'rows'      => array_map( function ( $row ) { return array_map( 'cartquote_text', $row ); }, $rows ),
		'total'     => cartquote_text( wc_price( $total - $discount ) ),
		'maker'     => is_user_logged_in() ? wp_get_current_user()->display_name : __( 'Visitor', 'cart-quote' ),
	);
}

/**
 * Takes the next number. The UPDATE only finds the row while it still holds the value that was just read,
 * so when two people save at the same moment one of them changes nothing here and tries again.
 */
function cartquote_number() {
	global $wpdb;
	cartquote_add_counter();
	for ( $try = 0; $try < 1000; $try++ ) {
		$next = $wpdb->get_var( "SELECT option_value FROM $wpdb->options WHERE option_name = 'cartquote_next'" );
		$mine = max( 1, (int) $next );
		if ( $wpdb->update( $wpdb->options, array( 'option_value' => $mine + 1 ), array( 'option_name' => 'cartquote_next', 'option_value' => $next ) ) ) {
			wp_cache_delete( 'cartquote_next', 'options' );
			$number = cartquote_option( 'prefix' ) . $mine;
			if ( ! get_posts( array( 'post_type' => 'cartquote', 'title' => $number, 'post_status' => get_post_stati(), 'fields' => 'ids' ) ) ) {
				return $number;
			}
		}
	}
	return '';
}

/** Stores the quote under a new number and gives it back, or null if that fails. */
function cartquote_store( $quote ) {
	$quote['number'] = cartquote_number();
	$post = array(
		'post_type'    => 'cartquote',
		'post_status'  => 'private',
		'post_title'   => $quote['number'],
		'post_excerpt' => cartquote_customer( $quote ), // The search box of the list looks here.
		'meta_input'   => array( '_cartquote' => $quote ),
	);
	return $quote['number'] && wp_insert_post( wp_slash( $post ) ) ? $quote : null;
}

/** "Rosa Kim, Acme Ltd". */
function cartquote_customer( $quote ) {
	return implode( ', ', array_filter( array( $quote['name'], $quote['company'] ) ) );
}

/** The list under WooCommerce > Quotes. The quotes can be opened, printed and deleted there, but not changed. */
function cartquote_register_list() {
	$caps = array( 'edit_post', 'read_post', 'delete_post', 'edit_posts', 'edit_others_posts', 'delete_posts', 'publish_posts', 'read_private_posts' );
	register_post_type( 'cartquote', array(
		'labels'       => array( 'name' => __( 'Quotes', 'cart-quote' ), 'search_items' => __( 'Search quotes', 'cart-quote' ), 'not_found' => __( 'No quotes yet.', 'cart-quote' ) ),
		'public'       => false,
		'show_ui'      => true,
		'show_in_menu' => 'woocommerce',
		'supports'     => false,
		'rewrite'      => false,
		'capabilities' => array_fill_keys( $caps, 'manage_woocommerce' ) + array( 'create_posts' => 'do_not_allow' ),
	) );
	add_filter( 'manage_cartquote_posts_columns', function ( $columns ) {
		return array( 'cb' => $columns['cb'], 'title' => __( 'Number', 'cart-quote' ), 'cartquote_customer' => __( 'Customer', 'cart-quote' ), 'cartquote_total' => __( 'Total', 'cart-quote' ), 'cartquote_maker' => __( 'Made by', 'cart-quote' ), 'date' => __( 'Date', 'cart-quote' ) );
	} );
	add_action( 'manage_cartquote_posts_custom_column', function ( $column, $id ) {
		$quote = get_post_meta( $id, '_cartquote', true );
		if ( is_array( $quote ) ) {
			echo esc_html( 'cartquote_customer' === $column ? cartquote_customer( $quote ) : $quote[ substr( $column, 10 ) ] );
		}
	}, 10, 2 );
	add_filter( 'get_edit_post_link', function ( $link, $id ) { // A click on the number opens the paper.
		return 'cartquote' === get_post_type( $id ) ? home_url( '/?cart-quote=' . $id ) : $link;
	}, 10, 2 );
	$no_edit = array( 'edit' => 1, 'inline hide-if-no-js' => 1 );
	add_filter( 'bulk_actions-edit-cartquote', function ( $actions ) use ( $no_edit ) { return array_diff_key( $actions, $no_edit ); } );
	add_filter( 'post_row_actions', function ( $actions, $post ) use ( $no_edit ) {
		return 'cartquote' === $post->post_type ? array_diff_key( $actions, $no_edit ) : $actions;
	}, 10, 2 );
	$no_label = function ( $label, $post ) { // No "Private" after the number and no "Last Modified" above the date.
		return 'cartquote' === $post->post_type ? array() : $label;
	};
	add_filter( 'display_post_states', $no_label, 10, 2 );
	add_filter( 'post_date_column_status', $no_label, 10, 2 );
}

/** Prints the paper. Its texts and amounts all come from the stored array, so a quote stays as it was made. */
function cartquote_paper( $quote ) {
	$logo = wp_get_attachment_image( (int) get_theme_mod( 'custom_logo' ), 'large', false, array( 'class' => 'cartquote-logo', 'loading' => 'eager', 'alt' => $quote['shop'] ) );
	$day  = function ( $time ) {
		return esc_html( wp_date( wc_date_format(), $time ) );
	};
	$groups = array(); // In the order in which the categories first appear in the cart.
	foreach ( $quote['items'] as $item ) {
		$groups[ $quote['group'] ? $item['category'] : '' ][] = $item;
	}
	// phpcs:disable WordPress.Security.EscapeOutput.OutputNotEscaped -- $day() escapes. An element with data-cartquote is filled by the script while somebody types and hidden by the CSS while it is empty.
	?>
<header>
	<div>
		<?php echo $logo ? wp_kses_post( $logo ) : '<p class="cartquote-shop">' . esc_html( $quote['shop'] ) . '</p>'; ?>
		<p class="cartquote-lines"><?php echo esc_html( $quote['address'] ); ?></p>
	</div>
	<div>
		<h1><?php esc_html_e( 'Quote', 'cart-quote' ); ?></h1>
		<dl>
			<dt><?php esc_html_e( 'Number', 'cart-quote' ); ?></dt><dd class="cartquote-number"><?php echo esc_html( $quote['number'] ); ?></dd>
			<dt><?php esc_html_e( 'Date', 'cart-quote' ); ?></dt><dd><?php echo $day( $quote['date'] ); ?></dd>
			<dt><?php esc_html_e( 'Valid until', 'cart-quote' ); ?></dt><dd><?php echo $quote['until'] ? $day( $quote['until'] ) : ''; ?></dd>
			<dt><?php esc_html_e( 'Reference', 'cart-quote' ); ?></dt><dd data-cartquote="reference"><?php echo esc_html( $quote['reference'] ); ?></dd>
		</dl>
	</div>
</header>
<section>
	<h2><?php esc_html_e( 'Prepared for', 'cart-quote' ); ?></h2>
	<p data-cartquote="name"><?php echo esc_html( $quote['name'] ); ?></p>
	<p data-cartquote="company"><?php echo esc_html( $quote['company'] ); ?></p>
</section>
<table class="cartquote-items">
	<thead><tr><th scope="col"><?php esc_html_e( 'Item', 'cart-quote' ); ?></th><th scope="col"><?php esc_html_e( 'Quantity', 'cart-quote' ); ?></th><th scope="col" class="cartquote-money"><?php esc_html_e( 'Price', 'cart-quote' ); ?></th><th scope="col" class="cartquote-money"><?php esc_html_e( 'Total', 'cart-quote' ); ?></th></tr></thead>
	<?php foreach ( $groups as $category => $items ) : ?>
	<tbody>
		<?php if ( $quote['group'] ) : ?>
		<tr><th colspan="4" scope="rowgroup"><?php echo esc_html( $category ?: __( 'Other items', 'cart-quote' ) ); ?></th></tr>
		<?php endif; ?>
		<?php foreach ( $items as $item ) : ?>
		<tr><td><b><?php echo esc_html( $item['name'] ); ?></b><small class="cartquote-lines"><?php echo esc_html( $item['details'] ); ?></small></td><td><?php echo esc_html( $item['quantity'] ); ?></td><td class="cartquote-money"><?php echo esc_html( $item['price'] ); ?></td><td class="cartquote-money"><?php echo esc_html( $item['total'] ); ?></td></tr>
		<?php endforeach; ?>
	</tbody>
	<?php endforeach; ?>
</table>
<table class="cartquote-sums">
	<?php foreach ( $quote['rows'] as $row ) : ?>
	<tr class="cartquote-money"><th scope="row"><?php echo esc_html( $row[0] ); ?></th><td><?php echo esc_html( $row[1] ); ?></td></tr>
	<?php endforeach; ?>
	<?php if ( ! empty( $quote['unshipped'] ) ) : // Also there when the line prices are hidden. ?>
	<tr><th scope="row"><?php esc_html_e( 'Shipping', 'cart-quote' ); ?></th><td><?php esc_html_e( 'Not included', 'cart-quote' ); ?></td></tr>
	<?php endif; ?>
	<tr class="cartquote-total"><th scope="row"><?php esc_html_e( 'Total', 'cart-quote' ); ?></th><td><?php echo esc_html( $quote['total'] ); ?></td></tr>
</table>
<section><h2><?php esc_html_e( 'Note', 'cart-quote' ); ?></h2><p class="cartquote-lines" data-cartquote="note"><?php echo esc_html( $quote['note'] ); ?></p></section>
<section><h2><?php esc_html_e( 'Terms', 'cart-quote' ); ?></h2><p class="cartquote-lines"><?php echo esc_html( $quote['terms'] ); ?></p></section>
	<?php if ( $quote['sign'] ) : ?>
<section class="cartquote-sign"><h2><?php esc_html_e( 'Accepted by', 'cart-quote' ); ?></h2><p><?php esc_html_e( 'Name', 'cart-quote' ); ?></p><p><?php esc_html_e( 'Date', 'cart-quote' ); ?></p><p><?php esc_html_e( 'Signature', 'cart-quote' ); ?></p></section>
	<?php endif; ?>
	<?php
	// phpcs:enable
}

/** Prints a whole HTML page without the theme: the bar, which is never printed, and the paper. */
function cartquote_page( $quote, $stored = false ) {
	$color = sanitize_hex_color( cartquote_option( 'color' ) ) ?: CARTQUOTE_DEFAULTS['color'];
	?>
<!DOCTYPE html>
<html <?php language_attributes(); ?>>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title><?php echo esc_html( cartquote_title( $quote ) ); ?></title>
<style>
:root{--cartquote:<?php echo esc_html( $color ); ?>;--cartquote-on:<?php echo esc_html( wc_light_or_dark( $color, '#000', '#fff' ) ); ?>;--cartquote-grey:#55605c}
*{box-sizing:border-box}
body{margin:0;background:#e6eae8;color:#1b2220;font:14px/1.5 -apple-system,"Segoe UI",Roboto,Arial,sans-serif}
h1,h2,p,dl,dd{margin:0}
.cartquote-bar{padding:18px max(16px,50% - 105mm);background:#fff;border-bottom:1px solid #c9d1ce}
.cartquote-fields{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px 14px;margin-bottom:16px}
.cartquote-fields label{font-weight:600}
.cartquote-fields label:has(textarea){grid-column:2/-1}
.cartquote-fields :is(input,textarea){display:block;width:100%;min-height:42px;margin-top:4px;padding:8px 10px;border:1px solid #808b87;border-radius:4px;background:#fff;color:inherit;font:inherit;font-size:16px;font-weight:400}
.cartquote-fields textarea{field-sizing:content;resize:vertical}
.cartquote-fields label:has([type=checkbox]){display:flex;align-items:center;gap:9px;align-self:end;min-height:42px}
.cartquote-fields [type=checkbox]{flex:none;width:20px;min-height:20px;margin:0;accent-color:var(--cartquote)}
.cartquote-actions{display:flex;flex-wrap:wrap;align-items:center;gap:10px 18px;font-size:16px}
.cartquote-actions button{padding:10px 22px;border:0;border-radius:4px;background:var(--cartquote);color:var(--cartquote-on);font:inherit;font-weight:600;cursor:pointer}
.cartquote-actions a{color:inherit}
.cartquote-actions span{color:var(--cartquote-grey);font-size:14px}
.cartquote-paper{max-width:210mm;min-height:297mm;margin:24px auto;padding:15mm;background:#fff;box-shadow:0 1px 6px rgba(0,0,0,.2);overflow-wrap:anywhere}
.cartquote-paper header{display:flex;justify-content:space-between;gap:32px;padding-bottom:20px;border-bottom:3px solid var(--cartquote)}
.cartquote-paper h1{font-size:30px;font-weight:600;line-height:1}
.cartquote-paper :is(h2,dt),.cartquote-items :is(th,small){color:var(--cartquote-grey);font-size:12.5px;font-weight:400}
.cartquote-paper dl{display:grid;grid-template-columns:auto 1fr;gap:3px 16px;align-items:baseline;margin-top:12px}
.cartquote-paper dt{white-space:nowrap}
.cartquote-paper section{margin-top:24px}
.cartquote-logo{display:block;width:auto;height:auto;max-width:220px;max-height:80px;margin-bottom:8px}
.cartquote-shop{margin-bottom:6px;font-size:22px;font-weight:700;line-height:1.25}
.cartquote-lines{white-space:pre-line}
.cartquote-paper table{width:100%;margin-top:28px;border-collapse:collapse;font-variant-numeric:tabular-nums}
.cartquote-paper :is(th,td){padding-block:9px;padding-inline:24px 0;border-bottom:1px solid #d5dcd9;text-align:end;vertical-align:top;white-space:nowrap}
.cartquote-paper :is(th,td):first-child{width:100%;padding-inline-start:0;text-align:start;white-space:normal}
.cartquote-items thead th{border-bottom:2px solid var(--cartquote)}
.cartquote-paper .cartquote-items tbody th{width:auto;padding-top:18px;font-weight:600}
.cartquote-items b{font-weight:600}
.cartquote-items small{display:block}
.cartquote-paper .cartquote-sums{width:50%;margin:10px 0 0 auto}
.cartquote-sums th{font-weight:400}
.cartquote-sums .cartquote-total :is(th,td){border-top:2px solid var(--cartquote);border-bottom:0;font-size:18px;font-weight:700}
.cartquote-no-prices .cartquote-sums :is(th,td){border:0}
.cartquote-no-prices .cartquote-money,.cartquote-paper :is(p,dd,small):empty{display:none}
.cartquote-paper section:not(:has(p:not(:empty))),.cartquote-paper dt:has(+dd:empty){display:none}
.cartquote-sign{display:grid;grid-template-columns:3fr 2fr 3fr;gap:0 24px}
.cartquote-sign h2{grid-column:1/-1}
.cartquote-sign p{margin-top:52px;padding-top:4px;border-top:1px solid;font-size:12.5px}
/* The boxes in the margins keep the browser's own lines (date, title, web address) off the paper. */
@page{margin:15mm;@top-left{content:""}@bottom-right{content:counter(page) " / " counter(pages);font:12.5px "Segoe UI",Roboto,Arial,sans-serif;color:#55605c}}
@media print{
	body{background:none}
	.cartquote-bar{display:none}
	.cartquote-paper{max-width:none;min-height:0;margin:0;padding:0;box-shadow:none}
	.cartquote-paper :is(tr,section,.cartquote-sums){break-inside:avoid}
	.cartquote-items tbody tr:has(th){break-after:avoid}
	.cartquote-sign{break-before:avoid} /* Never alone on a page. */
}
@media screen and (max-width:640px){ /* Each item: its name, then quantity x price and the total. */
	.cartquote-paper{min-height:0;margin:0;padding:24px 16px;box-shadow:none}
	.cartquote-paper header{flex-direction:column;gap:20px}
	.cartquote-paper .cartquote-sums{width:100%}
	.cartquote-items thead{position:absolute;clip-path:inset(50%)}
	.cartquote-items tr{display:flex;flex-wrap:wrap;gap:2px 5px;padding:10px 0;border-bottom:1px solid #d5dcd9}
	.cartquote-paper .cartquote-items :is(td,tbody th){padding:0;border:0}
	.cartquote-paper .cartquote-items tbody th{padding-top:14px}
	.cartquote-items td:nth-child(2)::after{content:" ×"}
	.cartquote-items td:last-child{margin-inline-start:auto;font-weight:600}
	.cartquote-no-prices .cartquote-items td:nth-child(2)::before{content:"× "}
	.cartquote-no-prices .cartquote-items td:nth-child(2)::after{content:none}
	.cartquote-sign{grid-template-columns:1fr}
}
</style>
</head>
<body>
	<?php if ( $stored ) : ?>
<div class="cartquote-bar cartquote-actions"><button type="button" onclick="print()"><?php esc_html_e( 'Save as PDF', 'cart-quote' ); ?></button> <a href="<?php echo esc_url( admin_url( 'edit.php?post_type=cartquote' ) ); ?>"><?php esc_html_e( 'Back to quotes', 'cart-quote' ); ?></a></div>
	<?php else : ?>
<form class="cartquote-bar" autocomplete="off" data-number="<?php echo esc_attr( $quote['number'] ); ?>" data-title="<?php echo esc_attr( cartquote_title( $quote ) ); ?>" data-saving="<?php esc_attr_e( 'Saving…', 'cart-quote' ); ?>" data-failed="<?php esc_attr_e( 'The quote is not saved yet. Your text is still here, so please try again in a moment.', 'cart-quote' ); ?>">
	<?php wp_nonce_field( 'woocommerce-cartquote', 'cartquote_nonce', false ); ?>
	<div class="cartquote-fields">
		<label><?php esc_html_e( 'Customer name', 'cart-quote' ); ?><input name="cartquote[name]" maxlength="100"></label>
		<label><?php esc_html_e( 'Company', 'cart-quote' ); ?><input name="cartquote[company]" maxlength="100"></label>
		<label><?php esc_html_e( 'Reference', 'cart-quote' ); ?><input name="cartquote[reference]" maxlength="100"></label>
		<label><input name="cartquote[hide]" type="checkbox" value="1"><?php esc_html_e( 'Hide line prices', 'cart-quote' ); ?></label>
		<?php if ( current_user_can( 'manage_woocommerce' ) ) : ?>
		<label><?php echo esc_html( sprintf( /* translators: %s: currency symbol */ __( 'Discount (%s)', 'cart-quote' ), html_entity_decode( get_woocommerce_currency_symbol() ) ) ); ?><input name="cartquote[discount]" type="number" min="0" step="any"></label>
		<label><?php esc_html_e( 'Note', 'cart-quote' ); ?><textarea name="cartquote[note]" rows="1" maxlength="1000"></textarea></label>
		<?php endif; ?>
	</div>
	<div class="cartquote-actions"><button type="button"><?php esc_html_e( 'Save as PDF', 'cart-quote' ); ?></button> <a href="<?php echo esc_url( wc_get_cart_url() ); ?>"><?php esc_html_e( 'Back to cart', 'cart-quote' ); ?></a> <span role="status"><?php esc_html_e( 'The print window opens. Choose "Save as PDF" there.', 'cart-quote' ); ?></span></div>
</form>
	<?php endif; ?>
<main class="cartquote-paper<?php echo $quote['hide'] ? ' cartquote-no-prices' : ''; ?>">
	<?php cartquote_paper( $quote ); ?>
</main>
	<?php if ( ! $stored ) : ?>
<script>
( () => {
	const bar = document.querySelector( '.cartquote-bar' ), fields = bar.querySelector( '.cartquote-fields' ), paper = document.querySelector( '.cartquote-paper' );
	const say = bar.querySelector( '[role=status]' ), hint = say.textContent;
	const field = name => bar.elements[ 'cartquote[' + name + ']' ];
	const typed = () => new URLSearchParams( new FormData( bar ) ).toString();
	let saved = {}, turn = 0, timer;

	// Puts what is typed into the paper. A saved quote shows as it was stored; after any change it is a draft again.
	const show = () => {
		const now = saved.typed === typed() ? saved : bar.dataset;
		if ( now.html ) paper.innerHTML = now.html;
		paper.querySelectorAll( '[data-cartquote]' ).forEach( el => { el.textContent = field( el.dataset.cartquote )?.value.trim() ?? ''; } );
		paper.querySelector( '.cartquote-number' ).textContent = now.number;
		paper.classList.toggle( 'cartquote-no-prices', field( 'hide' ).checked );
		document.title = now.title;
	};

	// The server works out the amounts and sends the paper back: only to look at, or stored under a number.
	const ask = async save => {
		const mine = ++turn, sent = typed(), body = new FormData( bar );
		clearTimeout( timer );
		if ( save ) body.append( 'cartquote_save', 1 );
		try {
			const { success, data } = await ( await fetch( location.href, { method: 'POST', body } ) ).json();
			if ( ! success ) throw data;
			if ( mine !== turn ) return; // A newer answer is on its way.
			paper.innerHTML = data.html;
			if ( save ) saved = { ...data, typed: sent };
			show();
			say.textContent = hint;
			return true;
		} catch ( error ) {
			say.textContent = typeof error === 'string' ? error : bar.dataset.failed;
		}
	};

	bar.addEventListener( 'input', event => {
		show();
		if ( event.target !== field( 'discount' ) ) return;
		clearTimeout( timer );
		timer = setTimeout( ask, 250 );
	} );
	bar.querySelector( 'button' ).addEventListener( 'click', async () => {
		if ( fields.inert ) return;
		if ( saved.typed !== typed() ) {
			say.textContent = bar.dataset.saving;
			fields.inert = true; // No typing while it is being saved.
			const done = await ask( true );
			fields.inert = false;
			if ( ! done ) return;
		}
		await Promise.all( [ ...paper.querySelectorAll( 'img' ) ].map( img => img.decode().catch( () => {} ) ) );
		print();
	} );
} )();
</script>
	<?php endif; ?>
</body>
</html>
	<?php
	exit;
}
