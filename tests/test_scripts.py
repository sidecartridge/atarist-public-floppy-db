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
import re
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
        letter = b'"sabre";"0";"";"";"GAMES";"GAMES/S/SABRE.st"\r\n"Star";"0";"";"";"GAMES";"GAMES/S/STAR.st"\r\n'
        recent = b'"Old";"0";"100";"";"DEMOS";"MISC/OLD.st"\r\n'
        self.s3 = FakeS3({"db/s.csv": letter, "db/_.csv": recent})
        code, _, _ = self.run_script("append_floppy", "Shogun", "SHOGUN.st", "GAMES")
        self.assertEqual(code, 0)
        self.assertEqual(self.s3.writes, ["db/s.csv.bak", "db/_.csv.bak", "db/s.csv", "db/_.csv"])
        self.assertEqual((self.s3.objects["db/s.csv.bak"], self.s3.objects["db/_.csv.bak"]), (letter, recent))
        rows = {key: list(csv.reader(io.StringIO(self.s3.objects[key].decode()), delimiter=";"))
                for key in ("db/s.csv", "db/_.csv")}
        self.assertEqual([row[0] for row in rows["db/s.csv"]], ["sabre", "Shogun", "Star"])
        self.assertEqual([row[0] for row in rows["db/_.csv"]], ["Shogun", "Old"])
        self.assertEqual(rows["db/s.csv"][1], rows["db/_.csv"][0])
        # The devices need the six fields, the quotes and the date in seconds.
        self.assertRegex(self.s3.objects["db/s.csv"],
                         rb'\r\n"Shogun";"0";"\d{10}";"";"GAMES";"MISC/SHOGUN.st"\r\n')
        self.assertIn(b'"Shogun";', self.read("images.log"))

    def test_append_several_floppies(self):
        self.s3 = FakeS3({"db/s.csv": b"", "db/a.csv": b"", "db/_.csv": b""})
        code, _, _ = self.run_script("append_floppy", "Star", "STAR.st", "GAMES", "Alien", "ALIEN.st", "DEMOS",
                                     "Shogun", "SHOGUN.st", "MUSIC")
        self.assertEqual(code, 0)
        # Each file is saved once, so its backup is the one from before the whole group.
        self.assertEqual(sorted(self.s3.writes), sorted(key + end for key in ("db/s.csv", "db/a.csv", "db/_.csv")
                                                        for end in ("", ".bak")))
        fields = {key: [(row[0], row[4], row[5]) for row in csv.reader(io.StringIO(content.decode()), delimiter=";")]
                  for key, content in self.s3.objects.items() if not key.endswith(".bak")}
        star, alien, shogun = (("Star", "GAMES", "MISC/STAR.st"), ("Alien", "DEMOS", "MISC/ALIEN.st"),
                               ("Shogun", "MUSIC", "MISC/SHOGUN.st"))
        self.assertEqual(fields, {"db/s.csv": [shogun, star], "db/a.csv": [alien], "db/_.csv": [star, alien, shogun]})
        self.assertEqual(self.read("images.log").count(b"\n"), 3)

    def test_whats_new_keeps_the_newest_300(self):
        def rows(numbers):
            return "".join(f'"Star {n}";"0";"{1700000000 + n}";"";"GAMES";"MISC/{n}.st"\r\n' for n in numbers).encode()

        undated = b'"Undated";"0";"";"";"GAMES";"MISC/U.st"\r\n'
        for stored, kept in ((297, 297), (298, 298), (299, 298), (310, 298)):
            with self.subTest(stored=stored):
                letter = rows(range(stored)) + undated
                whatsnew = undated + rows(reversed(range(stored)))
                self.s3 = FakeS3({"db/s.csv": letter, "db/_.csv": whatsnew})
                code, _, _ = self.run_script("append_floppy", "Sun", "SUN.st", "GAMES", "Sea", "SEA.st", "GAMES")
                self.assertEqual(code, 0)
                titles = [row[0] for row in csv.reader(io.StringIO(self.s3.objects["db/_.csv"].decode()), delimiter=";")]
                # The row without a date is the last, and stays only while there is room.
                self.assertEqual(titles, ["Sun", "Sea"] + [f"Star {n}" for n in range(stored - 1, stored - 1 - kept, -1)]
                                 + ["Undated"] * (stored == 297))
                self.assertEqual(self.s3.objects["db/_.csv.bak"], whatsnew)
                # The other lists have no limit.
                self.assertEqual(self.s3.objects["db/s.csv"].count(b"\r\n"), stored + 3)

    def test_repeated_run_completes_what_is_missing(self):
        disks = ("Star", "STAR.st", "GAMES", "Alien", "ALIEN.st", "DEMOS")
        before = {"db/s.csv": b'"Sabre";"0";"";"";"GAMES";"S.st"\r\n', "db/a.csv": b"", "db/_.csv": b""}
        self.s3 = FakeS3(before)
        self.assertEqual(self.run_script("append_floppy", *disks)[0], 0)
        complete, calls = self.s3.objects, len(self.s3.writes)
        for failed in range(calls):
            with self.subTest(failed_write=failed):
                self.s3 = FakeS3(before)
                save = self.s3.put_object

                def put_object(**arguments):
                    if len(self.s3.writes) == failed:
                        raise OSError("no connection")
                    save(**arguments)

                self.s3.put_object = put_object
                with self.assertRaises(OSError):
                    self.run_script("append_floppy", *disks)
                self.s3.put_object = save
                self.assertEqual(self.run_script("append_floppy", *disks)[0], 0)
                without_dates = [{key: re.sub(rb"\d{10}", b"date", content) for key, content in objects.items()}
                                 for objects in (self.s3.objects, complete)]
                self.assertEqual(*without_dates)
        writes = len(self.s3.writes)
        self.assertEqual(self.run_script("append_floppy", *disks)[0], 0)
        self.assertEqual(len(self.s3.writes), writes)

    def test_only_an_equal_entry_is_skipped(self):
        self.s3 = FakeS3({"db/s.csv": b"", "db/_.csv": b""})
        first = ("Star", "STAR.st", "GAMES")
        for disk in (first, ("Star 2", "STAR.st", "GAMES"), ("Star", "OTHER.st", "GAMES"),
                     ("Star", "STAR.st", "DEMOS"), first):
            self.assertEqual(self.run_script("append_floppy", *disk)[0], 0)
        for key in ("db/s.csv", "db/_.csv"):
            self.assertEqual(self.s3.objects[key].count(b"\r\n"), 4)

    def test_append_floppy_with_a_missing_file_writes_nothing(self):
        self.s3 = FakeS3({"db/s.csv": b"", "db/_.csv": b""})
        code, _, _ = self.run_script("append_floppy", "Shogun", "SHOGUN.st", "GAMES", "Alien", "ALIEN.st", "DEMOS")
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
        fields = {"Filename": "NEW.st", "Name": "New Game", "Description": "A game: 100% $new; `é`", "Category": "GAMES",
                  **changes}
        body = "\r\n\r\n".join(f"{key}: {value}" for key, value in fields.items())
        return self.validate_body(body)

    def validate_body(self, body):
        """Returns the exit code, the output for the workflow and the disks."""
        self.write("output", b"")
        self.write("disks", b"")
        code, _, _ = self.run_script("validate_submission",
                                     env={"PR_BODY": body, "GITHUB_OUTPUT": "output", "DISKS_FILE": "disks"})
        return code, self.read("output").decode(), self.read("disks").decode()

    def test_valid(self):
        self.write("NEW.st", b"new")
        self.assertEqual(self.validate(), (0, "is_floppy=true\n", "NEW.st\tNew Game\tGAMES\n"))

    def test_several_disks(self):
        self.write("ONE.st", b"1")
        self.write("TWO.st", b"2")
        one, two = "Filename: ONE.st\nName: One\nDescription: 1\nCategory: GAMES\n", \
            "Filename: TWO.st\nName: Two\nDescription: 2\nCategory: DEMOS\n"
        self.assertEqual(self.validate_body(one + "Text\n" + two),
                         (0, "is_floppy=true\n", "ONE.st\tOne\tGAMES\nTWO.st\tTwo\tDEMOS\n"))
        for body in (one + two.replace("TWO.st", "NONE.st"), one + "Name: Two\nDescription: 2\nCategory: DEMOS\n",
                     "Filename: ONE.st\nName: One\nDescription: 1\n" + two,
                     one.replace("Description: 1\n", "") + two, one + two.replace("Description: 2\n", ""), one + two.replace("DEMOS", ""), one + one,
                     one + two.replace("TWO.st", "one.ST")):
            with self.subTest(body=body):
                self.assertEqual(self.validate_body(body), (1, "", ""))

    def test_messages_say_which_disk(self):
        one, two = "Filename: ONE.st\nName: One\nDescription: 1\nCategory: GAMES\n", \
            "Filename: one.ST\nName: Two\nDescription: 2\nCategory: DEMOS\n"
        for body, text in ((one + two, "one.ST"), (one + two.replace("DEMOS", "demos"), "Disk 2:"),
                           (one + two.replace("Description: 2\n", ""), "Disk 2: Incomplete floppy submission. Missing: Description"),
                           (one + two.replace(": 2", ": A short description of the Floppy Image and what it is about."),
                            "Disk 2: The Description field"),
                           (one.replace("Category", "Description: 1b\nCategory"), "A repeated field starts a new disk")):
            with self.subTest(text):
                _, out, _ = self.run_script("validate_submission", env={"PR_BODY": body})
                self.assertIn(text, out)

    def test_not_a_submission(self):
        for body in ("Only text", "Description: of a change in the code", "Filename:\nName:\nDescription: x\nCategory:"):
            with self.subTest(body=body):
                self.assertEqual(self.validate_body(body), (0, "is_floppy=false\n", ""))

    def test_description_is_only_checked(self):
        self.write("NEW.st", b"new")
        text = "::error::secret ##[error]secret $(id) " + "secret " * 500
        body = f"Filename: NEW.st\nName: New Game\nDescription: {text}\nCategory: GAMES"
        self.assertEqual(self.validate_body(body), (0, "is_floppy=true\n", "NEW.st\tNew Game\tGAMES\n"))
        _, out, err = self.run_script("validate_submission",
                                      env={"PR_BODY": body, "GITHUB_OUTPUT": "output", "DISKS_FILE": "disks"})
        self.assertNotIn("secret", out + err)

    def test_sample_description_of_the_template_is_refused(self):
        self.write("NEW.st", b"new")
        with open(os.path.join(ROOT, "pull_request_template.md"), encoding="utf-8") as f:
            sample = next(line.partition(":")[2].strip() for line in f if line.startswith("Description:"))
        for text in (sample, sample.upper(), "", "  "):
            with self.subTest(text=text):
                self.assertEqual(self.validate(Description=text), (1, "", ""))

    def test_refused(self):
        self.write("NEW.st", b"new")
        os.symlink("NEW.st", "LINK.st")
        cases = [("Filename", value) for value in ("", "NONE.st", "LINK.st", "../NEW.st", "-NEW.st", "A B.st", "NEW.zip")]
        cases += [("Name", value) for value in ("", "_x", "/x", "x" * 101)]
        cases += [("Category", value) for value in ("", "games", "TWO WORDS")]
        cases += [(key, value) for key in ("Filename", "Name", "Category") for value in ("$(id)", "`id`", 'A";id;"', "A|id")]
        for key, value in cases:
            with self.subTest(key=key, value=value):
                self.assertEqual(self.validate(**{key: value}), (1, "", ""))


if __name__ == "__main__":
    unittest.main()
