"""Whether this Python environment may download a model of Hugging Face whose conditions must be accepted first.

Run by hub_access.py with the Python of a voice engine (its own environment, on Windows or behind WSL): the sign-in to
Hugging Face is kept there, by the `huggingface_hub` package, not in the settings of dl-sub-dub. A standalone program:
it reads one line of JSON on its standard input and answers one line of JSON on its standard output.

    {"repo": "kyutai/pocket-tts"}                    → {"state": "ready" | "signed_out" | "terms" | "offline" | "no_library", "detail": "…"}
    {"repo": "…", "token": "hf_…"}                   the token is given to `huggingface_hub.login` first (kept in its
                                                     own folder, ~/.cache/huggingface), then the same answer;
                                                     "bad_token" when Hugging Face refuses it

The token comes by the standard input, never by the command line (which other programs of the machine can read), and
is never written in an answer.
"""
import contextlib
import json
import sys


def state_of(hub, repo: str) -> tuple[str, str]:
    """("ready", "") when the account signed in here may download `repo`; otherwise what is missing, and why."""
    from huggingface_hub.errors import GatedRepoError, HfHubHTTPError

    token = hub.get_token()
    if not token:
        return "signed_out", ""
    try:
        hub.HfApi().auth_check(repo, token=token)
    except GatedRepoError:
        return "terms", ""
    except HfHubHTTPError as e:
        refused = getattr(getattr(e, "response", None), "status_code", 0) == 401     # a token deleted or expired
        return ("signed_out" if refused else "offline"), type(e).__name__
    except Exception as e:                      # noqa: BLE001 (no network, a proxy, a DNS: said, never a crash)
        return "offline", type(e).__name__
    return "ready", ""


def answer(job: dict) -> dict:
    try:
        import huggingface_hub as hub
    except ImportError:
        return {"state": "no_library", "detail": ""}
    token = str(job.get("token") or "").strip()
    with contextlib.redirect_stdout(sys.stderr):        # what the library prints is not our answer
        if token:
            try:
                hub.login(token=token, add_to_git_credential=False)
            except Exception as e:                  # noqa: BLE001 (refused, or no network: the token is not kept)
                return {"state": "bad_token", "detail": type(e).__name__}
        state, detail = state_of(hub, str(job.get("repo") or ""))
    return {"state": state, "detail": detail}


def main():
    try:
        job = json.loads(sys.stdin.readline() or "{}")
    except ValueError:
        job = {}
    print(json.dumps(answer(job)), flush=True)


if __name__ == "__main__":
    main()
