"""Read-only platform integration tests. No user accounts or network traffic."""
import asyncio
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import AsyncMock, MagicMock, patch
import tempfile

import open_readers as sources
import source_accounts as accounts


class ReaderConnections(TestCase):
    def test_reddit_candidates_and_comments(self):
        item = SimpleNamespace(id='abc', title='Question', permalink='/r/example/comments/abc/',
                               selftext='Original question', created_utc=1700000001, over_18=False)
        hidden = SimpleNamespace(over_18=True)
        item.comments = MagicMock()
        item.comments.list.return_value = [
            SimpleNamespace(id='x12', body='First answer', created_utc=1700000131,
                            permalink='/r/example/comments/abc/x12/'),
            SimpleNamespace(body='[removed]'), SimpleNamespace(body='[deleted]')]
        config = dict(client='test-application', contact='test-username', refresh='mock-refresh')
        with patch('praw.Reddit') as create:
            api = create.return_value
            api.subreddit.return_value.search.return_value = [item, hidden]
            api.submission.return_value = item
            with self.assertRaises(sources.ReadError):
                list(sources.reddit('example', {}))
            create.assert_not_called()
            matches = list(sources.reddit('example', config))
            self.assertEqual(len(matches), 1)
            self.assertEqual(create.call_args.kwargs['refresh_token'], 'mock-refresh')
            rows = list(sources.reddit('', config, 'abc'))
            self.assertEqual([x['kind'] for x in rows], ['post','comment'])
            self.assertTrue(rows[-1]['url'].endswith('/x12/'))
            self.assertNotIn('mock-refresh', str(rows))
            api.submission.assert_called_once_with(id='abc')
            self.assertEqual(api.close.call_count, 2)

    def test_telegram_public_preview_scope(self):
        template = '<div class="tgme_widget_message" data-post="{}"><div class="tgme_widget_message_text">Public post</div></div>'
        data = ''.join(template.format(i) for i in ['newsdemo/92','another/25','newsdemo/bad'])
        with patch.object(sources, 'get', return_value=data) as read:
            rows = list(sources.telegram('term',dict(channels=['newsdemo']),[]))
            read.assert_called_once_with('https://t.me/s/newsdemo',q='term')
            self.assertEqual([r['url'] for r in rows],['https://t.me/newsdemo/92'])

    def test_telegram_session_scope(self):
        from telethon.tl.types import Channel
        cfg = {'tgSession':'mock-session'}
        client = AsyncMock()
        client.is_user_authorized.return_value = True
        def channel(name, broadcast=True):
            return Channel(10,'Example',None,None,username=name,broadcast=broadcast)
        with patch.object(accounts,'tg_client',return_value=client):
            for peer in [object(),channel('newsdemo',False),channel(None),channel('another')]:
                client.get_entity.return_value = peer
                with self.assertRaises(sources.ReadError):
                    asyncio.run(sources.tg_public('newsdemo','topic',cfg))
            client.iter_messages.assert_not_called()
            async def messages(entity,search,limit):
                self.assertEqual((entity.username,search,limit),('newsdemo','topic',15))
                yield SimpleNamespace(id=37,date=datetime.now(timezone.utc),message='Sample public message')
            client.get_entity.return_value=channel('newsdemo')
            client.iter_messages=messages
            rows=asyncio.run(sources.tg_public('newsdemo','topic',cfg))
            self.assertEqual(rows[0]['url'],'https://t.me/newsdemo/37')
            client.is_user_authorized.return_value=False
            with self.assertRaises(sources.ReadError):
                asyncio.run(sources.tg_public('newsdemo','topic',cfg))
            self.assertEqual(client.disconnect.await_count,6)

    def test_telegram_qr_and_local_two_step(self):
        from telethon.errors import SessionPasswordNeededError
        folder=Path(__file__).resolve().parent/'runtime'
        folder.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=folder) as tmp, patch.object(accounts,'FILE',Path(tmp)/'test.dpapi'):
            accounts.change(dict(apiId='1123',apiHash='a'*32,channels='newsdemo'))
            client = AsyncMock()
            qr=SimpleNamespace(url='tg://login?token=offline-sample')
            client.qr_login.return_value=qr
            client.session=SimpleNamespace(save=lambda:'test-session-value')
            with patch.object(accounts,'tg_client',return_value=client),patch.object(accounts.threading.Thread,'start'):
                login=accounts.Login(accounts.settings())
                async def wait_for_qr(timeout):
                    self.assertTrue(login.result['image'].startswith('iVBORw0KGgo'))
                    login.password='test-only'
                    raise SessionPasswordNeededError(request=None)
                qr.wait=wait_for_qr
                asyncio.run(login.auth())
            self.assertTrue(accounts.info()['tg'])
            self.assertIsNone(login.password)
            self.assertNotIn('test-session-value',str(accounts.info()))
            self.assertNotIn('test-only',str(accounts.settings()))
            client.sign_in.assert_awaited_once_with(password='test-only')
            client.disconnect.assert_awaited_once()
            accounts.change({'apiId':'1223'})
            self.assertFalse(accounts.info()['tg'])

