import json
import tempfile
import threading
from pathlib import Path
import urllib.request
import urllib.error
import unittest
import app


class InterfaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.old=app.RUNS
        app.RUNS=Path(cls.tmp.name)
        cls.server=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler)
        cls.address='http://127.0.0.1:'+str(cls.server.server_port)
        threading.Thread(target=cls.server.serve_forever,daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        app.RUNS=cls.old
        cls.tmp.cleanup()

    def call(self,path,body=None,raw=False):
        headers={'Content-Type':'application/json','X-Studio':'local'}
        req=urllib.request.Request(self.address+path,data=None if body is None else json.dumps(body).encode(),headers=headers)
        with urllib.request.urlopen(req,timeout=240) as response:
            blob=response.read()
        return blob if raw else json.loads(blob)

    def run_one(self,**fields):
        arg=self.call('/config')['defaults']
        return self.call('/run',dict(project=app.PROJECT,inputs=dict(arg,**fields)))

    def test_isolation(self):
        with self.assertRaises(urllib.error.HTTPError):
            self.call('/run',dict(project=99,inputs={}))
        with self.assertRaises(urllib.error.HTTPError):
            self.call('/file/../../app.py')
        with self.assertRaises(urllib.error.HTTPError):
            urllib.request.urlopen(urllib.request.Request(self.address+'/config',headers={'Origin':'https://example.org'}))

    def test_end_to_end(self):
        self.assertIn(b'form', self.call('/',raw=True))
        self.assertIn(b'function controls', self.call('/studio.js',raw=True))
        self.assertTrue(self.call('/studio.css',raw=True))
        row=self.run_one()
        key=row['id']
        self.assertEqual(row['project'],app.PROJECT)
        self.assertTrue(row['report'])
        self.assertEqual(row,self.call('/run/'+key))
        self.assertIn('report.json',row['files'])
        for name in row['files']:
            self.assertTrue(self.call('/file/'+key+'/'+name,raw=True))
        self.assertEqual(self.call('/config')['history'][0]['id'],key)
        import subprocess, sys
        from PIL import Image
        j=next(r['index'] for r in row['report']['predictions'] if r['route']=='review')
        self.assertTrue(self.call('/file/'+key+'/'+str(j),raw=True))
        saved=self.call('/review',dict(id=key,labels={str(j):'scratch'}))
        self.assertIn('reviewed.csv',saved['files'])
        folder=app.directory(key)/'result'
        new=folder/'fresh'
        new.mkdir()
        Image.new('L',(48,48),127).save(new/'gray.png')
        subprocess.run([sys.executable,str(app.ROOT/'main.py'),'--train',str(folder/'sample/train'),
                       '--reviewed',str(folder/'reviewed.csv'),'--inbox',str(new),'--out',str(folder/'next')],
                       check=True,capture_output=True)
        self.assertEqual(len(list((folder/'next/curated').glob('*/*.png'))),61)
