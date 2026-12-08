from .user_prompt import UserPromptModule
from .questionnaire import QuestionnaireModule
from .transcript import TranscriptModule

MODULES = {m.name: m for m in (UserPromptModule(), QuestionnaireModule(), TranscriptModule())}
