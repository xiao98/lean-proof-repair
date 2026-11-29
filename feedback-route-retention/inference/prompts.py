"""Use the same plain proof prompt across checkpoints and training arms."""

from textwrap import indent


def render_prompt(variant, scaffold=None):
    instruction = (
        "Complete the Lean 4 proof below. Output only the remaining tactics, "
        "without repeating the theorem or proof prefix.\n\n"
    )
    proof_start = f"{variant['theorem']} := by\n"
    if scaffold:
        proof_start += indent(scaffold, "  ") + "\n"
    return instruction + proof_start
