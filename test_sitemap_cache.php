<?php
namespace RankMath\Sitemap { class Cache { public static $calls=[]; public static function invalidate_storage($type){ self::$calls[]=$type; } } }
namespace {
define('ABSPATH','/tmp/');define('REST_REQUEST',true);
class WP_Post {public $post_type; public $post_status; function __construct($type,$status){$this->post_type=$type;$this->post_status=$status;}}
$hooks=[]; $activation=null;
function add_action($hook,$callback,$priority=10,$args=1){global $hooks;$hooks[$hook][]=[$callback,$priority,$args];}
function register_activation_hook($file,$callback){global $activation;$activation=$callback;}
function check($value,$name){if(!$value){fwrite(STDERR,"FAIL $name\n");exit(1);}}
require __DIR__.'/wp-sitemap-cache/nirvana-sitemap-cache.php';
check(count($hooks['rest_after_insert_post'])===1,'REST hook registered');
check(count($hooks['transition_post_status'])===1,'transition hook registered');
call_user_func($activation);
check(\RankMath\Sitemap\Cache::$calls===['post','1'],'activation only post and index');
\RankMath\Sitemap\Cache::$calls=[];
nirvana_sitemap_rest_post(new WP_Post('post','draft'),null,true);
nirvana_sitemap_rest_post(new WP_Post('page','publish'),null,true);
check(!\RankMath\Sitemap\Cache::$calls,'drafts and other types ignored');
nirvana_sitemap_rest_post(new WP_Post('post','publish'),null,false);
check(\RankMath\Sitemap\Cache::$calls===['post','1'],'published REST post invalidates');
nirvana_sitemap_unpublish('draft','publish',new WP_Post('post','draft'));
check(count($hooks['shutdown'])===1,'unpublish schedules after request');
call_user_func($hooks['shutdown'][0][0]);
check(\RankMath\Sitemap\Cache::$calls===['post','1','post','1'],'unpublish invalidates on shutdown');
echo "Sitemap cache tests passed\n";
}
