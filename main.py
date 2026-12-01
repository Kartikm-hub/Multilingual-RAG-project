"""Build and run the local MultiRAG website."""

from __future__ import annotations

import os
import shutil
import socket
import subprocess
import sys
import time
from argparse import ArgumentParser
from contextlib import ExitStack
from pathlib import Path
from urllib.request import urlopen

PROJECT_ROOT = Path(__file__).resolve().parent
HINDI_DIR = PROJECT_ROOT / "data" / "raw" / "hindi"
ENGLISH_DIR = PROJECT_ROOT / "data" / "raw" / "english"


def count_pdfs(directory: Path) -> int:
    if not directory.exists():
        return 0
    return len(list(directory.glob("*.pdf")))


def show_status() -> None:
    print("=" * 64)
    print("Multilingual RAG System for Cross-Lingual Question Answering")
    print("Document folder status")
    print("=" * 64)
    print(f"Hindi PDFs:   {count_pdfs(HINDI_DIR)}  ({HINDI_DIR})")
    print(f"English PDFs: {count_pdfs(ENGLISH_DIR)}  ({ENGLISH_DIR})")
    print()
    print("Launch the Streamlit workspace:")
    print("  python main.py --streamlit")
    print()
    print("Run the Day 1 pipeline:")
    print("  python scripts/process_documents.py")
    print()
    print("Optional synthetic samples (for practice only):")
    print("  python scripts/create_sample_pdfs.py")
    print()
    print("Run tests:")
    print("  pytest -q")
    print("=" * 64)


def stop_process(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def launch_streamlit(api_port, ui_port):
    for port in (api_port, ui_port):
        with socket.socket() as probe:
            try:
                probe.bind(("127.0.0.1", port))
            except OSError as error:
                raise RuntimeError(f"Port {port} is unavailable. Choose another port.") from error

    api_url = f"http://127.0.0.1:{api_port}"
    with ExitStack() as stack:
        backend = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", str(api_port)],
            cwd=PROJECT_ROOT,
        )
        stack.callback(stop_process, backend)
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            if backend.poll() is not None:
                raise RuntimeError("The API exited during startup. Check the server output above.")
            try:
                with urlopen(f"{api_url}/", timeout=1):
                    break
            except OSError:
                time.sleep(0.25)
        else:
            raise RuntimeError("The API did not start within 120 seconds.")

        print(f"Open the MultiRAG workspace at http://127.0.0.1:{ui_port}", flush=True)
        frontend = subprocess.Popen(
            [sys.executable, "-m", "streamlit", "run", "streamlit_app.py", "--server.address", "127.0.0.1",
             "--server.port", str(ui_port), "--server.headless", "true"],
            cwd=PROJECT_ROOT,
            env={**os.environ, "RAG_API_URL": api_url},
        )
        stack.callback(stop_process, frontend)
        return frontend.wait()


def launch_website(port):
    npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    frontend = PROJECT_ROOT / "frontend"
    if npm is None or not (frontend / "node_modules" / "vite").is_dir():
        raise RuntimeError("Install Node.js and run npm ci in the frontend folder before starting the website.")
    build = subprocess.run([npm, "run", "build"], cwd=frontend)
    if build.returncode:
        return build.returncode
    print(f"Open MultiRAG at http://127.0.0.1:{port} once the server starts.", flush=True)
    return subprocess.call(
        [sys.executable, "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=PROJECT_ROOT,
    )


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--streamlit", action="store_true", help="Start the API and the Streamlit frontend")
    parser.add_argument("--status", action="store_true", help="Print the document folder status")
    parser.add_argument("--api-port", type=int, default=8000)
    parser.add_argument("--ui-port", type=int, default=8501)
    args = parser.parse_args()
    if args.status:
        show_status()
        return 0
    if not 1 <= args.api_port <= 65535:
        parser.error("Choose an API port between 1 and 65535.")
    if args.streamlit and (args.api_port == args.ui_port or not 1 <= args.ui_port <= 65535):
        parser.error("Choose two different ports between 1 and 65535.")
    try:
        return launch_streamlit(args.api_port, args.ui_port) if args.streamlit else launch_website(args.api_port)
    except KeyboardInterrupt:
        return 0
    except RuntimeError as error:
        print(error, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
