"""Company-name matching (Phase 5).

Pure text helpers, kept out of the provider layer on purpose: both the RSS
provider (filtering a market-wide feed down to one company) and the analyser
(deciding whether an article is about the company or merely mentions it) need
them, and neither should have to import a provider - and with it pandas and
httpx - to ask whether a headline names a company.
"""

from typing import Dict, List, Optional, Sequence

#: Words too generic to establish that an article is about one company rather
#: than its sector. "Bank" cannot identify a bank.
STOPWORDS = {
    "limited", "ltd", "india", "indian", "company", "corporation", "corp",
    "industries", "enterprises", "holdings", "group", "the", "and", "of", "co",
    "services", "technologies", "systems", "international", "bank", "finance",
    "financial", "motors", "steel", "power", "energy", "pharma", "labs",
    "products", "solutions", "ventures", "projects", "infra",
}


def company_tokens(symbol: str, company_name: Optional[str]) -> List[str]:
    """Distinctive tokens that make an article about this company."""
    tokens: List[str] = []
    bare = symbol.split(".")[0].strip().lower()
    if len(bare) >= 3:
        tokens.append(bare)
    for word in (company_name or "").lower().replace("-", " ").replace(".", " ").split():
        cleaned = "".join(ch for ch in word if ch.isalnum())
        if len(cleaned) >= 4 and cleaned not in STOPWORDS:
            tokens.append(cleaned)
    seen: Dict[str, None] = {}
    for token in tokens:
        seen.setdefault(token, None)
    return list(seen)


def is_relevant(text: str, tokens: Sequence[str]) -> bool:
    """A feed is market-wide; an article counts only if it names the company."""
    if not tokens:
        return False
    haystack = text.lower()
    words = {"".join(ch for ch in w if ch.isalnum()) for w in haystack.split()}
    return any(token in words or token in haystack for token in tokens)
