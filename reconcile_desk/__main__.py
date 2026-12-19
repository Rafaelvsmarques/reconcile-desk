import argparse
import json
import sys
from .core import (ReconcileError, load_transactions, load_reviews, reconcile,
                   report_csv, reviews_csv, summarize, save_outputs)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Compare two synthetic transaction CSV datasets using exact matching.")
    parser.add_argument("left", help="Left transaction CSV.")
    parser.add_argument("right", help="Right transaction CSV.")
    parser.add_argument("--reviews", help="Optional manual review decisions CSV.")
    parser.add_argument("--output", help="New reconciliation CSV; stdout if omitted.")
    parser.add_argument("--summary", help="New summary JSON.")
    parser.add_argument("--review-template", help="New exception review CSV for manual assessment.")
    args = parser.parse_args(argv)
    try:
        rows = reconcile(load_transactions(args.left), load_transactions(args.right),
                         load_reviews(args.reviews) if args.reviews else None)
        exported = report_csv(rows)
        outputs = []
        if args.output:
            outputs.append((args.output, exported, ".csv"))
        if args.summary:
            outputs.append((args.summary, json.dumps(summarize(rows), indent=2) + "\n", ".json"))
        if args.review_template:
            outputs.append((args.review_template, reviews_csv(rows), ".csv"))
        save_outputs(outputs)
        if not args.output:
            print(exported, end="")
        else:
            print(json.dumps(summarize(rows), indent=2))
    except (ReconcileError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    return 0
if __name__ == "__main__":
    raise SystemExit(main())
