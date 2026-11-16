<?php
/**
 * Plugin Name: Nirvana Editorial Telegram Bridge
 * Description: Private, authenticated queue for editorial bot updates.
 * Version: 1.2.0
 */
if (!defined('ABSPATH')) { exit; }
const NEB_BOOTSTRAP_HASH = '74758a113187b80bae4df636eb28d076d1b4c55924643540aebddf9935fc2100';
const NEB_CONFIG = 'nirvana_editorial_bridge_config';
const NEB_PREFIX = 'nirvana_editorial_update_';
const NEB_DECISION_PREFIX = 'nirvana_editorial_decision_';
function neb_error($code, $message, $status) { return new WP_Error($code, $message, array('status' => $status)); }
function neb_admin_permission() { return is_user_logged_in() && current_user_can('edit_posts'); }
function neb_queue_permission() {
    $c = get_option(NEB_CONFIG);
    return is_array($c) && neb_admin_permission() && get_current_user_id() === (int)$c['user_id'];
}
function neb_response($v, $status = 200) {
    $r = new WP_REST_Response($v, $status);
    $r->header('Cache-Control', 'no-store, private');
    return $r;
}
function neb_setup($r) {
    if (get_option(NEB_CONFIG, false) !== false) return neb_error('already_configured', 'Already configured', 409);
    $bootstrap = $r->get_param('bootstrap');
    $token = $r->get_param('token'); $chat = $r->get_param('chat'); $secret = $r->get_param('secret');
    if (!is_string($bootstrap) || !hash_equals(NEB_BOOTSTRAP_HASH, hash('sha256', $bootstrap))) return neb_error('forbidden','Forbidden',403);
    if (!is_string($token) || !preg_match('/^[0-9]{5,20}:[A-Za-z0-9_-]{20,100}$/D', $token) || !is_string($chat) || !preg_match('/^[1-9][0-9]{0,19}$/D', $chat) || !is_string($secret) || !preg_match('/^[A-Za-z0-9_-]{32,128}$/D', $secret)) return neb_error('bad_request','Invalid configuration',400);
    $ok = add_option(NEB_CONFIG, array('user_id'=>get_current_user_id(), 'token'=>$token, 'chat'=>$chat, 'secret'=>$secret), '', false);
    if (!$ok) return neb_error('setup_failed','Configuration not saved',503);
    return neb_response(array('configured'=>true));
}
function neb_telegram($method, $payload, $c) {
    $response = wp_remote_post('https://api.telegram.org/bot'.$c['token'].'/'.$method, array('timeout'=>8,'redirection'=>0,'headers'=>array('Content-Type'=>'application/json'),'body'=>wp_json_encode($payload)));
    if (is_wp_error($response)) return false;
    $data=json_decode(wp_remote_retrieve_body($response), true);
    return wp_remote_retrieve_response_code($response)===200 && is_array($data) && !empty($data['ok']);
}
// Optional event-driven wakeup. The narrowly scoped token is stored as a
// non-autoloaded WordPress option and is never returned by an endpoint.
const NEB_GITHUB_TOKEN = 'nirvana_editorial_dispatch_token';
function neb_dispatch_permission() { return is_user_logged_in() && current_user_can('manage_options'); }
function neb_dispatch_setup($r) {
    $token=$r->get_param('token');
    if (!is_string($token) || !preg_match('/^github_pat_[A-Za-z0-9_]{40,200}$/D',$token))
        return neb_error('bad_request','Invalid token',400);
    if (get_option(NEB_GITHUB_TOKEN,false)===false) add_option(NEB_GITHUB_TOKEN,$token,'',false);
    else update_option(NEB_GITHUB_TOKEN,$token,false);
    $saved=get_option(NEB_GITHUB_TOKEN,false);
    if (!is_string($saved) || !hash_equals($saved,$token)) return neb_error('setup_failed','Configuration not saved',503);
    return neb_response(array('configured'=>true,'dispatch_accepted'=>neb_dispatch_wakeup()));
}
function neb_dispatch_wakeup() {
    $token=get_option(NEB_GITHUB_TOKEN,false);
    if (!is_string($token) || !preg_match('/^github_pat_[A-Za-z0-9_]{40,200}$/D',$token)) return false;
    $r=wp_remote_post('https://api.github.com/repos/amir3728/nirvana-editorial-system/actions/workflows/editorial-pilot.yml/dispatches', array(
        'timeout'=>5,'redirection'=>0,
        'headers'=>array('Accept'=>'application/vnd.github+json','Authorization'=>'Bearer '.$token,
                         'Content-Type'=>'application/json','X-GitHub-Api-Version'=>'2022-11-28','User-Agent'=>'Nirvana-Editorial-Bridge'),
        'body'=>wp_json_encode(array('ref'=>'main','inputs'=>array('operation'=>'poll')))));
    return !is_wp_error($r) && wp_remote_retrieve_response_code($r)===204;
}
function neb_decision_key($data) { return NEB_DECISION_PREFIX.hash('sha256',$data); }
// Atomic compare-and-swap: cancellation and processing cannot both win.
function neb_cas($key,$from,$to) {
    global $wpdb;
    $n=$wpdb->query($wpdb->prepare("UPDATE {$wpdb->options} SET option_value = %s WHERE option_name = %s AND option_value = %s",$to,$key,$from));
    wp_cache_delete($key,'options');
    return $n;
}
function neb_cancel($cb,$c,$pid,$sig,$id) {
    $data='p:'.$pid.':'.$sig; $key=neb_decision_key($data); $old='pending|'.$id;
    $n=neb_cas($key,$old,'cancelled|'.$id);
    if ($n===false) return neb_error('queue_unavailable','Cancellation unavailable',503);
    if ($n===1 || get_option($key)==='cancelled|'.$id) {
        neb_telegram('answerCallbackQuery',array('callback_query_id'=>$cb['id'],'text'=>'لغو شد.'),$c);
        neb_telegram('sendMessage',array('chat_id'=>$c['chat'],'text'=>'↩️ فرمان انتشار لغو شد و مقاله دوباره آماده بررسی است. برای تصمیم تازه از دکمه‌های زیر استفاده کن.',
          'reply_markup'=>array('inline_keyboard'=>array(array(array('text'=>'✅ تأیید و انتشار','callback_data'=>$data),array('text'=>'❌ رد','callback_data'=>'x:'.$pid.':'.$sig))))),$c);
    } else {
        neb_telegram('answerCallbackQuery',array('callback_query_id'=>$cb['id'],'text'=>'برای لغو این فرمان دیر شده است.'),$c);
        neb_telegram('sendMessage',array('chat_id'=>$c['chat'],'text'=>'⚠️ فرمان وارد مرحله پردازش شده یا نتیجه آن مشخص شده است؛ لغو آن ممکن نیست. منتظر پیام نتیجه بمان.'),$c);
    }
    return neb_response(array('ok'=>true));
}
function neb_claim($r) {
    $id=$r->get_param('update_id'); $data=$r->get_param('data');
    if (!is_int($id)||$id<0||!is_string($data)||!preg_match('/^p:[1-9][0-9]*:[0-9a-f]{16}$/D',$data)) return neb_error('bad_request','Invalid decision',400);
    $key=neb_decision_key($data); $n=neb_cas($key,'pending|'.$id,'processing|'.$id);
    if ($n===false) return neb_error('queue_unavailable','Claim failed',503);
    return neb_response(array('claimed'=>$n===1));
}
function neb_finish($r) {
    $id=$r->get_param('update_id'); $data=$r->get_param('data');
    if (!is_int($id)||$id<0||!is_string($data)||!preg_match('/^p:[1-9][0-9]*:[0-9a-f]{16}$/D',$data)) return neb_error('bad_request','Invalid decision',400);
    $n=neb_cas(neb_decision_key($data),'processing|'.$id,'done|'.$id);
    if ($n===false) return neb_error('queue_unavailable','Finish failed',503);
    return neb_response(array('ok'=>$n===1));
}
function neb_webhook($r) {
    $c=get_option(NEB_CONFIG); $header=$r->get_header('x-telegram-bot-api-secret-token');
    if (!is_array($c) || !is_string($header) || !hash_equals($c['secret'],$header)) return neb_error('forbidden','Forbidden',403);
    $body=$r->get_body(); if (strlen($body)>16384) return neb_error('too_large','Too large',413);
    $update=json_decode($body,true);
    if (!is_array($update) || !isset($update['update_id']) || !is_int($update['update_id']) || $update['update_id']<0) return neb_error('bad_request','Invalid update',400);
    $cb=$update['callback_query'] ?? null; $msg=$update['message'] ?? null;
    if (is_array($cb)) { $sender=$cb['from']['id'] ?? null; $chat=$cb['message']['chat'] ?? array(); }
    elseif (is_array($msg)) { $sender=$msg['from']['id'] ?? null; $chat=$msg['chat'] ?? array(); }
    else return neb_response(array('ok'=>true));
    if ((string)$sender !== $c['chat'] || (string)($chat['id'] ?? '') !== $c['chat'] || ($chat['type'] ?? '') !== 'private') return neb_response(array('ok'=>true));
    $data=is_array($cb) && is_string($cb['data'] ?? null) ? $cb['data'] : '';
    if (preg_match('/^c:([1-9][0-9]*):([0-9a-f]{16}):([0-9]{1,19})$/D',$data,$m)) return neb_cancel($cb,$c,$m[1],$m[2],$m[3]);
    $decision_key=null;
    if (preg_match('/^p:([1-9][0-9]*):([0-9a-f]{16})$/D',$data,$m)) {
        $decision_key=neb_decision_key($data); $id=(string)$update['update_id'];
        if (!add_option($decision_key,'pending|'.$id,'',false)) {
            $old=get_option($decision_key,false);
            if (!is_string($old)) return neb_error('queue_unavailable','Decision unavailable',503);
            if ($old==='cancelled|'.$id || $old==='done|'.$id || $old==='processing|'.$id) return neb_response(array('ok'=>true));
            if (is_string($old) && preg_match('/^(cancelled|done|failed)\|[0-9]+$/D',$old)) {
                $changed=neb_cas($decision_key,$old,'pending|'.$id);
                if ($changed!==1) return neb_error('queue_unavailable','Decision busy',503);
            } elseif (is_string($old) && preg_match('/^pending\|([0-9]+)$/D',$old,$d) && $d[1]!==$id) {
                if (get_option(NEB_PREFIX.sprintf('%020d',(int)$d[1]),false)===false) return neb_error('queue_unavailable','Decision being recorded',503);
                neb_telegram('answerCallbackQuery',array('callback_query_id'=>$cb['id'],'text'=>'این فرمان قبلاً دریافت شده است.'),$c);
                return neb_response(array('ok'=>true));
            } elseif ($old!=='pending|'.$id) {
                neb_telegram('answerCallbackQuery',array('callback_query_id'=>$cb['id'],'text'=>'این فرمان در حال پردازش است.'),$c);
                return neb_response(array('ok'=>true));
            }
        }
    }
    $name=NEB_PREFIX.sprintf('%020d',$update['update_id']);
    $stored=add_option($name, $body, '', false);
    if (!$stored) {
        $existing=get_option($name, false);
        if (!is_string($existing) || !hash_equals($existing,$body)) {
            if ($decision_key!==null) neb_cas($decision_key,'pending|'.$update['update_id'],'failed|'.$update['update_id']);
            return neb_error('queue_unavailable','Queue unavailable',503);
        }
        return neb_response(array('ok'=>true));
    }
    if (is_array($cb) && is_string($cb['id'] ?? null)) {
        neb_telegram('answerCallbackQuery',array('callback_query_id'=>$cb['id'],'text'=>'فرمان دریافت شد.'),$c);
        if (preg_match('/^p:([1-9][0-9]*):([0-9a-f]{16})$/D',$data,$m)) {
            neb_telegram('sendMessage',array('chat_id'=>$c['chat'],'text'=>'✅ فرمان دریافت شد. درخواست برای پردازش ثبت شد؛ زمان پردازش ممکن است به دلیل گیت‌هاب متفاوت باشد. تا قبل از شروع پردازش می‌توانی لغو کنی؛ نتیجه جداگانه اعلام می‌شود.',
             'reply_markup'=>array('inline_keyboard'=>array(array(array('text'=>'↩️ لغو فرمان انتشار','callback_data'=>'c:'.$m[1].':'.$m[2].':'.$update['update_id']))))),$c);
        } elseif (preg_match('/^x:[1-9][0-9]*:[0-9a-f]{16}$/D',$data)) {
            neb_telegram('sendMessage',array('chat_id'=>$c['chat'],'text'=>'✅ فرمان رد دریافت شد. نتیجه پس از پردازش اعلام می‌شود.'),$c);
        }
    }
    // The durable queue and GitHub schedule remain the fallback if dispatch fails.
    // Never include the token or HTTP response in logs or messages.
    if (get_option(NEB_GITHUB_TOKEN,false)!==false && !neb_dispatch_wakeup()) {
        neb_telegram('sendMessage',array('chat_id'=>$c['chat'],'text'=>'⚠️ اجرای فوری برقرار نشد؛ فرمان در صف مانده و با زمان‌بندی پشتیبان پردازش می‌شود.'),$c);
    }
    return neb_response(array('ok'=>true));
}
function neb_queue($r) {
    global $wpdb;
    $pattern=$wpdb->esc_like(NEB_PREFIX).'%';
    $rows=$wpdb->get_results($wpdb->prepare("SELECT option_name, option_value FROM {$wpdb->options} WHERE option_name LIKE %s ORDER BY option_name ASC LIMIT 100",$pattern), ARRAY_A);
    if (!is_array($rows)) return neb_error('queue_unavailable','Queue unavailable',503);
    $updates=array(); foreach ($rows as $row) { $u=json_decode($row['option_value'],true); if (is_array($u) && isset($u['update_id']) && is_int($u['update_id'])) $updates[]=$u; }
    return neb_response($updates);
}
function neb_ack($r) {
    $id=$r->get_param('update_id');
    if (!is_int($id) || $id<0) return neb_error('bad_request','Invalid update id',400);
    $key=NEB_PREFIX.sprintf('%020d',$id);
    if (get_option($key, false)!==false && !delete_option($key)) return neb_error('queue_unavailable','Cannot remove update',503);
    return neb_response(array('ok'=>true));
}
function neb_activate_webhook($r) {
    $c=get_option(NEB_CONFIG);
    $url=rest_url('nirvana-bot/v1/telegram');
    if (strpos($url,'https://')!==0) return neb_error('unsafe_url','HTTPS required',400);
    $ok=neb_telegram('setWebhook',array('url'=>$url,'secret_token'=>$c['secret'],'allowed_updates'=>array('message','callback_query')),$c);
    return $ok ? neb_response(array('ok'=>true)) : neb_error('telegram_error','Webhook activation failed',502);
}
add_action('rest_api_init',function() {
    register_rest_route('nirvana-bot/v1','/dispatch-setup',array('methods'=>'POST','permission_callback'=>'neb_dispatch_permission','callback'=>'neb_dispatch_setup'));
    register_rest_route('nirvana-bot/v1','/setup',array('methods'=>'POST','permission_callback'=>'neb_admin_permission','callback'=>'neb_setup'));
    register_rest_route('nirvana-bot/v1','/telegram',array('methods'=>'POST','permission_callback'=>'__return_true','callback'=>'neb_webhook'));
    register_rest_route('nirvana-bot/v1','/claim',array('methods'=>'POST','permission_callback'=>'neb_queue_permission','callback'=>'neb_claim'));
    register_rest_route('nirvana-bot/v1','/finish',array('methods'=>'POST','permission_callback'=>'neb_queue_permission','callback'=>'neb_finish'));
    register_rest_route('nirvana-bot/v1','/queue',array('methods'=>'GET','permission_callback'=>'neb_queue_permission','callback'=>'neb_queue'));
    register_rest_route('nirvana-bot/v1','/ack',array('methods'=>'POST','permission_callback'=>'neb_queue_permission','callback'=>'neb_ack'));
    register_rest_route('nirvana-bot/v1','/activate',array('methods'=>'POST','permission_callback'=>'neb_queue_permission','callback'=>'neb_activate_webhook'));
});
