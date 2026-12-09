import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
CONTEXT_DOCKERFILE_DIR = REPO_ROOT / "images/web-context"

WEB_FILES = [
    "Dockerfile",
    "src/page.tsx",
    "branding/logo.svg",
    "branding/colours.css",
    ".env",
    ".env.example",
    ".env.local",
    ".git/HEAD",
    "node_modules/next/package.json",
    ".next/build-manifest.json",
    "nested/.env",
    "nested/node_modules/left-pad/index.js",
]

STACK_BRANDING_FILES = {
    "colours.css": "stack colours",
    "favicon.ico": "stack favicon",
}


def buildx_available():
    if shutil.which("docker") is None:
        return False
    return subprocess.run(["docker", "buildx", "version"], capture_output=True).returncode == 0


def write_files(root, files):
    for relative, content in files.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)


def exported_paths(root):
    return {str(path.relative_to(root)) for path in root.rglob("*") if path.is_file()}


@unittest.skipUnless(buildx_available(), "docker buildx is not available")
class WebBuildContext(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = pathlib.Path(cls.tmp.name)
        web_dir = root / "web"
        branding_dir = root / "branding"
        cls.output_dir = root / "out"

        write_files(web_dir, {relative: f"web {relative}" for relative in WEB_FILES})
        write_files(branding_dir, STACK_BRANDING_FILES)

        cls.build = subprocess.run(
            [
                "docker", "buildx", "build",
                "--file", str(CONTEXT_DOCKERFILE_DIR / "Dockerfile"),
                "--build-context", f"web={web_dir}",
                "--build-context", f"branding={branding_dir}",
                "--output", f"type=local,dest={cls.output_dir}",
                str(CONTEXT_DOCKERFILE_DIR),
            ],
            capture_output=True,
            text=True,
        )
        cls.paths = exported_paths(cls.output_dir) if cls.output_dir.exists() else set()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_build_succeeds(self):
        self.assertEqual(self.build.returncode, 0, self.build.stderr)

    def test_leaves_out_env_files_at_any_depth(self):
        self.assertFalse({".env", ".env.example", ".env.local", "nested/.env"} & self.paths)

    def test_leaves_out_git_and_build_artefacts_at_any_depth(self):
        excluded = {".git", ".next", "node_modules"}
        leaked = {path for path in self.paths if excluded & set(path.split("/"))}
        self.assertEqual(leaked, set())

    def test_keeps_the_web_source(self):
        self.assertTrue({"Dockerfile", "src/page.tsx"} <= self.paths)

    def test_stack_branding_overrides_the_web_branding(self):
        self.assertEqual((self.output_dir / "branding/colours.css").read_text(), "stack colours")
        self.assertEqual((self.output_dir / "branding/favicon.ico").read_text(), "stack favicon")

    def test_web_branding_fills_in_what_the_stack_leaves_out(self):
        self.assertEqual((self.output_dir / "branding/logo.svg").read_text(), "web branding/logo.svg")


if __name__ == "__main__":
    unittest.main()
