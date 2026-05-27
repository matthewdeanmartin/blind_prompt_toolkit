# Quick Start

```python
from blind_prompt_kit import FreeTextInput, ChoiceInput, Choice

name = FreeTextInput(prompt="Your name: ").ask()

colour = ChoiceInput(
    prompt="Favourite colour:",
    choices=[Choice("r", "Red"), Choice("g", "Green"), Choice("b", "Blue")],
).ask()

print(f"Hello {name}, you like {colour}.")
```
