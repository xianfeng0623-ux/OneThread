"""Local-only BGE search. The embedding cache stores hashes and vectors, no text."""
from pathlib import Path
import hashlib,threading,sqlite3,contextlib
ROOT=Path(__file__).resolve().parent/'models'/'bge-small-zh-v1.5'
MODEL=ROOT/'model_quantized.onnx'
TOKENIZER=ROOT/'tokenizer.json'
_lock=threading.Lock()
_session=None

def ready():
    return MODEL.is_file() and TOKENIZER.is_file()

def encoder():
    global _session
    if _session:return _session
    from tokenizers import Tokenizer
    import onnxruntime as ort
    import numpy as np
    for path,expected in ((MODEL,'15b717c382bcb518ba457b93ea6850ede7f4f1cd8937454aa06972366cd19bcc'),
                          (TOKENIZER,'48cea5d44424912a6fd1ea647bf4fe50b55ab8b1e5879c3275f80e339e8fae26')):
        if hashlib.sha256(path.read_bytes()).hexdigest()!=expected:raise RuntimeError('invalid model')
    options=ort.SessionOptions()
    options.intra_op_num_threads=2
    options.inter_op_num_threads=1
    options.add_session_config_entry('session.intra_op.allow_spinning','0')
    session=ort.InferenceSession(str(MODEL),sess_options=options,providers=['CPUExecutionProvider'])
    tok=Tokenizer.from_file(str(TOKENIZER))
    tok.enable_truncation(max_length=240)
    tok.enable_padding()
    def encode(texts):
        batch=tok.encode_batch(texts,add_special_tokens=True)
        fields={'input_ids':'ids','attention_mask':'attention_mask','token_type_ids':'type_ids'}
        inputs={k:np.asarray([getattr(b,v) for b in batch],dtype=np.int64) for k,v in fields.items()}
        vec=session.run(None,inputs)[0][:,0,:].copy()
        return vec/np.maximum(np.linalg.norm(vec,axis=1,keepdims=True),1e-9)
    _session=encode
    return encode

def search(root,question,rows,*,limit=16):
    if not isinstance(question,str) or not question.strip() or len(question)>1200 or not isinstance(rows,list) or len(rows)>4000:
        raise ValueError('检索内容过长')
    texts={}
    for row in rows:
        if not isinstance(row,dict) or not all(isinstance(row.get(k),str) for k in ['id','name','quote']):raise ValueError('无效资料')
        text=(row['name'][:120]+'。'+row['quote'][:420]).strip()
        key=hashlib.sha256(('bge-15-v1'+text).encode()).hexdigest()
        texts.setdefault(key,(row['id'][:220],text))
    if not texts:return dict(items=[],checked=0)
    import numpy as np
    with _lock,contextlib.closing(sqlite3.connect(Path(root)/'local-vectors.sqlite',timeout=8)) as c,c:
        embed=encoder()
        c.execute("CREATE TABLE IF NOT EXISTS vectors(k TEXT PRIMARY KEY,v BLOB)")
        cache={}
        keys=list(texts)
        for start in range(0,len(keys),500):
            part=keys[start:start+500]
            for k,v in c.execute("SELECT k,v FROM vectors WHERE k IN ("+','.join('?' for _ in part)+")",part):
                if len(v)==2048:cache[k]=np.frombuffer(v,dtype=np.float32)
        missing=sorted((k for k in keys if k not in cache),key=lambda k:len(texts[k][1]))
        for start in range(0,len(missing),12):
            batch=missing[start:start+12]
            vectors=embed([texts[k][1] for k in batch])
            for k,vec in zip(batch,vectors):
                c.execute('INSERT OR REPLACE INTO vectors VALUES(?,?)',(k,vec.tobytes()))
                cache[k]=vec
        q=embed(['为这个句子生成表示以用于检索相关文章：'+question])[0]
        scores=np.stack([cache[k] for k in keys])@q
        items=[dict(id=texts[keys[i]][0],score=round(float(scores[i]),5)) for i in np.argsort(-scores)[:limit]]
        return dict(items=items,checked=len(keys),indexed=len(missing))

