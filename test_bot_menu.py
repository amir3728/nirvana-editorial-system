"""Offline tests for read-only Telegram editorial menu and access boundaries."""
import copy, unittest
from unittest.mock import patch
import editorial as e
from test_editorial import POST


def message(text, sender=55, chat=55, kind='private'):
    return {'text':text,'from':{'id':sender},'chat':{'id':chat,'type':kind}}


def menu_callback(action, sender=55, chat=55, kind='private'):
    return {'id':'cb','from':{'id':sender},'message':{'chat':{'id':chat,'type':kind}},'data':'menu:'+action}


class BotMenuTests(unittest.TestCase):
    def test_help_has_only_read_only_buttons(self):
        with patch.object(e,'chat_id',return_value=55),patch.object(e,'send') as send,patch.object(e,'wp') as wp:
            e.handle_bot_message(message('/start'),7)
            text,keyboard=send.call_args.args
            self.assertIn('/checklist',text)
            self.assertEqual({item['callback_data'] for row in keyboard for item in row},
                             {'menu:status','menu:drafts','menu:checklist','menu:help','menu:calendar'})
            wp.assert_not_called()

    def test_calendar_reports_proposed_schedule_and_no_publication(self):
        with patch.object(e,'send') as send,patch.object(e,'wp') as wp:
            e.menu_reply('calendar',7)
            text=send.call_args.args[0]
            self.assertIn('دوشنبه',text);self.assertIn('۰۹:۴۷',text)
            self.assertIn('هنوز فعال نشده',text);wp.assert_not_called()

    def test_untrusted_sender_chat_group_and_commands_ignored(self):
        with patch.object(e,'chat_id',return_value=55),patch.object(e,'send') as send,patch.object(e,'wp_list') as listing:
            for m in [message('/status',sender=1),message('/status',chat=1),message('/status',kind='group'),message('/status extra'),message('/publish'),message(None)]:
                e.handle_bot_message(m,7)
            for cb in [menu_callback('status',sender=1),menu_callback('status',chat=1),menu_callback('status',kind='group')]:
                e.callback(cb,7)
            send.assert_not_called(); listing.assert_not_called()

    def test_status_counts_only_owned_marked_drafts(self):
        held=copy.deepcopy(POST); held['title']['raw']=e.HOLD+'Needs work'
        rejected=copy.deepcopy(POST); rejected['title']['raw']=e.REJECTED+'No'
        other=copy.deepcopy(POST)
        outsider=copy.deepcopy(POST); outsider['author']=8
        unmarked=copy.deepcopy(POST); unmarked['content']['raw']='not ours'
        published=copy.deepcopy(POST); published['status']='publish'
        with patch.object(e,'chat_id',return_value=55),patch.object(e,'wp_list',return_value=[held,rejected,other,outsider,unmarked,published]) as listing,patch.object(e,'send') as send,patch.object(e,'wp') as wp:
            e.handle_bot_message(message('/status'),7)
            listing.assert_called_once_with('posts','draft',7)
            text=send.call_args.args[0]
            self.assertIn('منابع: 1',text); self.assertIn('پیش‌نویس‌ها: 1',text); self.assertIn('نگهداری‌شده: 1',text)
            self.assertIn('زمان‌بندی',text); wp.assert_not_called()

    def test_drafts_capped_and_only_fixed_site_urls(self):
        rows=[]
        for i in range(1,8):
            p=copy.deepcopy(POST);p['id']=i;p['title']['raw']='Title\nInjected '+str(i);p['link']='https://evil.example/'
            rows.append(p)
        invalid=copy.deepcopy(POST);invalid['id']='invalid';rows.insert(0,invalid)
        with patch.object(e,'wp_list',return_value=rows),patch.object(e,'send') as send,patch.object(e,'wp') as wp:
            e.menu_reply('drafts',7);text=send.call_args.args[0]
            self.assertEqual(text.count('wp-admin/post.php?post='),5)
            self.assertNotIn('evil.example',text);self.assertNotIn('Title\nInjected',text)
            self.assertNotIn('post=6&',text);wp.assert_not_called()

    def test_menu_callback_authorized_responds_and_acknowledges(self):
        with patch.object(e,'chat_id',return_value=55),patch.object(e,'send') as send,patch.object(e,'telegram') as tg,patch.object(e,'wp') as wp:
            e.callback(menu_callback('checklist'),7)
            self.assertIn('Rank Math',send.call_args.args[0]);self.assertIn('جذب آب',send.call_args.args[0])
            tg.assert_called_once_with('answerCallbackQuery',{'callback_query_id':'cb'});wp.assert_not_called()

    def test_unknown_and_malformed_callback_data_do_nothing(self):
        with patch.object(e,'chat_id',return_value=55),patch.object(e,'send') as send,patch.object(e,'wp') as wp,patch.object(e,'current_post') as post:
            for data in ('menu:publish',None,{'x':1}):
                cb=menu_callback('help');cb['data']=data;e.callback(cb,7)
            send.assert_not_called();wp.assert_not_called();post.assert_not_called()

    def test_review_hold_preserved(self):
        held=copy.deepcopy(POST);held['title']['raw']=e.HOLD+'Needs work'
        with patch.object(e,'chat_id',return_value=55),patch.object(e,'wp_list',return_value=[held]),patch.object(e,'send') as send,patch.object(e,'wait_for_review') as review:
            e.handle_bot_message(message('/review'),7)
            self.assertIn('دکمه انتشار ندارد',send.call_args.args[0]);review.assert_not_called()

    def test_review_only_uses_owned_nonrejected_draft(self):
        rejected=copy.deepcopy(POST);rejected['title']['raw']=e.REJECTED+'No'
        outside=copy.deepcopy(POST);outside['author']=8
        with patch.object(e,'chat_id',return_value=55),patch.object(e,'wp_list',return_value=[rejected,outside,POST]),patch.object(e,'wait_for_review') as review:
            e.handle_bot_message(message('/review'),7);self.assertEqual(review.call_args.args[0],POST)

    def test_review_never_exposes_publication_buttons(self):
        with patch.object(e,'send') as send:
            e.wait_for_review(POST)
            text,keyboard=send.call_args.args
            self.assertIn('غیرفعال',text)
            callbacks=[item['callback_data'] for row in keyboard for item in row]
            self.assertTrue(all(value.startswith('menu:') for value in callbacks))

    def test_poll_routes_commands_and_confirms_offset(self):
        updates=[[{'update_id':21,'message':message('/help')}],[]]
        with patch.object(e,'chat_id',return_value=55),patch.object(e,'wp',return_value={'id':7}),patch.object(e,'telegram',side_effect=updates) as tg,patch.object(e,'send') as send:
            e.poll();send.assert_called_once();self.assertEqual(tg.call_args_list[1].args[1]['offset'],22)

if __name__=='__main__':unittest.main()
