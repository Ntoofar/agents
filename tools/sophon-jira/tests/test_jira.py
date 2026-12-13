import io
import json
import tempfile
import unittest
from email.message import Message
from pathlib import Path
from unittest.mock import patch, Mock
from urllib.error import HTTPError

from sophon_jira import cli

parser = cli.parser()


def call(*args):
    return cli.run(parser.parse_args(args))


def response(data, mime="application/json"):
    raw = data if isinstance(data, bytes) else json.dumps(data).encode()
    r = io.BytesIO(raw)
    r.status = 200
    r.headers = Message()
    r.headers["Content-Type"] = mime
    return r


class TestCLI(unittest.TestCase):
    def setUp(self):
        self.opener = Mock()
        self.keys = Mock(return_value="fake-session")
        context = patch.multiple(cli, keyring=self.keys, build_opener=lambda *_: self.opener)
        context.start()
        self.addCleanup(context.stop)

    def replies(self, *responses):
        self.opener.open.side_effect = [response({"name": "testuser"}), *responses]

    def last(self):
        return self.opener.open.call_args.args[0]

    def test_preview_is_offline(self):
        result = call("create", "--type", "Bug", "--summary", "Example", "--component", "C",
                      "--fix-version", "V", "--priority", "High", "--reporter", "me")
        fields = result["body"]["fields"]
        self.assertEqual(fields["project"]["key"], "AIP")
        self.assertEqual(fields["fixVersions"], [{"name": "V"}])
        self.assertEqual(fields["components"], [{"name": "C"}])
        self.keys.assert_not_called()
        self.opener.open.assert_not_called()

    def test_create(self):
        self.replies(response({"key": "AIP-99"}))
        output = call("create", "--type", "Task", "--summary", "Example", "--assignee", "me", "--apply")
        self.assertEqual(output["url"], cli.HOST + "/browse/AIP-99")
        self.assertEqual(json.loads(self.last().data)["fields"]["assignee"]["name"], "testuser")
        self.assertEqual(self.last().get_header("Cookie"), "JSESSIONID=fake-session")

    def test_writes(self):
        for cmd, path, method, value in [
            (["update", "AIP-5", "--summary", "New"], "issue/AIP-5", "PUT", {"fields":{"summary":"New"}}),
            (["assign","AIP-5","me"], "issue/AIP-5/assignee","PUT",{"name":"testuser"}),
            (["comment","AIP-5","Done"], "issue/AIP-5/comment","POST",{"body":"Done"}),
            (["transition","AIP-5","12"], "issue/AIP-5/transitions","POST",{"transition":{"id":"12"},"fields":{}}),
            (["worklog","AIP-5","1h"], "issue/AIP-5/worklog","POST",{"timeSpent":"1h","comment":""}),
            (["sprint-create","3","--name","Test"], "agile/1.0/sprint","POST",{"originBoardId":3,"name":"Test"}),
            (["sprint-update","1","--state","closed"], "agile/1.0/sprint/1","POST",{"state":"closed"}),
            (["sprint-move","1","AIP-5"], "sprint/1/issue","POST",{"issues":["AIP-5"]}),
            (["backlog","AIP-5"], "backlog/issue","POST",{"issues":["AIP-5"]}),
        ]:
            with self.subTest(cmd=cmd):
                self.replies(response(b""))
                call(*cmd, "--apply")
                req = self.last()
                self.assertTrue(req.full_url.endswith(path))
                self.assertEqual(req.method, method)
                self.assertEqual(json.loads(req.data), value)

    def test_mr_and_issue_links(self):
        url = "https://gitlab.example/team/project/-/merge_requests/42"
        self.assertEqual(call("mr","AIP-1",url)["body"]["object"]["url"],url)
        self.assertEqual(call("link","AIP-1","Blocks","AIP-2")["body"]["outwardIssue"]["key"],"AIP-2")
        with self.assertRaises(cli.Error):
            call("mr","AIP-1",url+"?token=fake")

    def test_fields(self):
        fields = {"priority":{"name":"Priority","required":True,"allowedValues":[{"name":"High"}]}}
        self.replies(response({"projects":[{"issuetypes":[{"name":"Bug","fields":fields}]}]}))
        self.assertEqual(call("fields","Bug")["priority"]["choices"], ["High"])

    def test_search(self):
        self.replies(response({"issues":[]}))
        call("search","project = AIP","--start","5")
        self.assertIn("startAt=5",self.last().full_url)
        self.assertIn("project+%3D+AIP",self.last().full_url)

    def test_redirect_and_html_fail_closed(self):
        for r in (HTTPError("https://example.org",302,"Found",{},None), response(b"Login","text/html")):
            self.opener.open.reset_mock()
            self.opener.open.side_effect = [r]
            with self.assertRaises(cli.Error):
                call("comment","AIP-1","test","--apply")
            self.opener.open.assert_called_once()
            self.assertEqual(self.last().method,"GET")

    def test_upload_download(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d)/"example.txt"
            self.replies(response({"filename":"file.txt","content":"https://other.invalid"}),response(b"content","text/plain"))
            call("download","42",str(f))
            self.assertEqual(f.read_bytes(),b"content")
            self.assertEqual(self.last().full_url,cli.HOST+"/secure/attachment/42/file.txt")
            self.replies(response({"filename":"file.txt"}),response(b"overwrite","text/plain"))
            with self.assertRaises(FileExistsError):
                call("download","42",str(f))
            self.replies(response([]))
            call("upload","AIP-1",str(f),"--apply")
            self.assertIn(b'filename="example.txt"',self.last().data)
            self.assertIn(b"\r\ncontent\r\n",self.last().data)

    def test_bad_login_is_never_saved(self):
        self.opener.open.return_value = response({"name":"anonymous"})
        with patch.multiple(cli, login=lambda browser:"fake-session"), self.assertRaises(cli.Error):
            call("login")
        self.keys.assert_not_called()


if __name__ == "__main__":
    unittest.main()
