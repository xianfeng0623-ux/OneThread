from unittest import TestCase
import flash_client as client,chat_media,model_bridge as bridge
import base64,json,struct
from pathlib import Path

class Chat(TestCase):
    def setUp(self):
        self.target=dict(mode='deepseek',effort='high',model='test')
        data=b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR'+struct.pack('>II',20,20)+b'\0'*12
        self.img='data:image/png;base64,'+base64.b64encode(data).decode()

    def test_general_knowledge_is_allowed_in_chat(self):
        p=client.payload(self.target,bridge.instructions('chat',{}),dict(question='预算怎么算？'),1250,chat=True)
        self.assertNotIn('不使用外部知识',p['messages'][0]['content'])
        self.assertIn('summary',p['messages'][0]['content'])
        self.assertEqual(p['reasoning_effort'],'high')
        p=client.payload(self.target,'',{},1250)
        self.assertIn('不使用外部知识',p['messages'][0]['content'])

    def test_images_go_to_image_parts_only(self):
        data=dict(question='截图',attachedImages=[self.img,self.img])
        p=client.payload(self.target,'',data,2000,chat=True)
        content=p['messages'][1]['content']
        self.assertEqual(len(content),3)
        self.assertNotIn('base64',content[0]['text'])
        self.assertEqual(content[1]['image_url']['url'],self.img)
        self.assertEqual(len(data['attachedImages']),2)
        text=client.payload(self.target,'',dict(imageText=['单价 12']),2000,chat=True)
        self.assertIsInstance(text['messages'][1]['content'],str)
        self.assertNotIn('image_url',str(text))

    def test_invalid_files_rejected(self):
        for item in (None,{},['https://example.com/x.jpg'],[self.img]*5,['data:image/png;base64,YWJj'],[self.img+'#']):
            with self.assertRaises(ValueError):chat_media.images(dict(attachedImages=item))

    def test_no_private_reasoning_display(self):
        import httpx
        res=httpx.Response(200,request=httpx.Request('POST','https://example.invalid'),json={
          'choices':[{'message':{'content':json.dumps(dict(answer='结果',summary='依据')),'reasoning_content':'private'}}]})
        value,meta=client.read_result(res)
        self.assertEqual(value,dict(answer='结果',summary='依据'))
        self.assertNotIn('private',str(meta))

