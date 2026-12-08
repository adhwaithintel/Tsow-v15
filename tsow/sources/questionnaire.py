"""Module 2 - QUESTIONNAIRE: technical form filled in by the ISV (PDF or PPTX, 1-2 pages)."""
from .base import SourceModule, cli


class QuestionnaireModule(SourceModule):
    name = "questionnaire"
    label = "Questionnaire"
    use_aliases = True
    notes = (
        "A technical form completed by the ISV: 'Label: value' lines, sometimes with Training and Inference columns. "
        "Distinguish current customer hardware/software from Intel target hardware/software using the field labels and surrounding context. "
        "Do not assume that all Training/Inference entries are current or that they are Intel targets. The form rarely names Intel contacts, Intel hardware, targets or "
        "dependencies; leave those empty unless the form states them. Use the 'Form labels' in the field guide to match "
        "form labels to fields."
    )


if __name__ == "__main__":
    cli(QuestionnaireModule())
