"""Integration and isolation tests against the actual WSGI application."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import app
import server
import study

HEADERS = {"X-Studio":"local"}


class ServiceTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        for obj,key,value in [(server,"STORE",Path(temp.name)),(server,"TOKEN",""),(server,"PRIVATE",False),
                              (server,"SECURE",False),(server,"RATE",{}),(app,"RUNS",app.RUNS)]:
            context=patch.object(obj,key,value)
            context.start()
            self.addCleanup(context.stop)
        self.client=server.web.test_client()
        self.other=server.web.test_client()

    def post(self,path,body):
        return self.client.post(path,json=body,headers=HEADERS)

    def test_sign_in_and_sign_out(self):
        server.PRIVATE=True
        server.TOKEN="example-for-testing-credentials"
        self.assertEqual(self.client.get("/config").status_code,401)
        self.assertEqual(self.post("/auth",dict(key="bad")).status_code,401)
        self.assertEqual(self.post("/auth",dict(key=server.TOKEN)).status_code,200)
        self.assertEqual(self.client.get("/config").status_code,200)
        self.assertEqual(self.other.get("/config").status_code,401)
        self.post("/logout",{})
        self.assertEqual(self.client.get("/config").status_code,401)

    def test_guards(self):
        self.assertEqual(self.client.post("/run",json={}).status_code,403)
        self.assertEqual(self.client.post("/run",json={},headers={**HEADERS,"Origin":"https://example.com"}).status_code,403)
        self.assertEqual(self.post("/study",dict(project=app.PROJECT,value=-100)).status_code,400)
        self.assertEqual(self.post("/study",dict(project=999)).status_code,400)
        self.assertIn("frame-ancestors 'none'",self.client.get("/config").headers["Content-Security-Policy"])

    def test_limit(self):
        for _ in range(30):
            self.post("/study",{})
        self.assertEqual(self.post("/study",{}).status_code,429)

    def test_workspace(self):
        config=self.client.get("/config").get_json()
        response=self.post("/run",{"project":app.PROJECT,"inputs":config["defaults"]})
        self.assertEqual(response.status_code,200,response.data[:200])
        self.assertIn("report.json",response.get_json()["files"])

    def test_study_and_isolation(self):
        self.assertEqual(self.client.get("/healthz").status_code,200)
        result=self.post("/study",{"project":app.PROJECT})
        self.assertEqual(result.status_code,200,result.data[:200])
        rec=result.get_json()
        key=rec["id"]
        self.assertTrue(rec["report"]["rows"])
        if app.PROJECT==5 and rec["report"]["photos"]:
            first=rec["report"]["photos"][0][0]
            self.assertEqual(self.post("/review",{"id":key,"image":first,"label":"5"}).status_code,200)
        self.assertEqual(self.client.get("/run/"+key).status_code,200)
        self.assertEqual(self.other.get("/run/"+key).status_code,404)
        self.assertFalse(self.other.get("/config").get_json()["history"])
        for filename in rec["files"]:
            path=f"/file/{key}/{filename}"
            self.assertEqual(self.other.get(path).status_code,404)
            with self.client.get(path) as response:
                self.assertEqual(response.status_code,200)
                self.assertTrue(response.get_data())
        self.assertEqual(self.other.post("/erase",json={"id":key},headers=HEADERS).status_code,404)
        self.assertEqual(self.post("/erase",{"id":key}).status_code,200)
        self.assertEqual(self.client.get("/run/"+key).status_code,404)
        self.assertEqual(list(server.STORE.glob("*/"+key)),[])


if __name__=="__main__":
    unittest.main()
