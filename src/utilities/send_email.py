import argparse

import mlflow

from agent.graph import run_triage
from agent.state import TriageState
from utilities.mailpit import ADDRESSES, wait_for_message, wait_for_routing

from utilities.samples import SAMPLES, send_sample, submit_to_central


def main() -> None:
    parser = argparse.ArgumentParser(description="Route one central inbox email to a team or manual review.")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("message_id", nargs="?", help="Mailpit ID, or omit for the newest pending email")
    source.add_argument(
        "--sample",
        nargs="?",
        const="help",
        choices=SAMPLES,
        help="Send a sample email and wait for the agent to route it. Defaults to the plain complaint.",
    )
    args = parser.parse_args()

    if args.sample:
        rfc_message_id = send_sample(SAMPLES[args.sample])
        original = wait_for_message("central", rfc_message_id)
        mailbox, routed = wait_for_routing(rfc_message_id, timeout=330)
        print_routing(original["ID"], mailbox, routed["ID"])
        return

    state: TriageState = {}
    if args.message_id:
        state["message_id"] = args.message_id

    result = run_triage(state)
    if "forwarded_id" not in result:
        print("No central inbox emails are awaiting routing.")
        return

    print_routing(result["message_id"], result["team"], result["forwarded_id"])
    print(f"MLflow trace: {mlflow.get_last_active_trace_id()}")


def print_routing(message_id: str, mailbox: str, forwarded_id: str) -> None:
    print(f"Routed {message_id} to {ADDRESSES[mailbox]} (Mailpit ID {forwarded_id}).")


if __name__ == "__main__":
    main()
