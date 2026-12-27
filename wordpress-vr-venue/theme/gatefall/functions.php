<?php
/**
 * Gatefall: the facts of a game live in one place, and switching the theme on creates the pages.
 */
defined( 'ABSPATH' ) || exit;

add_action( 'after_setup_theme', function () {
	add_editor_style( 'style.css' );
	add_post_type_support( 'page', 'excerpt' ); // the one line under a game's name on the Games page
} );
add_action( 'wp_enqueue_scripts', function () {
	wp_enqueue_style( 'gatefall', get_stylesheet_uri(), array(), wp_get_theme()->get( 'Version' ) );
} );

// Players, minutes, age and difficulty are typed once on the game's page. The cards read the same fields.
add_action( 'init', function () {
	foreach ( array( 'game_kind' => 'Kind of game', 'game_players' => 'Players', 'game_minutes' => 'Minutes', 'game_age' => 'Age', 'game_level' => 'Difficulty' ) as $key => $label ) {
		register_post_meta( 'page', $key, array( 'label' => $label, 'type' => 'string', 'single' => true, 'show_in_rest' => true, 'default' => '', 'sanitize_callback' => 'sanitize_text_field' ) );
	}
} );

// "More games" on a game's page leaves that game out.
add_filter( 'query_loop_block_query_vars', function ( $query, $block ) {
	if ( is_page() && ! empty( $query['post_parent__in'] ) && in_array( wp_get_post_parent_id( get_queried_object_id() ), array_map( 'intval', $query['post_parent__in'] ), true ) ) {
		$query['post__not_in'] = array_merge( $query['post__not_in'] ?? array(), array( get_queried_object_id() ) );
	}
	return $query;
}, 10, 2 );

/** Creates the pages once. Pages that already exist are left alone. */
function gatefall_create_pages() {
	if ( get_option( 'gatefall_pages' ) ) {
		return;
	}
	require_once ABSPATH . 'wp-admin/includes/file.php';
	require_once ABSPATH . 'wp-admin/includes/media.php';
	require_once ABSPATH . 'wp-admin/includes/image.php';
	$dir  = get_theme_file_path();
	$map  = array( '{{home}}' => untrailingslashit( home_url() ) );
	$pics = array();
	foreach ( json_decode( file_get_contents( "$dir/pages/pictures.json" ), true ) as $name => $alt ) {
		$tmp = wp_tempnam( $name );
		copy( "$dir/assets/img/$name.webp", $tmp );
		$id = media_handle_sideload( array( 'name' => "$name.webp", 'tmp_name' => $tmp ), 0, null, array( 'post_title' => $alt ) );
		if ( is_wp_error( $id ) ) {
			continue;
		}
		update_post_meta( $id, '_wp_attachment_image_alt', $alt );
		$pics[ $name ]             = $id;
		$map[ "{{url:$name}}" ]    = wp_get_attachment_url( $id );
		$map[ "\"{{id:$name}}\"" ] = $id;
		$map[ "{{id:$name}}" ]     = $id;
	}
	kses_remove_filters(); // the content comes from this theme's own files
	$ids = array();
	foreach ( json_decode( file_get_contents( "$dir/pages/pages.json" ), true ) as $slug => $page ) {
		$parent = isset( $page['parent'] ) ? $ids[ $page['parent'] ] : 0;
		$old    = get_page_by_path( ( $parent ? $page['parent'] . '/' : '' ) . $slug );
		if ( $old && 'trash' !== $old->post_status ) {
			$ids[ $slug ] = $old->ID;
			continue;
		}
		$ids[ $slug ] = wp_insert_post( array(
			'post_type'   => 'page',
			'post_status' => 'publish',
			'post_title'  => $page['title'],
			'post_name'   => $slug,
			'post_excerpt' => $page['excerpt'] ?? '',
			'post_parent' => $parent,
			'menu_order'  => $page['order'],
			'meta_input'  => $page['facts'] ?? array(),
		) );
		if ( isset( $page['picture'], $pics[ $page['picture'] ] ) ) {
			set_post_thumbnail( $ids[ $slug ], $pics[ $page['picture'] ] );
		}
		$new[] = $slug;
	}
	$map['"{{games}}"'] = $ids['games'];
	foreach ( $new ?? array() as $slug ) {
		wp_update_post( array( 'ID' => $ids[ $slug ], 'post_content' => wp_slash( strtr( file_get_contents( "$dir/pages/$slug.html" ), $map ) ) ) );
	}
	kses_init();
	update_option( 'show_on_front', 'page' );
	update_option( 'page_on_front', $ids['home'] );
	if ( ! get_option( 'permalink_structure' ) ) {
		update_option( 'permalink_structure', '/%postname%/' );
	}
	flush_rewrite_rules();
	update_option( 'gatefall_pages', $ids );
}
add_action( 'after_switch_theme', 'gatefall_create_pages' );
