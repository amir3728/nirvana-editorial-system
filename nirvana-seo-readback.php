<?php
/**
 * Plugin Name: Nirvana Editorial SEO Readback
 * Description: Read Rank Math title and description for the authenticated author's own draft posts.
 * Version: 0.1.0
 * Requires at least: 6.4
 * Requires PHP: 8.1
 */
if ( ! defined( 'ABSPATH' ) ) { exit; }

function nirvana_editorial_seo_allowed_post( $request ) {
    $id = (int) $request['id'];
    $post = get_post( $id );
    if ( ! is_user_logged_in() || ! $post || 'post' !== $post->post_type ||
         'draft' !== $post->post_status || (int) $post->post_author !== get_current_user_id() ||
         ! current_user_can( 'edit_post', $id ) ) {
        return new WP_Error( 'nirvana_not_available', 'Not available.', array( 'status' => 404 ) );
    }
    return true;
}

function nirvana_editorial_seo_readback( $request ) {
    $allowed = nirvana_editorial_seo_allowed_post( $request );
    if ( is_wp_error( $allowed ) ) { return $allowed; }
    if ( ! defined( 'RANK_MATH_VERSION' ) ) {
        return new WP_Error( 'nirvana_rankmath_inactive', 'SEO metadata unavailable.', array( 'status' => 409 ) );
    }
    $id = (int) $request['id'];
    $keys = array( 'title' => 'rank_math_title', 'description' => 'rank_math_description' );
    $values = array();
    foreach ( $keys as $name => $key ) {
        if ( ! metadata_exists( 'post', $id, $key ) ) {
            return new WP_Error( 'nirvana_seo_missing', 'SEO metadata unavailable.', array( 'status' => 409 ) );
        }
        $value = get_post_meta( $id, $key, true );
        if ( ! is_string( $value ) || '' === trim( $value ) ) {
            return new WP_Error( 'nirvana_seo_invalid', 'SEO metadata unavailable.', array( 'status' => 409 ) );
        }
        $values[ $name ] = $value;
    }
    $response = new WP_REST_Response( array( 'post_id' => $id, 'title' => $values['title'], 'description' => $values['description'] ), 200 );
    $response->header( 'Cache-Control', 'no-store, private' );
    $response->header( 'Vary', 'Authorization, Cookie' );
    return $response;
}

add_action( 'rest_api_init', function () {
    register_rest_route( 'nirvana-editorial/v1', '/seo/(?P<id>[1-9][0-9]*)', array(
        'methods' => WP_REST_Server::READABLE,
        'permission_callback' => 'nirvana_editorial_seo_allowed_post',
        'callback' => 'nirvana_editorial_seo_readback',
        'args' => array( 'id' => array( 'validate_callback' => function ( $value ) { return ctype_digit( (string) $value ) && (int) $value > 0; } ) ),
    ) );
} );
