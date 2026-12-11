import re

class CitationError(Exception):
    """Raised when an answer contains citations that are not in the retrieved set."""
    def __init__(self, invalid_citations):
        self.invalid_citations = invalid_citations
        super().__init__(f"Invalid citations found: {invalid_citations}")

CITATION_FIX = (
    "Some of your citations were not in the provided sources. "
    "Rewrite the answer using only the [title#chunk] tags that appear in the sources, "
    "or say the sources don't contain the answer."
)
OUTER = r"\[([^\[\]]*#\d+[^\[\]]*)\]"
PIECE = r"\s*(.+?#\d+)\s*(?:[,;]\s*|$)"
EMAIL  = r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"
PHONE  = r"\+?\d{1,3}[\s.-]?\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}\b"
SECRET = r"\b(?:sk-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16})\b"

def redact_pii(text:str) -> tuple[str, list[str]]:
    patterns = {"EMAIL": EMAIL, "PHONE": PHONE, "SECRET": SECRET}
    found_pii = []
    for pattern_name, pattern in patterns.items():
        text, count = re.subn(pattern, f"[{pattern_name}]", text)
        if count > 0:
            found_pii.append(pattern_name)
    return text, found_pii

def find_invalid_citations(answer:str, retrieved: set[str]) -> list[str]:
    """
    Given an answer string and a set of retrieved citations, find any citations in the answer that are not in the retrieved set.
    Citations are expected to be in the format [title#chunk]. Combined tags ([a#1, b#2]) are accepted, and that retrieved holds bare keys (title#chunk, no brackets).
    """
    invalid_citations = []
    for inner in re.findall(OUTER, answer):
        for piece in re.findall(PIECE, inner):
            if piece not in retrieved:
                invalid_citations.append(piece)
    return list(dict.fromkeys(invalid_citations))

def fmt(r) -> str:
    return f"[{cite_key(r)}] {r['text']}"

def cite_key(r) -> str:
    return f"{r['meta']['title']}#{r['meta']['chunk']}"

if __name__ == "__main__":
    # R = {"survey#28", "survey#31", "Attention, Please#3"}
    # print(find_invalid_citations("A [survey#28].", R))                       # expect []
    # print(find_invalid_citations("B [survey#28, survey#31].", R))            # expect []
    # print(find_invalid_citations("C [Attention, Please#3].", R))             # expect []
    # print(find_invalid_citations("D [survey#999] and [survey#999].", R))     # expect ['survey#999']   (deduped)
    # print(find_invalid_citations("E [survey#28; fake#1].", R))               # expect ['fake#1']
    # print(find_invalid_citations("F see [note] and [1].", R))                # expect []
    print(redact_pii("Contact jane.doe@uni.edu for data.")) # expect: Contact [EMAIL] for data.
    print(redact_pii("Call +1 416-555-0199 now.")) # expect: Call [PHONE] now.
    print(redact_pii("key: sk-ant-abc123def456ghi789jkl0")) # expect: key: [SECRET]
    print(redact_pii("See 2502.06975 [survey#11] (2024).")) # expect: See 2502.06975 [survey#11] (2024).
    print(redact_pii("Vaswani et al. proposed attention.")) # expect: Vaswani et al. proposed attention.
    print(redact_pii("Contact jane.doe@uni.edu for data. Call +1 416-555-0199 now. key: sk-ant-abc123def456ghi789jkl0")) # expect: Contact [EMAIL] for data. Call [PHONE] now. key: [SECRET]