import argparse
from pathlib import Path

from advent_tools.gifts import PackageError, package_gifts


def main():
    parser = argparse.ArgumentParser(description="Validate gifts and build the calendar's private assets.")
    parser.add_argument("mode", choices=("demo", "sample", "production"))
    parser.add_argument("--all", action="store_true", help="Open all 24 doors in the local demo.")
    args = parser.parse_args()
    if args.all and args.mode != "demo":
        parser.error("--all is available only in demo mode")

    project = Path.cwd().resolve()
    try:
        output = package_gifts(args.mode, project, all_days=args.all)
    except (PackageError, OSError) as error:
        parser.exit(2, f"Gift packaging failed: {error}\n")
    print(f"Packaged {args.mode} gifts in {output.relative_to(project)}")


if __name__ == "__main__":
    main()
