#!/usr/bin/env python3
"""One-time setup and explicit activation of the WP-hosted private bot bridge."""
import secrets,sys
import editorial as e

def main():
    if sys.argv[1:]==['setup']:
        r=e.wp_bridge('/setup',{'bootstrap':e.required('NIRVANA_BRIDGE_BOOTSTRAP'), 'token':e.required('TELEGRAM_BOT_TOKEN'), 'chat':str(e.chat_id()), 'secret':secrets.token_urlsafe(48)},'POST')
        if not r.get('configured'): raise e.Stop('Bridge setup failed')
        if e.wp_bridge('/queue') != []: raise e.Stop('New bridge queue not empty')
        print('Bridge configured and authenticated queue reachable. Webhook not yet activated.')
    elif sys.argv[1:]==['activate']:
        r=e.wp_bridge('/activate',{},'POST')
        if not r.get('ok'): raise e.Stop('Bridge activation failed')
        info=e.telegram('getWebhookInfo',{})
        expected=e.SITE+'/wp-json/nirvana-bot/v1/telegram'
        if info.get('url')!=expected: raise e.Stop('Telegram did not report expected webhook')
        print('Telegram reports the expected WordPress webhook.')
        e.send('🤖 اتصال ربات به وردپرس فعال شد. دریافت فرمان تأیید فوری است؛ پردازش معمولاً حدود ۳۰ دقیقه طول می‌کشد و ممکن است به دلیل گیت‌هاب تأخیر داشته باشد. انتشار فقط با تأیید تو انجام می‌شود.',e.menu_keyboard())
    else: raise e.Stop('Expected setup or activate')
if __name__=='__main__':
    try: main()
    except Exception as ex:
        print('Bridge operation failed:',str(ex) if isinstance(ex,e.Stop) else type(ex).__name__,file=sys.stderr)
        sys.exit(1)
