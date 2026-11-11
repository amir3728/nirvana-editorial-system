"""One-time read-only check of the configured Telegram bot and destination."""
import json,re,sys
import editorial as e
try:
    bot=e.telegram('getMe',{})
    chat=e.telegram('getChat',{'chat_id':e.chat_id()})
    def safe(v):
        return re.sub(r'[\x00-\x1f\x7f]', '', str(v or ''))[:100]
    print('TELEGRAM DESTINATION:',json.dumps({'bot_username':safe(bot.get('username')),'chat_type':safe(chat.get('type')),'chat_username':safe(chat.get('username')),'chat_first_name':safe(chat.get('first_name')),'chat_title':safe(chat.get('title'))},ensure_ascii=False),flush=True)
except e.Stop as err:
    print('SAFE STOP:',str(err),file=sys.stderr);sys.exit(1)
