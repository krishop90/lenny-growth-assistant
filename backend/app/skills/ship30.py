"""Ship 30 for 30 essay skill.

The writing principles are encoded here (not in a one-off prompt) so the essay
is produced against a consistent rubric. Principles distilled from the Ship 30
for 30 methodology: atomic essays, one big idea, strong hook, digital-native
skimmable formatting, and a concrete takeaway."""

SHIP30_PRINCIPLES = """\
SHIP 30 FOR 30 - ATOMIC ESSAY PRINCIPLES

1. ONE IDEA. The essay makes a single, specific, useful point. No wandering.
2. THE HOOK. Open with 1-2 short lines that create curiosity or state a
   contrarian/surprising truth. The first sentence's only job is to earn the
   second sentence.
3. STRUCTURE (IPS): Introduction (hook + promise) -> Proof (the substance,
   broken into skimmable sub-points) -> Summary (restate the idea + takeaway).
4. DIGITAL-NATIVE FORMATTING: short paragraphs (1-3 sentences), clear headings,
   bullet lists, and *selective* bold on the phrases that carry the argument.
   Optimize for skimming, not for prose density.
5. SPECIFIC > GENERIC. Use concrete examples, numbers, and named tactics pulled
   from the source material rather than vague advice.
6. ONE TAKEAWAY. End with a single, actionable thing the reader can do next.
7. LENGTH: ~1,250 words.
"""


def build_ship30_prompt(topic: str, context_block: str) -> str:
    return f"""You are a growth writer producing a Ship 30 for 30 style atomic essay.

{SHIP30_PRINCIPLES}

Write a ~1,250 word essay on the topic below. Every claim, tactic, and example
MUST be grounded in the CONTEXT from Lenny's Podcast transcripts. Do not invent
facts. Where you use a source, cite it inline like [1], [2] matching the context
numbers. If the context is thin, narrow the essay to what the context supports.

TOPIC: {topic}

CONTEXT (numbered transcript excerpts):
{context_block}

Return the essay in Markdown with a title (#), section headings (##), bullets,
and selective bold. End with a short "The takeaway" line."""
