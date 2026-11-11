<?php
define('ABSPATH','/tmp/'); define('ARRAY_A','ARRAY_A');
class WP_Error {public $code; public $message; public $data; function __construct($c,$m,$d){$this->code=$c;$this->message=$m;$this->data=$d;}}
class WP_REST_Response {public $data; public $status; function __construct($d,$s){$this->data=$d;$this->status=$s;} function header($a,$b){}}
class Req {private $p;private $body;private $headers; function __construct($p=[],$b='',$h=[]){$this->p=$p;$this->body=$b;$this->headers=$h;} function get_param($k){return $this->p[$k]??null;} function get_body(){return $this->body;} function get_header($k){return $this->headers[$k]??null;}}
class DB {public $options='wp_options'; function esc_like($x){return $x;} function prepare($q,$p){return $q;} function get_results($q,$a){global $opts; $r=[];foreach($opts as $k=>$v) if(str_starts_with($k,NEB_PREFIX))$r[]=['option_name'=>$k,'option_value'=>$v];usort($r,fn($a,$b)=>strcmp($a['option_name'],$b['option_name']));return array_slice($r,0,100);}}
$wpdb=new DB; $opts=[]; $remote=[]; $uid=42; $fail=false;
function add_action(...$a){} function register_rest_route(...$a){} function is_user_logged_in(){return true;} function current_user_can($s){return true;} function get_current_user_id(){global $uid;return $uid;}
function get_option($k,$d=false){global $opts;return $opts[$k]??$d;} function add_option($k,$v,$x='',$autoload=false){global $opts,$fail;if($fail || isset($opts[$k]))return false;$opts[$k]=$v;return true;} function delete_option($k){global $opts;unset($opts[$k]);return true;}
function wp_json_encode($a){return json_encode($a);} function is_wp_error($x){return $x instanceof WP_Error;} function wp_remote_post($url,$args){global $remote;$remote[]=[$url,$args];return ['body'=>'{"ok":true}','code'=>200];} function wp_remote_retrieve_body($r){return $r['body'];} function wp_remote_retrieve_response_code($r){return $r['code'];} function rest_url($p){return 'https://site.example/wp-json/'.$p;}
// Replace only the bootstrap hash in a temporary lab copy; no real secret is needed.
$boot='lab-only-bootstrap';
$source=file_get_contents(__DIR__.'/wp-telegram-bridge/nirvana-telegram-bridge.php');
$source=preg_replace("/const NEB_BOOTSTRAP_HASH = '[0-9a-f]{64}';/", "const NEB_BOOTSTRAP_HASH = '".hash('sha256',$boot)."';", $source, 1, $replaced);
if ($replaced!==1) exit(1);
$tmp=tempnam(sys_get_temp_dir(),'neb');file_put_contents($tmp,$source);require $tmp;unlink($tmp);
function check($yes,$what){if(!$yes){fwrite(STDERR,"FAIL $what\n");exit(1);}}
$sec=str_repeat('s',40); $token='123456:'.str_repeat('a',35);
check(neb_setup(new Req(['bootstrap'=>'wrong'])) instanceof WP_Error,'wrong setup secret');
$r=neb_setup(new Req(['bootstrap'=>$boot,'token'=>$token,'chat'=>'123','secret'=>$sec]));check($r->data['configured'],'setup');
check(neb_setup(new Req(['bootstrap'=>$boot])) instanceof WP_Error,'setup cannot overwrite');
check(neb_queue_permission(),'editor can poll'); $uid=43;check(!neb_queue_permission(),'other user denied');$uid=42;
$u=['update_id'=>15,'callback_query'=>['id'=>'cb','from'=>['id'=>123],'message'=>['chat'=>['id'=>123,'type'=>'private']],'data'=>'p:123:0123456789abcdef']];$body=json_encode($u);
check(neb_webhook(new Req([],$body,['x-telegram-bot-api-secret-token'=>'wrong'])) instanceof WP_Error,'wrong webhook secret');check(!count($remote),'no messages on invalid secret');
$r=neb_webhook(new Req([],$body,['x-telegram-bot-api-secret-token'=>$sec]));check($r->data['ok'] && count($remote)===2 && count(neb_queue(new Req())->data)===1,'queue before receipt');
neb_webhook(new Req([],$body,['x-telegram-bot-api-secret-token'=>$sec]));check(count($remote)===2 && count(neb_queue(new Req())->data)===1,'deduplicate retry');
$bad=$u;$bad['update_id']=16;$bad['callback_query']['from']['id']=456;neb_webhook(new Req([],json_encode($bad),['x-telegram-bot-api-secret-token'=>$sec]));check(count(neb_queue(new Req())->data)===1,'reject unauthorized');
$bad=$u;$bad['update_id']=17;$fail=true;$r=neb_webhook(new Req([],json_encode($bad),['x-telegram-bot-api-secret-token'=>$sec]));$fail=false;check($r instanceof WP_Error && $r->data['status']===503 && count($remote)===2,'failed write never acknowledged');
check(neb_ack(new Req(['update_id'=>15]))->data['ok'] && count(neb_queue(new Req())->data)===0,'ack deletes');
check(neb_activate_webhook(new Req())->data['ok'],'activation');
echo "Bridge tests passed\n";
