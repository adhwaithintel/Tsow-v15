"""Module 3 - TRANSCRIPT: whole meeting transcript (TXT or PDF). Sent in one call, not chunked."""
from .base import SourceModule, cli


class TranscriptModule(SourceModule):
    name = "transcript"
    label = "Meeting transcript"
    notes = (
        "A meeting transcript. Each turn starts with a speaker name and a timestamp. Speech-to-text may misspell names; "
        "copy names as they appear. People are Intel or ISV staff only if the conversation says so. "
        "Separate agreed decisions from ideas, questions and proposals; if a point is changed later, use the later statement. "
        "Do not treat small talk as evidence."
    )


if __name__ == "__main__":
    cli(TranscriptModule())
