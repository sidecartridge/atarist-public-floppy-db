"""
Tests for the submission scripts. Run: python3 -m unittest discover tests

S3 is always the fake below. The real boto3 is never imported, so no test can reach the bucket.
"""

import binascii
import contextlib
import csv
import importlib.util
import io
import os
import shutil
import sys
import tempfile
import types
import unittest
from importlib.machinery import SourceFileLoader
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUCKET = "ataristdb.sidecartridge.com"
sys.dont_write_bytecode = True


class FakeS3:
    def __init__(self, objects=None):
        self.objects = dict(objects or {})
        self.writes = []

    def get_object(self, Bucket, Key):
        assert Bucket == BUCKET
        return {"Body": io.BytesIO(self.objects[Key])}

    def put_object(self, Bucket, Key, Body):
        assert Bucket == BUCKET
        self.objects[Key] = Body.encode("utf-8") if isinstance(Body, str) else Body
        self.writes.append(Key)

    def upload_file(self, local_file, bucket, key):
        with open(local_file, "rb") as f:
            self.put_object(bucket, key, f.read())


class ScriptTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.folder)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.folder)
        self.s3 = FakeS3()

    def run_script(self, name, *args, env=None):
        """Run a script as the workflows do. Returns its exit code, stdout and stderr."""
        boto3 = types.ModuleType("boto3")
        boto3.client = lambda service: self.s3
        out, err, code = io.StringIO(), io.StringIO(), 0
        loader = SourceFileLoader("__main__", os.path.join(ROOT, name))
        module = importlib.util.module_from_spec(importlib.util.spec_from_loader("__main__", loader))
        with mock.patch.dict(sys.modules, {"boto3": boto3}), \
                mock.patch.object(sys, "argv", [name, *args]), \
                mock.patch.dict(os.environ, env or {}), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                loader.exec_module(module)
            except SystemExit as stop:
                code = stop.code or 0
        return code, out.getvalue(), err.getvalue()

    def write(self, name, content):
        with open(name, "wb") as f:
            f.write(content)

    def read(self, name):
        with open(name, "rb") as f:
            return f.read()


class CalcCrc32Test(ScriptTest):
    def setUp(self):
        super().setUp()
        self.index = self.row("SHOGUN.st", b"first") + self.row("OTHER.st", b"other")
        self.write("images_crc32.csv", self.index)

    @staticmethod
    def row(name, content):
        return f'"{name}";"{binascii.crc32(content):08X}"\r\n'.encode()

    def check(self, name, content):
        self.write(name, content)
        return self.run_script("calc_crc32", name)

    def test_new_image_adds_one_row(self):
        # The second is read in several blocks, and the CRC32 of the third starts with a zero.
        for content in (b"new", bytes(range(256)) * 100, b"zero2"):
            with self.subTest(content=content[:8]):
                self.write("images_crc32.csv", self.index)
                code, out, _ = self.check("NEW.st", content)
                self.assertEqual((code, out), (0, "new NEW.st\n"))
                self.assertEqual(self.read("images_crc32.csv"), self.index + self.row("NEW.st", content))

    def test_same_content_returns_the_stored_name(self):
        for name in ("COPY.st", "SHOGUN.st", "shogun.ST"):
            with self.subTest(name):
                code, out, _ = self.check(name, b"first")
                self.assertEqual((code, out), (0, "stored SHOGUN.st\n"))
                self.assertEqual(self.read("images_crc32.csv"), self.index)

    def test_stored_name_with_other_content_is_refused(self):
        # In the last two, the content is stored too, under another name: the name is still taken.
        for name, content in (("SHOGUN.st", b"second"), ("shogun.ST", b"second"),
                              ("SHOGUN.st", b"other"), ("OTHER.st", b"first")):
            with self.subTest(name=name, content=content):
                code, out, err = self.check(name, content)
                self.assertEqual((code, out), (1, ""))
                self.assertIn(f"The name {name.upper().replace('.ST', '.st')} is already used", err)
                self.assertEqual(self.read("images_crc32.csv"), self.index)

    def test_missing_file(self):
        code, out, err = self.run_script("calc_crc32", "NONE.st")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("NONE.st", err)


class DatabaseTest(ScriptTest):
    def test_append_floppy(self):
        letter = b'"Sabre";"0";"";"";"GAMES";"GAMES/S/SABRE.st"\r\n"Star";"0";"";"";"GAMES";"GAMES/S/STAR.st"\r\n'
        recent = b'"Old";"0";"100";"";"DEMOS";"MISC/OLD.st"\r\n'
        self.s3 = FakeS3({"db/s.csv": letter, "db/_.csv": recent})
        code, _, _ = self.run_script("append_floppy", "Shogun", "SHOGUN.st", "GAMES")
        self.assertEqual(code, 0)
        self.assertEqual(self.s3.writes, ["db/s.csv.bak", "db/_.csv.bak", "db/s.csv", "db/_.csv"])
        self.assertEqual((self.s3.objects["db/s.csv.bak"], self.s3.objects["db/_.csv.bak"]), (letter, recent))
        rows = {key: list(csv.reader(io.StringIO(self.s3.objects[key].decode()), delimiter=";"))
                for key in ("db/s.csv", "db/_.csv")}
        self.assertEqual([row[0] for row in rows["db/s.csv"]], ["Sabre", "Shogun", "Star"])
        self.assertEqual([row[0] for row in rows["db/_.csv"]], ["Shogun", "Old"])
        self.assertEqual(rows["db/s.csv"][1], rows["db/_.csv"][0])
        self.assertEqual(rows["db/s.csv"][1][3:], ["", "GAMES", "MISC/SHOGUN.st"])
        self.assertIn(b'"Shogun";', self.read("images.log"))

    def test_append_floppy_without_letter_file_writes_nothing(self):
        self.s3 = FakeS3({"db/_.csv": b""})
        code, _, _ = self.run_script("append_floppy", "Shogun", "SHOGUN.st", "GAMES")
        self.assertEqual((code, self.s3.writes), (1, []))

    def test_upload_image(self):
        self.write("NEW.st", b"new")
        code, _, _ = self.run_script("upload_image", "NEW.st", "MISC")
        self.assertEqual((code, self.s3.objects), (0, {"MISC/NEW.st": b"new"}))

    def test_failed_upload_stops_the_job(self):
        self.write("NEW.st", b"new")
        self.s3.upload_file = mock.Mock(side_effect=OSError("no connection"))
        code, _, _ = self.run_script("upload_image", "NEW.st", "MISC")
        self.assertEqual(code, 1)


class ValidateSubmissionTest(ScriptTest):
    def validate(self, **changes):
        fields = {"Filename": "NEW.st", "Name": "New Game", "Category": "GAMES", **changes}
        body = "\r\n\r\n".join(f"{key}: {value}" for key, value in fields.items())
        return self.validate_body(body)

    def validate_body(self, body):
        self.write("output", b"")
        code, _, _ = self.run_script("validate_submission", env={"PR_BODY": body, "GITHUB_OUTPUT": "output"})
        return code, self.read("output").decode()

    def test_valid(self):
        self.write("NEW.st", b"new")
        self.assertEqual(self.validate(), (0, "is_floppy=true\nfilename=NEW.st\ntitle=New Game\ncategory=GAMES\n"))

    def test_not_a_submission(self):
        self.assertEqual(self.validate_body("Only text"), (0, "is_floppy=false\n"))

    def test_refused(self):
        self.write("NEW.st", b"new")
        os.symlink("NEW.st", "LINK.st")
        cases = [("Filename", value) for value in ("", "NONE.st", "LINK.st", "../NEW.st", "-NEW.st", "A B.st", "NEW.zip")]
        cases += [("Name", value) for value in ("", "_x", "/x", "x" * 101)]
        cases += [("Category", value) for value in ("", "games", "TWO WORDS")]
        cases += [(key, value) for key in ("Filename", "Name", "Category") for value in ("$(id)", "`id`", 'A";id;"', "A|id")]
        for key, value in cases:
            with self.subTest(key=key, value=value):
                self.assertEqual(self.validate(**{key: value}), (1, ""))


if __name__ == "__main__":
    unittest.main()
