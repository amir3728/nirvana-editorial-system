<?php
/**
 * Plugin Name: Nirvana Editorial Sitemap Cache
 * Description: Invalidates Rank Math post sitemap caches for REST publication changes.
 * Version: 1.0.0
 */
if ( ! defined( 'ABSPATH' ) ) { exit; }

/** Only purge Rank Math's post sitemap and sitemap index, never the whole site. */
function nirvana_invalidate_post_sitemaps() {
    $cache = '\\RankMath\\Sitemap\\Cache';
    if ( ! class_exists( $cache ) || ! is_callable( array( $cache, 'invalidate_storage' ) ) ) {
        return;
    }
    try {
        call_user_func( array( $cache, 'invalidate_storage' ), 'post' );
        call_user_func( array( $cache, 'invalidate_storage' ), '1' );
    } catch ( Throwable $exception ) {
        error_log( 'Nirvana sitemap: Rank Math cache invalidation failed.' );
    }
}

/** REST post saves do not always run Rank Math's admin-only cache watcher. */
function nirvana_sitemap_rest_post( $post, $request, $creating ) {
    if ( $post instanceof WP_Post && 'post' === $post->post_type && 'publish' === $post->post_status ) {
        nirvana_invalidate_post_sitemaps();
    }
}
add_action( 'rest_after_insert_post', 'nirvana_sitemap_rest_post', 10, 3 );

/** Also invalidate on removal of a published post via REST. */
function nirvana_sitemap_unpublish( $new_status, $old_status, $post ) {
    if ( defined( 'REST_REQUEST' ) && REST_REQUEST && $post instanceof WP_Post &&
         'post' === $post->post_type && 'publish' === $old_status && 'publish' !== $new_status ) {
        add_action( 'shutdown', 'nirvana_invalidate_post_sitemaps' );
    }
}
add_action( 'transition_post_status', 'nirvana_sitemap_unpublish', 10, 3 );
register_activation_hook( __FILE__, 'nirvana_invalidate_post_sitemaps' );
