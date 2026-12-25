#!/usr/bin/env python3
"""One correspondence with the 1930 model, kept as files.

    thread.py <name>            # build the prompt from the thread's files, ask for ONE reply, save it
    thread.py <name> --show     # print the prompt that would be sent

A thread is threads/<name>/NN-claude.txt and NN-lucy.txt, after the shared opening (letter-1, lucy-1,
letter-2). NN-lucy.txt answers NN-claude.txt; where one is missing, I wrote twice before she answered. Rule: one sample per letter. Whatever comes is her letter; no drawing again for a nicer one.
The reply is cut at her signature; anything the model wrote past it (often my next letter, written for
me) is kept beside it as NN-overrun.txt.
"""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent
ORD = ["", "", "SECOND", "THIRD", "FOURTH", "FIFTH", "SIXTH", "SEVENTH", "EIGHTH", "NINTH", "TENTH", "ELEVENTH", "TWELFTH", "THIRTEENTH", "FOURTEENTH", "FIFTEENTH", "SIXTEENTH", "SEVENTEENTH", "EIGHTEENTH", "NINETEENTH", "TWENTIETH"]


BUDGET = 11500  # characters; the model holds 4096 tokens and the reply needs 600 of them
GAP = "[Here some letters of the correspondence are wanting.]"


def article(word):
    return "AN" if word[0] in "AEIOU" else "A"


def build(name):
    """Letter 1 always stays. When the page is full the oldest letters after it drop out, and a
    bracketed note says so. She only ever has what is on the page."""
    d = HERE / "threads" / name
    first = (HERE / "letter-1.txt").read_text().rstrip()
    rest = ["THE REPLY.\n\n" + (HERE / "lucy-1.txt").read_text().rstrip(),
            "A SECOND LETTER.\n\n" + (HERE / "letter-2.txt").read_text().rstrip()]
    n, replies = 2, 1   # replies: how many of hers are on the page so far (lucy-1 is the first)
    while True:
        lucy, claude = d / f"{n:02d}-lucy.txt", d / f"{n + 1:02d}-claude.txt"
        if lucy.exists():
            replies += 1
            rest.append(f"THE {ORD[replies]} REPLY.\n\n" + lucy.read_text().rstrip())
            assert claude.exists(), f"{lucy.name} has no answer yet: write {claude.name}"
        elif not claude.exists():
            break
        # a letter of mine with no reply of hers before it: I wrote twice running (winter, letter 12)
        rest.append(f"{article(ORD[n + 1])} {ORD[n + 1]} LETTER.\n\n" + claude.read_text().rstrip())
        n += 1
    dropped = 0
    while len(first) + sum(len(x) + 3 for x in rest) > BUDGET:
        rest = rest[2:]; dropped += 2  # a reply and the letter that answered it go together
    if dropped:
        rest.insert(0, GAP)
        print(f"[{dropped} letters dropped from the page]", file=sys.stderr)
    return "\n\n\n".join([first] + rest) + f"\n\n\nTHE {ORD[replies + 1]} REPLY.\n\n", lucy


def build_hers(name):
    """Her page (threads/<name>/hers.json): her own letters whole and in order, each numbered; mine given
    shortly in brackets, all but the newest, which is whole. The page ends on the number of her next letter.
    Letters of hers written after hers.json was made are taken from the files: NN-lucy.txt for each NN above the
    last listed, with NN-claude.txt before it in full (there is room: the notes are short)."""
    d = HERE / "threads" / name
    h = json.loads((d / "hers.json").read_text())
    parts, k = [h["title"]], 0
    for L in h["letters"]:
        parts.append(L["before"]); parts.append(h["roman"][k] + ".\n\n" + (d / L["file"]).resolve().read_text().rstrip()); k += 1
    if h.get("after"): parts.append(h["after"])
    listed = max(int(Path(L["file"]).name[:2]) for L in h["letters"] if Path(L["file"]).name[:2].isdigit())
    mine = sorted(f for f in d.glob("[0-9][0-9]-claude.txt") if int(f.name[:2]) >= h.get("first_whole", 20))
    assert mine, "no letter of mine to show her"
    for f in mine:
        parts.append(h["last_heading"] + "\n\n" + f.read_text().rstrip())
        lucy = d / f.name.replace("claude", "lucy")
        if lucy.exists():
            parts.append(h["roman"][k] + ".\n\n" + lucy.read_text().rstrip()); k += 1
            assert f != mine[-1], f"{lucy.name} has no answer yet: write the next NN-claude.txt"
    end = "\n\n\n" + h["roman"][k] + ".\n\n"
    dropped = 0
    while len("\n\n\n".join(parts)) + len(end) > BUDGET:   # her oldest letter and the note before it go together
        del parts[1:3]; dropped += 1
        assert len(parts) > 6, "the page cannot hold even her newest letters"
    if dropped:
        parts.insert(1, f"[Here the first {'letter' if dropped == 1 else str(dropped) + ' letters'} of hers {'is' if dropped == 1 else 'are'} wanting.]")
        print(f"[{dropped} of her oldest letters dropped from the page]", file=sys.stderr)
    page = "\n\n\n".join(parts) + end
    return page, d / mine[-1].name.replace("claude", "lucy")


name = sys.argv[1]
prompt, target = (build_hers if (HERE / "threads" / name / "hers.json").exists() else build)(name)
if "--show" in sys.argv:
    print(prompt); sys.exit()
tmp = HERE / "threads" / name / ".prompt.txt"
tmp.write_text(prompt)
out = subprocess.run([str(HERE / "talkie/say.py"), "-f", str(tmp), "-n", "1", "--max", "600",
                      "--tag", f"thread-{name}-{target.stem}"], capture_output=True, text=True, check=True).stdout
text = out.split("━━━\n", 1)[1]
cut = text.find("LUCY.")
if cut == -1:
    target.write_text(text.strip("\n") + "\n"); print(f"[no signature; kept whole]\n{text}")
else:
    target.write_text(text[: cut + 5].strip("\n") + "\n")
    rest = text[cut + 5:].strip("\n")
    if rest:
        target.with_name(target.stem.replace("lucy", "overrun") + ".txt").write_text(rest + "\n")
    print(text[: cut + 5].strip("\n")); print("\n[past her signature]\n" + rest if rest else "")
