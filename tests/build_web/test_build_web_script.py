import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
NAME_TOO_LONG_FOR_USTAR = "A" * 150


def buildx_available():
    if shutil.which("docker") is None:
        return False
    return subprocess.run(["docker", "buildx", "version"], capture_output=True).returncode == 0


def copy_from_repo(fake_root, relative):
    target = fake_root / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(REPO_ROOT / relative, target)


@unittest.skipUnless(buildx_available(), "docker buildx is not available")
class BuildWebScript(unittest.TestCase):
    def test_builds_when_the_first_context_entry_needs_an_extended_tar_header(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_root = pathlib.Path(tmp)
            copy_from_repo(fake_root, "scripts/build-web.sh")
            copy_from_repo(fake_root, "images/web-context/Dockerfile")

            web_dir = fake_root / "services/web"
            web_dir.mkdir(parents=True)
            (web_dir / "Dockerfile").write_text("FROM scratch\nCOPY . /\n")
            (web_dir / NAME_TOO_LONG_FOR_USTAR).write_text("web source")
            (fake_root / "customisations/web/branding").mkdir(parents=True)

            output_dir = fake_root / "out"
            build = subprocess.run(
                [
                    str(fake_root / "scripts/build-web.sh"),
                    "build-web-test:local",
                    "--output", f"type=local,dest={output_dir}",
                ],
                capture_output=True,
                text=True,
            )

            self.assertEqual(build.returncode, 0, build.stderr)
            self.assertEqual((output_dir / NAME_TOO_LONG_FOR_USTAR).read_text(), "web source")


if __name__ == "__main__":
    unittest.main()
