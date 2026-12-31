"""Isolated tests for the smolagents adapter and edit proposals."""
import unittest
from unittest.mock import Mock

from shiwen_agent import run_agent, MAX_READS


def workspace():
    root = dict(node='root', title='调查问题', parent='')
    branch = dict(node='g1', title='待验证的分支', parent='root', refs=['p1'], description='范围')
    work = dict(maps=[dict(id='m1', title='调查问题', nodes=[root, branch])],
                library=[dict(ref='p1', name='样本', quote='证据'), dict(ref='p2', name='无关', quote='另一项')],
                jobs=[dict(id='m1', title='调查问题', status='暂停', log=['历史'], queue=['待查'])])
    return dict(room='chat_42', data=dict(question='检查依据', _workbench=work, runtime=dict(connected=True)))


def propose(action, **fields):
    return dict(value=dict(tool=dict(action=action, **fields), answer='已修改', memory='误报', summary='已完成'))


class WorkspaceAgent(unittest.TestCase):
    def test_scoped_tools_and_untrusted_suggestions(self):
        for name in ('read_node','rename_map','status'):
            body=workspace()
            body['data']['_workbench']['toolGrants']=['list_maps','read_memory','launch']
            body['data']['runtime']['researchAllowed']=False
            ask=Mock(return_value=propose(name,id='m1'))
            result=run_agent(body,ask)['value']
            self.assertNotIn('tool',result)
            self.assertIn('未修改',result['answer'])
            sent=ask.call_args.args[0]['data']
            self.assertEqual(list(sent['availableReads']),['list_maps'])
            self.assertFalse(sent['availableActions'])
            self.assertNotIn('toolGrants',sent)
        body=workspace()
        body['data']['_workbench'].update(toolGrants=[],publicReceipt={'records':[{'quote':'禁止'}]})
        ask=Mock(side_effect=AssertionError('denied comparison'))
        result=run_agent(body,ask)['value']
        self.assertFalse(ask.called)
        self.assertIn('未授权',result['answer'])

    def test_reads_have_only_requested_fields_then_propose(self):
        ask = Mock(side_effect=[propose('list_maps'), propose('read_map', id='m1'),
                                propose('edit_node', id='m1', node='g1', title='新的标题')])
        body = workspace()
        value = run_agent(body, ask)['value']
        self.assertEqual(len(value['steps']), 2)
        self.assertIn('尚未保存', value['answer'])
        self.assertEqual(value['summary'], '')
        self.assertEqual(value['memory'], '')
        self.assertEqual(body['data']['_workbench']['maps'][0]['nodes'][1]['title'], '待验证的分支')
        for i, call in enumerate(ask.call_args_list):
            sent = call.args[0]
            self.assertEqual(sent['room'], 'chat_42')
            self.assertNotIn('_workbench', sent['data'])
            self.assertEqual(len(sent['data']['toolResults']), i)
            self.assertNotIn('另一项', str(sent))
            self.assertNotIn('误报', str(sent))

    def test_linked_sources_only(self):
        ask = Mock(side_effect=[propose('read_node', id='m1', node='g1'), {'value': {'answer': '根据证据'}}])
        result = run_agent(workspace(), ask)
        self.assertEqual(result['value']['readRefs'], ['p1'])
        self.assertNotIn('另一项', str(ask.call_args_list[-1]))

    def test_library_and_queue(self):
        ask = Mock(side_effect=[propose('search_library', query='样本'), propose('read_queue', id='m1'),
                                {'value': {'answer': '答复'}}])
        result = run_agent(workspace(), ask)
        self.assertEqual(result['value']['readRefs'], ['p1'])
        self.assertIn('待查', str(ask.call_args_list[-1]))

    def test_repeated_call_stops_and_no_tool_is_executed(self):
        ask = Mock(side_effect=[propose('list_jobs'), propose('list_jobs')])
        result = run_agent(workspace(), ask)
        self.assertEqual(ask.call_count, 2)
        self.assertNotIn('tool', result['value'])
        self.assertIn('未修改', result['value']['answer'])

    def test_bounded_even_when_tools_change(self):
        ask = Mock(side_effect=[propose('read_log',query=str(i)) for i in range(MAX_READS+1)])
        result = run_agent(workspace(), ask)
        self.assertEqual(ask.call_count, MAX_READS+1)
        self.assertEqual(ask.call_args.args[0]["data"]["availableReads"],{})
        self.assertNotIn('tool', result['value'])

    def test_images_and_web_results_are_never_replayed(self):
        for field in ('webResults','imageText','attachedImages'):
            body = workspace()
            body['data'][field] = ['test']
            ask = Mock(return_value=propose('list_maps'))
            run_agent(body, ask)
            self.assertEqual(ask.call_count, 1)
            self.assertNotIn('_workbench', ask.call_args.args[0]['data'])

    def test_model_failure_is_not_success(self):
        ask = Mock(side_effect=[propose('list_maps'), {'error':'offline'}])
        self.assertEqual(run_agent(workspace(), ask), {'error':'offline'})
