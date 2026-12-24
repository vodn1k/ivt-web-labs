"""Run the real CLI over HTTP against an isolated local Moto S3 emulator."""
from datetime import datetime, timezone
import hashlib
import html
import importlib.metadata
import json
import logging
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch
import uuid

from moto.server import ThreadedMotoServer
from storage_cli import Settings, make_client


def main() -> None:
    root=Path(__file__).resolve().parent
    evidence=root/'evidence'
    evidence.mkdir(exist_ok=True)
    workspace=root/'demo-work'
    workspace.mkdir(exist_ok=True)
    empty=workspace/'empty-sdk-config'
    empty.write_text('')
    log_handler=logging.FileHandler(evidence/'local-http.log',mode='w')
    logging.getLogger('werkzeug').addHandler(log_handler)
    logging.getLogger('werkzeug').setLevel(logging.INFO)
    server=ThreadedMotoServer(ip_address='127.0.0.1',port=0,verbose=False)
    server.start()
    _,port=server.get_host_and_port()
    env={
        'PATH':os.defpath,
        'S3_ENDPOINT_URL':f'http://127.0.0.1:{port}',
        'S3_BUCKET':'practicum-local-'+uuid.uuid4().hex[:16],
        'S3_REGION':'ru-central1',
        'S3_PREFIX':'practice/',
        'S3_ACCESS_KEY_ID':'moto-local-example',
        'S3_SECRET_ACCESS_KEY':'moto-local-example-secret',
        'AWS_CONFIG_FILE':str(empty),
        'AWS_SHARED_CREDENTIALS_FILE':str(empty),
        'AWS_EC2_METADATA_DISABLED':'true',
    }
    source=evidence/'source.txt'
    downloaded=evidence/'downloaded.txt'
    source.write_text('Локальный учебный файл S3.\nПроверка без облачных ресурсов.\n',encoding='utf-8')
    downloaded.unlink(missing_ok=True)
    missing=workspace/'must-not-exist.txt'
    missing.unlink(missing_ok=True)
    records=[]
    started=datetime.now(timezone.utc).isoformat()

    def cli(*args: str, expected: int=0) -> dict:
        result=subprocess.run([sys.executable,str(root/'storage_cli.py'),*args],
                              env=env,cwd=root,capture_output=True,text=True,
                              timeout=30)
        assert result.returncode==expected,(args,result.stderr)
        response=json.loads(result.stdout if expected==0 else result.stderr)
        visible=[Path(arg).name if str(root) in arg else arg for arg in args]
        records.append({'command':['storage_cli.py',*visible],
                        'exit_code':result.returncode,'response':response})
        return response

    try:
        cli('create-bucket')
        assert cli('list')['objects']==[]
        uploaded=cli('upload',str(source),'demo.txt')
        objects=cli('list')['objects']
        assert objects==[{'key':'practice/demo.txt','size':source.stat().st_size,'storage_class':'STANDARD'}]
        received=cli('get','demo.txt',str(downloaded))
        assert source.read_bytes()==downloaded.read_bytes()
        assert uploaded['sha256']==received['sha256']
        with patch.dict(os.environ,env,clear=True):
            client=make_client(Settings.from_env(env))
        metadata=client.head_object(Bucket=env['S3_BUCKET'],Key='practice/demo.txt')
        assert metadata.get('StorageClass','STANDARD')=='STANDARD'
        assert metadata['Metadata']['sha256']==uploaded['sha256']
        cli('delete','demo.txt')
        assert cli('list')['objects']==[]
        assert cli('get','demo.txt',str(missing),expected=1)['code']=='NoSuchKey'
        assert not missing.exists()
        result={'backend':'Moto HTTP server (S3 emulator, NOT MinIO or Yandex Cloud)',
                'started_utc':started,'finished_utc':datetime.now(timezone.utc).isoformat(),
                'endpoint':env['S3_ENDPOINT_URL'],'bucket':env['S3_BUCKET'],
                'prefix':env['S3_PREFIX'],'versions':{name:importlib.metadata.version(name) for name in ('boto3','botocore','moto')},
                'source_bytes':source.stat().st_size,
                'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
                'download_sha256':hashlib.sha256(downloaded.read_bytes()).hexdigest(),
                'roundtrip_equal':True,'effective_storage_class':'STANDARD',
                'objects_remaining':0,'cloud_tested':False,'iam_tested':False,
                'commands':records}
        (evidence/'local-run.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    finally:
        server.stop()
        logging.getLogger('werkzeug').removeHandler(log_handler)
        log_handler.close()

    rows=''.join('<tr><td>'+str(i+1)+'</td><td><code>'+html.escape(' '.join(r['command']))+'</code></td><td>'+str(r['exit_code'])+'</td></tr>' for i,r in enumerate(records))
    detail=''.join('<h3>'+html.escape(' '.join(r['command']))+'</h3><pre>'+html.escape(json.dumps(r['response'],ensure_ascii=False,indent=2))+'</pre>' for r in records)
    page='''<!doctype html><html lang="ru"><meta charset="utf-8"><title>Локальная проверка S3</title><style>body{font:18px/1.5 Arial,sans-serif;max-width:1050px;margin:30px auto;padding:0 25px;color:#182738}table{border-collapse:collapse;width:100%}td,th{padding:10px;border-bottom:1px solid #ccd}pre{background:#f2f5f7;padding:15px;white-space:pre-wrap;overflow-wrap:anywhere}code{font-size:15px}.note{padding:15px;background:#fff0ce}.pass{color:#176832}h1{font-size:32px}</style><h1>Локальная проверка Object Storage</h1><p class="note">Moto Server, S3-совместимый эмулятор. Это не MinIO и не Yandex Cloud. Облако и IAM не проверялись. Ниже результаты реальных CLI-вызовов по HTTP на loopback-адресе.</p>'''
    page+='<p>'+html.escape(started)+' · '+html.escape(result['endpoint'])+'</p><h2 class="pass">Roundtrip пройден, объект удалён</h2>'
    page+='<p>Класс объекта: STANDARD. Размер: '+str(result['source_bytes'])+' байт. После удаления объектов: 0.</p>'
    page+='<pre>SHA256 исходного файла:\n'+result['source_sha256']+'\nSHA256 скачанного файла:\n'+result['download_sha256']+'</pre>'
    page+='<table><tr><th>№</th><th>Фактическая CLI-команда</th><th>Exit</th></tr>'+rows+'</table><p>Последний exit=1 ожидаем: объект после удаления недоступен, S3 вернул NoSuchKey.</p><h2>Ответы CLI</h2>'+detail+'</html>'
    (evidence/'local-report.html').write_text(page)
    print(json.dumps({k:v for k,v in result.items() if k!='commands'},ensure_ascii=False,indent=2))


if __name__=='__main__':main()
