"""A throwaway Docker container that holds one copy of one repo.

The agent's tools only ever act inside it. It has no network, no credentials,
no access to the host's files, and limits on memory, processes and time.
"""

import io
import subprocess
import tarfile
from pathlib import Path

IMAGE = "tiny-coding-agent"
ROOT = Path(__file__).resolve().parent.parent


class SandboxError(Exception):
    """The sandbox itself broke. Not the same as a command failing inside it."""


def build_image():
    subprocess.run(["docker", "build", "-q", "-t", IMAGE, "-f", str(ROOT / "Dockerfile"),
                    str(ROOT / "tiny_agent")], check=True, stdout=subprocess.DEVNULL)


class Sandbox:
    def __init__(self, files):
        """files: {"path/inside/work.py": "content"}"""
        started = subprocess.run(
            ["docker", "run", "-d", "--rm", "--init", "--network", "none",
             "--memory", "512m", "--cpus", "1", "--pids-limit", "128",
             "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
             "--read-only", "--user", "1000:1000",
             "--tmpfs", "/work:uid=1000,gid=1000,size=64m",
             "--tmpfs", "/tmp:uid=1000,gid=1000,size=64m",
             IMAGE, "sleep", "3600"], capture_output=True, text=True)
        if started.returncode:
            raise SandboxError(started.stderr.strip())
        self.id = started.stdout.strip()
        try:
            self.write(files)
        except BaseException:
            self.close()
            raise

    def write(self, files):
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w") as tar:
            for name, text in files.items():
                data = text.encode()
                info = tarfile.TarInfo(name)
                info.size, info.mode, info.uid, info.gid = len(data), 0o644, 1000, 1000
                tar.addfile(info, io.BytesIO(data))
        code, output = self.run(["tar", "x", "-C", "/work"], stdin=buffer.getvalue())
        if code:
            raise SandboxError(f"could not copy files in: {output}")

    def run(self, command, stdin=b"", timeout=30):
        """Run a command in /work. Returns (exit code, output). 124 means timed out."""
        try:
            done = subprocess.run(
                ["docker", "exec", "-i", self.id, "timeout", "-k", "2", str(timeout), *command],
                input=stdin, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout + 15)
        except subprocess.TimeoutExpired as e:
            raise SandboxError("the container stopped responding") from e
        # `timeout` reports 137 instead of 124 when it has to kill the process.
        code = 124 if done.returncode == 137 else done.returncode
        return code, done.stdout.decode(errors="replace")

    def close(self):
        subprocess.run(["docker", "rm", "-f", self.id], capture_output=True)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
