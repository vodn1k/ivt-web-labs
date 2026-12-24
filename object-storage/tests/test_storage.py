"""Integration tests against a dedicated in-memory Moto HTTP server only."""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys
import unittest
import uuid

from moto.server import ThreadedMotoServer
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from storage_cli import Settings, make_client, object_key, list_objects

ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/'test-work'
WORK.mkdir(exist_ok=True)
EMPTY=WORK/'empty-sdk-config'
EMPTY.write_text('')


class SettingsTests(unittest.TestCase):
    def test_explicit_configuration_is_required(self):
        with self.assertRaises(ValueError):
            Settings.from_env({})
        with self.assertRaises(ValueError):
            Settings.from_env({'AWS_ACCESS_KEY_ID':'foreign-key'})

    def test_keys_stay_under_configured_prefix(self):
        self.assertEqual(object_key('lab/', 'отчёт.bin'), 'lab/отчёт.bin')
        for key in ('', '/foreign', '../foreign', 'folder/../foreign'):
            with self.subTest(key=key), self.assertRaises(ValueError):
                object_key('lab/',key)


class LocalS3Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=ThreadedMotoServer(ip_address='127.0.0.1',port=0,verbose=False)
        cls.server.start()
        _,port=cls.server.get_host_and_port()
        cls.env={
            'PATH':os.defpath,
            'S3_ENDPOINT_URL':f'http://127.0.0.1:{port}',
            'S3_REGION':'ru-central1',
            'S3_BUCKET':'lab-'+uuid.uuid4().hex,
            'S3_PREFIX':'lab/',
            'S3_ACCESS_KEY_ID':'moto-local-example',
            'S3_SECRET_ACCESS_KEY':'moto-local-example-secret',
            'AWS_CONFIG_FILE':str(EMPTY),
            'AWS_SHARED_CREDENTIALS_FILE':str(EMPTY),
            'AWS_EC2_METADATA_DISABLED':'true',
        }
        # No user HOME, AWS_PROFILE, credentials or SDK config is inherited.
        cls.settings=Settings.from_env(cls.env)
        with patch.dict(os.environ,cls.env,clear=True):
            cls.client=make_client(cls.settings)
        cls.cli('create-bucket')

    @classmethod
    def tearDownClass(cls):
        cls.server.stop()

    @classmethod
    def cli(cls,*args,code=0):
        p=subprocess.run([sys.executable,str(ROOT/'storage_cli.py'),*args],
                         env=cls.env,cwd=ROOT,text=True,capture_output=True,
                         timeout=30)
        if p.returncode != code:
            raise AssertionError((args,p.returncode,p.stdout,p.stderr))
        return json.loads(p.stdout if code==0 else p.stderr)

    def test_cli_roundtrip_standard_storage(self):
        source=WORK/'input.bin'
        target=WORK/'output.bin'
        if target.exists():target.unlink()
        body='Локальный S3 roundtrip\n'.encode()+bytes(range(256))
        source.write_bytes(body)
        uploaded=self.cli('upload',str(source),'roundtrip.bin')
        self.assertEqual(uploaded['storage_class'],'STANDARD')
        listed=self.cli('list')
        self.assertIn('lab/roundtrip.bin',[o['key'] for o in listed['objects']])
        downloaded=self.cli('get','roundtrip.bin',str(target))
        self.assertEqual(target.read_bytes(),body)
        self.assertEqual(downloaded['sha256'],hashlib.sha256(body).hexdigest())
        self.cli('delete','roundtrip.bin')
        self.assertNotIn('lab/roundtrip.bin',[o['key'] for o in self.cli('list')['objects']])
        error=self.cli('get','roundtrip.bin',str(WORK/'missing.bin'),code=1)
        self.assertIn(error['code'],('NoSuchKey','404'))
        self.assertFalse((WORK/'missing.bin').exists())

    def test_get_does_not_overwrite_local_files(self):
        source=WORK/'source.txt';source.write_text('new')
        target=WORK/'existing.txt';target.write_text('keep')
        self.cli('upload',str(source),'collision.txt')
        self.cli('get','collision.txt',str(target),code=2)
        self.assertEqual(target.read_text(),'keep')
        self.cli('delete','collision.txt')

    def test_pagination_and_prefix_isolation(self):
        bucket=self.settings.bucket
        for i in range(5):
            self.client.put_object(Bucket=bucket,Key=f'lab/page-{i}',Body=b'x')
        self.client.put_object(Bucket=bucket,Key='foreign/untouched',Body=b'own test fixture')
        rows=list_objects(self.client,self.settings,page_size=2)
        self.assertEqual(len(rows),5)
        self.assertTrue(all(o['key'].startswith('lab/') for o in rows))
        self.assertEqual(self.client.get_object(Bucket=bucket,Key='foreign/untouched')['Body'].read(),b'own test fixture')
        for row in rows:self.client.delete_object(Bucket=bucket,Key=row['key'])
        self.client.delete_object(Bucket=bucket,Key='foreign/untouched')


if __name__=='__main__':unittest.main(verbosity=2)
