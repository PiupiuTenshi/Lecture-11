import argparse

from auth import issue, secret_from_env


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Issue a local lab token.")
    parser.add_argument("subject")
    args = parser.parse_args()
    if not args.subject.strip():
        parser.error("subject must not be blank")
    print(issue(secret_from_env(), args.subject))
