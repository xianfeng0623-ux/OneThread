import json
import unittest
import httpx
import flash_client as fc
from test_workspace_agent import run_agent, workspace

BATCH="""<｜DSML｜ calls>
<｜DSML｜ invoke name="tools">[{"action": "read_node", "id": "freeToken26", "node": "g1s1"}, {"action": "read_node", "id": "freeToken26", "node": "g1s3"}]</｜DSML｜ parameter>
</｜DSML｜ invoke>
</｜DSML｜ calls>"""
SINGLE="""<｜DSML｜ tool_calls><｜DSML｜ invoke name="read_map"><｜DSML｜ parameter name="id" string="true">freeToken26</｜DSML｜ parameter></｜DSML｜ invoke></｜DSML｜ tool_calls>"""


def receive(events):
    wire="".join("data: "+json.dumps(dict(choices=[dict(delta=d,finish_reason=f)]))+"\n\n" for d,f in events)
    return fc.read_result(httpx.Response(200,text=wire,request=httpx.Request('GET','https://example.invalid')),chat=True)[0]


class ToolFormats(unittest.TestCase):
    def test_dsml(self):
        self.assertEqual(len(fc._chat_content(BATCH,'',{})['tools']),2)
        self.assertEqual(fc._chat_content(SINGLE,'',{}),dict(tool=dict(action='read_map',id='freeToken26')))
        self.assertEqual(fc._chat_content('正常回答<｜DSML｜ calls>内容','',{})['answer'],'正常回答')
        for text in ('例如'+SINGLE,'```'+SINGLE+'```',BATCH[:-4],BATCH):
            try:out=fc._chat_content(text,'stream' if text==BATCH else '',{})
            except fc.ReplyError:continue
            self.assertFalse({'tool','tools'} & out.keys())

    def test_real_loop_with_split_native_and_json(self):
        calls=[]
        responses=iter([
            receive([(dict(tool_calls=[dict(index=0,function=dict(name='list_maps',arguments='{}'))]),'tool_calls')]),
            receive([(dict(tool_calls=[dict(index=0,function=dict(name='read_map',arguments='{"id":'))]),None),
                     (dict(tool_calls=[dict(index=0,function=dict(arguments='"m1"}'))]),'tool_calls')]),
            fc._chat_content('{"tools":[{"name":"read_node","arguments":{"id":"m1","node":"g1"}}]}','',{}),
            receive([(dict(function_call=dict(name='',arguments=''),content='资料已核对。'),'stop')])])
        def ask(body):
            calls.append(body['data']['toolResults'])
            return dict(value=next(responses))
        value=run_agent(workspace(),ask)['value']
        self.assertEqual([len(c) for c in calls],[0,1,2,3])
        self.assertIn('p1',value['readRefs'])
        self.assertEqual(value['answer'],'资料已核对。')

    def test_truncated_or_conflicting_native(self):
        for args,finish in [('{}',None),('{}','length'),('{','tool_calls'),('{"action":"pause"}','tool_calls')]:
            with self.assertRaises(fc.ReplyError):
                receive([(dict(function_call=dict(name='list_jobs',arguments=args)),finish)])
