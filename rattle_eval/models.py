"""Ways to ask a model. Each is a function from a list of messages to a reply."""
import json
import shlex
import shutil
import subprocess
import urllib.error
import urllib.request


class NeedsConsent(Exception):
    """Asking this model may cost money, and nobody said that it may."""


def post(url, body):
    request = urllib.request.Request(url, body, {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=900) as reply:
            return reply.read()
    except urllib.error.HTTPError:
        raise
    except urllib.error.URLError:
        # WSL can't reach a server that listens only on Windows' own address, but a Windows program can.
        if not shutil.which("curl.exe"):
            raise
        return subprocess.run(["curl.exe", "-sS", "--fail", "-m", "900", "-H", "Content-Type: application/json", "--data-binary", "@-", url],
                              input=body, capture_output=True, check=True).stdout


# How much text a local model gets to see, in tokens. Rattle's documents take most of it.
CONTEXT = {"none": 8192, "skills": 24576, "full": 40960}


def ollama(name, seed=0, temperature=0.0, context=8192, url="http://127.0.0.1:11434"):
    """A free model that runs on this computer. `NAME@no-think` turns off the reasoning that some models write first."""
    name, _, mode = name.partition("@")
    if mode not in ("", "no-think"):
        raise ValueError(f"unknown mode {mode}. Only no-think is one.")
    thinking = {"think": False} if mode else {}
    def ask(messages):
        # Without `truncate`, a prompt that is too long would lose its start, and nobody would know.
        body = {"model": name, "messages": messages, "stream": False, "truncate": False, **thinking,
                "options": {"seed": seed, "temperature": temperature, "num_ctx": context, "num_predict": 1500}}
        return json.loads(post(f"{url}/api/chat", json.dumps(body).encode()))["message"]["content"]
    return ask


def command(line):
    """Any program that reads a prompt from its input and prints a reply, such as a vendor's command line tool."""
    def ask(messages):
        prompt = "\n\n".join(f"[{m['role']}]\n{m['content']}" for m in messages) if len(messages) > 1 else messages[0]["content"]
        return subprocess.run(shlex.split(line), input=prompt, capture_output=True, text=True, encoding="utf-8", check=True, timeout=900).stdout
    return ask


def scripted(task, kinds):
    """Replays stored answers, to test the harness itself."""
    def reply(answer):
        parts = {"body": answer.body, "invariants": answer.invariants, "proofs": answer.proofs}
        return "\n".join(f"<{name}>\n{text}\n</{name}>" for name, text in parts.items() if text)

    replies = [reply(getattr(task, kind)()) for kind in kinds]

    def ask(messages):
        return replies[min(len(messages) // 2, len(replies) - 1)]
    return ask


def open_model(spec, task, seed=0, allow_paid=False, docs="none", budget=None):
    kind, _, rest = spec.partition(":")
    if kind == "ollama":
        # The first sample is the model's best guess, and later ones vary.
        return ollama(rest, seed, 0.0 if seed == 0 else 0.7, CONTEXT[docs])
    if kind == "command":
        if not allow_paid:
            raise NeedsConsent(f"`{rest}` may cost money. Add --allow-paid if that is fine.")
        return command(rest)
    if kind == "claude":
        if not allow_paid:
            raise NeedsConsent(f"`{rest}` costs money. Add --allow-paid if that is fine.")
        from . import paid
        return paid.claude(rest, budget)
    if kind == "scripted":
        return scripted(task, rest.split(","))
    raise ValueError(f"unknown model {spec}. Use ollama:NAME, claude:MODEL:EFFORT, command:LINE or scripted:broken,reference")
