"""A model that costs money, asked through its maker's SDK, with a limit that no request can pass.

It's the only part that needs a package (`pip install anthropic`), and only when it's used.
"""
from .models import NeedsConsent

# The most that a model may write in one try, its reasoning included.
MOST_WRITTEN = 32_000
# Writing the documents to the cache costs a quarter more than reading them once.
CACHE_WRITE = 1.25


class LimitReached(Exception):
    """The next request could cost more than what is left."""


class Budget:
    """Counts dollars. Prices are for a million tokens."""

    def __init__(self, limit, price_in, price_out, price_cached=None):
        self.limit, self.price_in, self.price_out, self.spent = limit, price_in, price_out, 0.0
        self.price_cached = price_in if price_cached is None else price_cached

    def allow(self, characters, written_before=0):
        """Stops before a request if its most expensive outcome doesn't fit. No text here has fewer than 2 characters for each token."""
        worst = ((characters / 2 + written_before) * self.price_in * CACHE_WRITE + MOST_WRITTEN * self.price_out) / 1e6
        if self.spent + worst > self.limit:
            raise LimitReached(f"${self.spent:.2f} is spent, and the next request could cost up to ${worst:.2f}. The limit is ${self.limit:.2f}.")

    def add(self, fresh, cache_write, cache_read, written):
        dollars = ((fresh + cache_write * CACHE_WRITE) * self.price_in + cache_read * self.price_cached + written * self.price_out) / 1e6
        self.spent += dollars
        return dollars


def blocks(text):
    """Marks Rattle's documents, which start every first message, so that later requests read them from the cache."""
    end = text.rfind("</document>\n\n") + len("</document>\n\n")
    if "</document>\n\n" not in text:
        return text
    return [{"type": "text", "text": text[:end], "cache_control": {"type": "ephemeral"}}, {"type": "text", "text": text[end:]}]


def claude(spec, budget, client=None):
    """`MODEL` or `MODEL:EFFORT`. No other model steps in if this one declines, since the result would be about that one."""
    if budget is None:
        raise NeedsConsent("A paid model needs --max-dollars, and its prices in --input and --output.")
    if client is None:
        import anthropic
        client = anthropic.Anthropic()
    model, _, effort = spec.partition(":")
    # What the model really sent, with its reasoning. It has to get that back unchanged when it tries again.
    sent, written = [], []

    def ask(messages):
        answers = iter(sent)
        history = [{"role": "assistant", "content": next(answers)} if m["role"] == "assistant" else {"role": "user", "content": blocks(m["content"])} for m in messages]
        budget.allow(sum(len(m["content"]) for m in messages), sum(written))
        with client.messages.stream(model=model, max_tokens=MOST_WRITTEN, output_config={"effort": effort or "medium"}, messages=history) as stream:
            message = stream.get_final_message()
        used = message.usage
        counts = {"fresh": used.input_tokens, "cache_write": used.cache_creation_input_tokens or 0, "cache_read": used.cache_read_input_tokens or 0, "written": used.output_tokens}
        ask.usage = counts | {"dollars": round(budget.add(**counts), 6), "stop": message.stop_reason, "model": message.model}
        written.append(used.output_tokens)
        text = "".join(b.text for b in message.content if b.type == "text")
        # A reply that was cut off or declined can have no text, and then there's nothing to send back.
        sent.append(message.content if text else "(no answer)")
        return text
    return ask
