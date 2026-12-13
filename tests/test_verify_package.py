import io
from pathlib import Path
import stat
import sys
import unittest
import zipfile
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "build"))
from verify_package import verify


def source(content):
    return Mock(stat=Mock(return_value=Mock(st_size=len(content))),
                open=Mock(side_effect=lambda *_: io.BytesIO(content)))


def archive(entries):
    result = io.BytesIO()
    with zipfile.ZipFile(result, "w") as zipped:
        for name, content in entries:
            zipped.writestr(name, content)
    result.seek(0)
    return result


class VerifyPackageTests(unittest.TestCase):
    def test_exact_package_passes(self):
        verify(archive([("app.dll", b"app"), ("wwwroot/site.css", b"css")]),
               {"app.dll": source(b"app"), "wwwroot/site.css": source(b"css")})

    def test_changed_missing_and_extra_files_fail(self):
        for entries in ([("app.dll", b"bad")], [], [("app.dll", b"app"), ("extra", b"x")]):
            with self.subTest(entries=entries), self.assertRaises(ValueError):
                verify(archive(entries), {"app.dll": source(b"app")})

    def test_unsafe_and_case_colliding_names_fail(self):
        for name in ("../app.dll", "/app.dll", "folder\\app.dll", "C:app.dll", "CON.txt", "a./app.dll"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                verify(archive([(name, b"app")]), {"app.dll": source(b"app")})
        with self.assertRaises(ValueError):
            verify(archive([("app.dll", b"app"), ("APP.DLL", b"app")]),
                   {"app.dll": source(b"app"), "APP.DLL": source(b"app")})

    def test_symlink_entry_fails(self):
        link = zipfile.ZipInfo("app.dll")
        link.create_system = 3
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        with self.assertRaises(ValueError):
            verify(archive([(link, b"app")]), {"app.dll": source(b"app")})

    def test_bad_zip_crc_fails(self):
        zipped = bytearray(archive([("app.dll", b"app")]).getvalue())
        position = zipped.index(b"app", 30 + len("app.dll"))
        zipped[position] ^= 1
        with self.assertRaises(zipfile.BadZipFile):
            verify(io.BytesIO(zipped), {"app.dll": source(b"app")})

    def test_empty_package_fails(self):
        with self.assertRaises(ValueError):
            verify(archive([]), {})


if __name__ == "__main__":
    unittest.main()
