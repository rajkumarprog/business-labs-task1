"""Meeting to Scope of Work (Business Labs, Task 3). Needs the Knowledge Brain (Task 1) on BRAIN_URL.

    python run.py                          run the two sample projects and start the review screen on :8200
    python run.py scope NAME FILE [FILE]   turn one or more transcripts (in meeting order) into scope, estimate, proposal
    python run.py approve NAME --by YOU    a human approves; only then is the client copy written
    python run.py eval                     run the eval cases, write evals/results.md
"""

from __future__ import annotations

import argparse
from pathlib import Path

from scope.pipeline import approve, run

ROOT = Path(__file__).resolve().parent
SAMPLES = {
    "vet-directory-spain": ["transcripts/vet_meeting1.txt", "transcripts/vet_meeting2_followup.txt"],
    "dental-association": ["transcripts/dental_meeting1.txt"],
}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd")
    s = sub.add_parser("scope")
    s.add_argument("name")
    s.add_argument("files", nargs="+")
    a = sub.add_parser("approve")
    a.add_argument("name")
    a.add_argument("--by", required=True, help="who approved it")
    sub.add_parser("eval")
    args = p.parse_args()

    if args.cmd == "scope":
        print("Written to", run(args.name, [Path(f) for f in args.files]))
    elif args.cmd == "approve":
        print("Client copy:", approve(args.name, args.by))
    elif args.cmd == "eval":
        from evals.run_evals import main as run_evals
        run_evals()
    else:
        for name, files in SAMPLES.items():
            print("Written to", run(name, [ROOT / f for f in files]))
        import uvicorn

        from scope.web import app
        print("Review screen: http://127.0.0.1:8200")
        uvicorn.run(app, host="127.0.0.1", port=8200)


if __name__ == "__main__":
    main()
