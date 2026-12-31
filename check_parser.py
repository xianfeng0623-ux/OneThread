import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flash_client, httpx
def mk(payload):
    return httpx.Response(200, request=httpx.Request("POST","http://localhost/"),
        headers={"content-type":"text/event-stream"}, content=("data: "+json.dumps(payload)+"\n\ndata: [DONE]\n").encode())
# empty placeholder + content
r=mk({"choices":[{"index":0,"delta":{"content":"收到","function_call":{"name":"","arguments":""},"tool_calls":[]},"finish_reason":"stop"}]})
print("placeholder:", flash_client.read_result(r, chat=True)[0])
# real tool call must still be blocked
r=mk({"choices":[{"index":0,"delta":{"function_call":{"name":"search","arguments":"{}"}},"finish_reason":"tool_calls"}]})
try: print("real:", flash_client.read_result(r, chat=True)[0])
except flash_client.ReplyError as e: print("real blocked:", e)
# real tool_calls list
r=mk({"choices":[{"index":0,"delta":{"tool_calls":[{"id":"1","function":{"name":"x","arguments":"{}"}}]},"finish_reason":"tool_calls"}]})
try: print("list:", flash_client.read_result(r, chat=True)[0])
except flash_client.ReplyError as e: print("list blocked:", e)
