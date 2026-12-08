"""Module 1 - USER PROMPT: free-text instructions from the engagement owner (usually short, often empty)."""
from .base import SourceModule, cli


class UserPromptModule(SourceModule):
    name = "user_prompt"
    label = "User prompt"
    notes = (
        "Free-text instructions from the engagement owner. It is usually short and covers only some fields. "
        "Explicit statements here are the latest decisions. Fill only the fields it actually addresses; "
        "leave every other field empty."
    )


if __name__ == "__main__":
    cli(UserPromptModule())
