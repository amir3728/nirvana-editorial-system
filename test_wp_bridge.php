<?php
define('ABSPATH','/tmp/'); define('ARRAY_A','ARRAY_A');
class WP_Error {public $code; public $message; public $data; function __construct($c,$m,$d){$this->code=$c;$this->message=$m;$this->data=$d;}}
class WP_REST_Response {public $data; public $status; function __construct($d,$s){$this->data=$d;$this->status=$s;} function header($a,$b){}}
class Req {private $p;private $body;private $headers; function __construct($p=[],$b='',$h=[]){$this->p=$p;$this->body=$b;$this->headers=$h;} function get_param($k){return $this->p[$k]??null;} function get_body(){return $this->body;} function get_header($k){return $this->headers[$k]??null;}}
class DB {public $options='wp_options'; function esc_like($x){return $x;} function prepare($q,...$p){return [$q,$p];} function query($q){global $opts; [$sql,$args]=$q; [$to,$key,$from]=$args; if(isset($opts[$key]) && $opts[$key]===$from){$opts[$key]=$to;return 1;}return 0;} function get_results($q,$a){global $opts; $r=[];foreach($opts as $k=>$v) if(str_starts_with($k,NEB_PREFIX))$r[]=['option_name'=>$k,'option_value'=>$v];usort($r,fn($a,$b)=>strcmp($a['option_name'],$b['option_name']));return array_slice($r,0,100);}}
$wpdb=new DB; $opts=[]; $remote=[]; $uid=42; $fail=false; $admin=true; $failgithub=false;
function wp_cache_delete(...$a){} function add_action(...$a){} function register_rest_route(...$a){} function is_user_logged_in(){return true;} function current_user_can($s){global $admin;return $s==='manage_options' ? $admin : true;} function get_current_user_id(){global $uid;return $uid;}
function get_option($k,$d=false){global $opts;return $opts[$k]??$d;} function add_option($k,$v,$x='',$autoload=false){global $opts,$fail;if($fail || isset($opts[$k]))return false;$opts[$k]=$v;return true;} function delete_option($k){global $opts;unset($opts[$k]);return true;} function update_option($k,$v,$autoload=false){global $opts;$opts[$k]=$v;return true;}
function wp_json_encode($a){return json_encode($a);} function is_wp_error($x){return $x instanceof WP_Error;} function wp_remote_post($url,$args){global $remote,$failgithub;$remote[]=[$url,$args];return ['body'=>'{"ok":true}','code'=>str_starts_with($url,'https://api.github.com/') ? ($failgithub ? 503 : 204) : 200];} function wp_remote_retrieve_body($r){return $r['body'];} function wp_remote_retrieve_response_code($r){return $r['code'];} function rest_url($p){return 'https://site.example/wp-json/'.$p;}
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
$bad=$u;$bad['update_id']=17;$bad['callback_query']['data']='p:124:0123456789abcdef';$fail=true;$r=neb_webhook(new Req([],json_encode($bad),['x-telegram-bot-api-secret-token'=>$sec]));$fail=false;check($r instanceof WP_Error && $r->data['status']===503 && count($remote)===2,'failed write never acknowledged');
$receipt=json_decode($remote[1][1]['body'],true); check(($receipt['reply_markup']['inline_keyboard'][0][0]['callback_data']??'')==='c:123:0123456789abcdef:15','cancel button attached');
$cancel=['update_id'=>18,'callback_query'=>['id'=>'cancel','from'=>['id'=>123],'message'=>['chat'=>['id'=>123,'type'=>'private']],'data'=>'c:123:0123456789abcdef:15']];
neb_webhook(new Req([],json_encode($cancel),['x-telegram-bot-api-secret-token'=>$sec]));
check(!neb_claim(new Req(['update_id'=>15,'data'=>'p:123:0123456789abcdef']))->data['claimed'],'cancel beats claim');
neb_ack(new Req(['update_id'=>15]));neb_webhook(new Req([],$body,['x-telegram-bot-api-secret-token'=>$sec]));
check(get_option(neb_decision_key('p:123:0123456789abcdef'))==='cancelled|15' && count(neb_queue(new Req())->data)===0,'cancelled retry cannot revive');
check(neb_ack(new Req(['update_id'=>15]))->data['ok'] && count(neb_queue(new Req())->data)===0,'ack deletes');
$u['update_id']=19;neb_webhook(new Req([],json_encode($u),['x-telegram-bot-api-secret-token'=>$sec]));
check(neb_claim(new Req(['update_id'=>19,'data'=>'p:123:0123456789abcdef']))->data['claimed'],'new approval can claim');
$cancel['callback_query']['data']='c:123:0123456789abcdef:19';neb_webhook(new Req([],json_encode($cancel),['x-telegram-bot-api-secret-token'=>$sec]));
check(get_option(neb_decision_key('p:123:0123456789abcdef'))==='processing|19','too late cannot cancel');
check(neb_finish(new Req(['update_id'=>19,'data'=>'p:123:0123456789abcdef']))->data['ok'],'finish');
check(neb_activate_webhook(new Req())->data['ok'],'activation');
// A narrowly scoped token may be configured only through the admin-only route.
check(neb_dispatch_permission(),'admin can configure'); $admin=false;check(!neb_dispatch_permission(),'non-admin cannot configure');$admin=true;
check(neb_dispatch_setup(new Req(['token'=>'invalid'])) instanceof WP_Error,'invalid dispatch token');
$gh='github_pat_'.str_repeat('T',60); $setup=neb_dispatch_setup(new Req(['token'=>$gh]));
check($setup->data===['configured'=>true,'dispatch_accepted'=>true] && get_option(NEB_GITHUB_TOKEN)===$gh,'setup token without echo');
$before=count($remote); $msg=['update_id'=>20,'message'=>['from'=>['id'=>123],'chat'=>['id'=>123,'type'=>'private'],'text'=>'/status']];
neb_webhook(new Req([],json_encode($msg),['x-telegram-bot-api-secret-token'=>$sec]));
check(count($remote)===$before+1,'incoming message wakes GitHub');
[$url,$request]=$remote[count($remote)-1];
check($url==='https://api.github.com/repos/amir3728/nirvana-editorial-system/actions/workflows/editorial-pilot.yml/dispatches','fixed dispatch host');
check(json_decode($request['body'],true)===['ref'=>'main','inputs'=>['operation'=>'poll']] && $request['redirection']===0,'only poll is dispatched');
neb_webhook(new Req([],json_encode($msg),['x-telegram-bot-api-secret-token'=>$sec]));
check(count($remote)===$before+1,'replayed update does not dispatch again');
$failgithub=true; $msg['update_id']=21; $before=count($remote);
$r=neb_webhook(new Req([],json_encode($msg),['x-telegram-bot-api-secret-token'=>$sec]));
check($r->data['ok'] && count($remote)===$before+2,'failed wakeup retains queue and warns');
check(count(neb_queue(new Req())->data)>=2,'failed wakeup does not delete queue');
$warning=json_decode($remote[count($remote)-1][1]['body'],true);
check(!str_contains($warning['text'],$gh),'warning does not leak token');
echo "Bridge tests passed\n";
