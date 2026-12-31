"""One-use image inputs. Never log attachments or store them in the research library."""
import base64
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import tempfile
import threading

ROOT=Path(__file__).resolve().parent
import install_layout
OCR_TEMP=install_layout.DATA/'chat-ocr'
LIMIT=4_500_000
lock=threading.BoundedSemaphore(2)

def decode(image):
    if not isinstance(image,str) or len(image)>LIMIT or not image.startswith('data:image/'):
        raise ValueError('图片格式或大小无效')
    mime,sep,encoded=image.partition(',')
    if not sep or mime not in ('data:image/jpeg;base64','data:image/png;base64'):
        raise ValueError('请使用 PNG 或 JPEG 图片')
    binary=base64.b64decode(encoded,validate=True)
    if mime.startswith('data:image/png'):
        if len(binary)<33 or not binary.startswith(b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR'):raise ValueError('无效图片')
        w,h=struct.unpack_from('>II',binary,16)
    else:
        if not binary.startswith(b'\xff\xd8\xff'):raise ValueError('无效图片')
        offset=2
        while offset+9<len(binary) and binary[offset]==255:
            t=binary[offset+1]
            size=int.from_bytes(binary[offset+2:offset+4],'big')
            if size<2:raise ValueError('无效图片')
            if t in (192,193,194):
                h,w=struct.unpack_from('>HH',binary,offset+5)
                break
            offset+=size+2
        else:raise ValueError('无效图片')
    if not 0<w<=2560 or not 0<h<=2560:raise ValueError('图片尺寸无效')
    return binary

def images(data):
    batch=data.get('attachedImages',[])
    if not isinstance(batch,list) or len(batch)>4:raise ValueError('最多四张图片')
    for item in batch:decode(item)
    return batch

def recognize(image):
    binary=decode(image)
    temp=OCR_TEMP
    temp.mkdir(parents=True,exist_ok=True)
    shell=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
    with lock,tempfile.TemporaryDirectory(dir=temp) as wd:
        (Path(wd)/'frame-001.png').write_bytes(binary)
        out=subprocess.run([str(shell),'-NoProfile','-NonInteractive','-File',str(ROOT/'read_frames.ps1')],
                cwd=wd,timeout=42,capture_output=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),
                encoding='utf8',errors='replace',check=True)
        result=next((json.loads(line) for line in out.stdout.splitlines() if line.startswith('{')),None)
        if not result:raise ValueError('无法读取图片')
        text=str(result.get('text') or '').strip()
        return re.sub(r'(?<=[一-鿿]) +(?=[一-鿿])','',text)[:6000]

