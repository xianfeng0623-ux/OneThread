// Trusted child process. The web view never receives the SDK's QR key or session.
const { BiliKit, FileStore, QrLogin } = await import(process.env.QIANXUN_DESKTOP === '1'
  ? './components/cn-research/connectors/node_modules/@bili-agent-kit/core/dist/index.mjs'
  : './connectors/cn-research/connectors/node_modules/@bili-agent-kit/core/dist/index.mjs');
import { readFileSync } from 'node:fs';

async function execute({action, params, auth, state, media}) {
  const qr = new QrLogin();
  if (action === 'generate') return qr.generate();
  if (action === 'poll') {
    const result = await qr.poll(params);
    if (result.status !== 'success') return {status: result.status};
    const {sessdata,bili_jct,buvid3} = result.credentials;
    return {status:'success', credentials:{sessdata,bili_jct,buvid3}};
  }
  if (action === 'check') {
    if (!auth) return {authenticated:false};
    await qr.verify(auth);
    return {authenticated:true};
  }
  const kit = new BiliKit({store:new FileStore(state), credentials:async()=>auth || undefined, media});
  if (action === 'media_download') return kit.media.call(action,params);
  if (['video','search','subtitles','comments','comment_replies','video_danmaku'].includes(action))
    return kit.reads[action](params);
  throw new Error('unsupported action');
}
try {
  const data = await execute(JSON.parse(readFileSync(0,'utf8')));
  process.stdout.write(JSON.stringify({data}));
} catch (error) {
  process.stdout.write(JSON.stringify({error:error?.code || 'UPSTREAM'}));
}
