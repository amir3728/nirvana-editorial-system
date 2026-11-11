/* Telegram receiver prototype; not deployed. Secrets must be provisioned as Worker secrets. */
function same(a,b) {
  if (typeof a !== 'string' || typeof b !== 'string' || !a || a.length !== b.length) return false;
  let n=0; for (let i=0;i<a.length;i++) n |= a.charCodeAt(i)^b.charCodeAt(i); return n===0;
}
const reply=(body,status=200)=>new Response(JSON.stringify(body),{status,headers:{'content-type':'application/json','cache-control':'no-store'}});
async function tg(env,method,payload) {
  const res=await fetch(`https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/${method}`,{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(payload)});
  if (!res.ok) throw new Error('Telegram failed');
}
export default {async fetch(request,env) {
 try {
  if (typeof env.POLL_SECRET!=='string' || env.POLL_SECRET.length<20 || typeof env.WEBHOOK_SECRET!=='string' || env.WEBHOOK_SECRET.length<20 || !/^[1-9][0-9]*$/.test(env.TELEGRAM_CHAT_ID||'') || !env.TELEGRAM_BOT_TOKEN || !env.QUEUE) return reply({ok:false},503);
  const u=new URL(request.url);
  if (u.pathname==='/telegram' && request.method==='POST') {
   if (!same(request.headers.get('x-telegram-bot-api-secret-token'),env.WEBHOOK_SECRET)) return reply({ok:false},403);
   const len=Number(request.headers.get('content-length')||0); if (len>16384) return reply({ok:false},413);
   const body=await request.text(); if (body.length>16384) return reply({ok:false},413);
   let upd; try {upd=JSON.parse(body)} catch {return reply({ok:false},400)}
   if (!Number.isSafeInteger(upd.update_id) || upd.update_id<0) return reply({ok:false},400);
   const cb=upd.callback_query, msg=cb?.message ?? upd.message, from=cb?.from ?? msg?.from, chat=msg?.chat;
   if (chat?.type!=='private' || String(chat.id)!==env.TELEGRAM_CHAT_ID || String(from?.id)!==env.TELEGRAM_CHAT_ID) return reply({ok:true});
   // One durable key per update: independent concurrent messages cannot overwrite each other.
   const key='u:'+String(upd.update_id).padStart(16,'0');
   if (!await env.QUEUE.get(key)) {
     await env.QUEUE.put(key,JSON.stringify(upd),{expirationTtl:604800});
     if (cb) {
      // ACK is advisory only after durable enqueue; processing may be delayed by Actions.
      try {await tg(env,'answerCallbackQuery',{callback_query_id:cb.id,text:'فرمان دریافت شد.'})} catch {}
      try {await tg(env,'sendMessage',{chat_id:chat.id,text:'✅ فرمان دریافت شد. پردازش معمولاً تا حدود ۳۰ دقیقه طول می‌کشد؛ ممکن است گیت‌هاب تأخیر داشته باشد. نتیجه جداگانه اعلام می‌شود.'})} catch {}
     }
   }
   return reply({ok:true});
  }
  if ((u.pathname==='/queue' || u.pathname==='/ack') && !same(request.headers.get('authorization'),'Bearer '+env.POLL_SECRET)) return reply({ok:false},403);
  if (u.pathname==='/queue' && request.method==='GET') {
    const list=await env.QUEUE.list({prefix:'u:',limit:100}); const updates=[];
    for(const {name} of list.keys) {const val=await env.QUEUE.get(name);if(val){try {updates.push(JSON.parse(val))} catch {}}}
    return reply({updates});
  }
  if (u.pathname==='/ack' && request.method==='POST') {
    let body; try {body=await request.json()} catch {return reply({ok:false},400)}
    if (!Number.isSafeInteger(body.update_id) || body.update_id<0) return reply({ok:false},400);
    await env.QUEUE.delete('u:'+String(body.update_id).padStart(16,'0')); return reply({ok:true});
  }
  return reply({ok:false},404);
 } catch {return reply({ok:false},503)}
}};
