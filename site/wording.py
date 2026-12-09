"""Reader-facing wording.

The research records use "evidence" and "provenance" as working terms. Sharif
asked (Dec 8) that readers never see those words, so pages are rewritten at
render time and the research files keep their original text.
"""
import re

# Ordered: specific phrases first, then general patterns.
RULES = [
    # File names of research receipts are not useful to readers.
    (r' ?\(full upstream file hash recorded in excerpt-provenance\.json\)', ''),
    (r' ?Current-header hash is recorded in latest-header-provenance\.json\.', ''),
    (r'research/spot-check-evidence/[\w.-]+(?: and [\w.-]+\.py)?', 'the published inventory files'),
    (r'First-party project evidence', 'First-party project source'),
    (r'provenance-only modules', 'modules kept only for source history'),
    (r'that provenance is', 'that origin is'),
    (r'\b(mirror|crate|test|source) provenance\b', r'\1 origin'),
    (r'\bprovenance\b', 'origin'),
    (r'These are evidence of activity', 'These show activity'),
    (r'No evidence reviewed establishes', 'Nothing reviewed establishes'),
    (r'the evidence reviewed does not', 'what was reviewed does not'),
    (r'no direct evidence inspected identifies', 'nothing inspected directly identifies'),
    (r'in the reviewed evidence', 'in the reviewed sources'),
    (r'Name-level evidence does not', 'Name matches do not'),
    (r'Recognition is source evidence', 'Recognition is source-level'),
    (r'that is its own evidence, not', 'that is its own result, not'),
    (r'reflect that narrow evidence', 'reflect that narrow search'),
    (r'are partial evidence, not', 'are partial support, not'),
    (r'is project evidence, not', 'is the project’s own result, not'),
    (r'retain missing evidence', 'retain missing data'),
    (r'suite-level evidence', 'suite-level results'),
    (r'built from word evidence', 'built from word statistics'),
    (r'concrete implementation evidence', 'concrete implementation'),
    (r'concrete project evidence', 'concrete project material'),
    (r'downstream evidence', 'downstream use'),
    (r'server-related evidence', 'server-related sources'),
    (r'limited scope evidence', 'limited scope information'),
    (r'stated scope and limited evidence', 'stated scope and limits'),
    (r'goal and evidence methodology', 'goal and test methodology'),
    (r'count evidence of', 'count'),
    (r'Count each equally for evidence of', 'Count each equally toward'),
    (r'asks about evidence comparing', 'asks about research comparing'),
    (r'(published|documented) evidence is limited', r'\1 results are limited'),
    (r'release[- ]readiness evidence', 'release-readiness proof'),
    (r'not evidence by itself of', 'not proof by itself of'),
    (r'\bnot evidence\b', 'not proof'),
    (r'rather than evidence of', 'rather than proof of'),
    (r'\bor evidence of\b', 'or proof of'),
    (r'\b(compatibility|interoperability|test|differential|parity) evidence\b', r'\1 results'),
    (r'\bEvidence\b', 'Sources'),
    (r'\bevidence\b', 'sources'),
]
RULES = [(re.compile(a), b) for a, b in RULES]
WORDS = re.compile(r'(?i)evidence|provenance')


def plain(text):
    if not WORDS.search(text):
        return text
    for pattern, repl in RULES:
        text = pattern.sub(repl, text)
    return text


_TEXT = re.compile(r'(<script\b.*?</script>|<style\b.*?</style>|<[^>]+>)|([^<]+)', re.S)
_ATTR = re.compile(r'\b(title|alt|aria-label|content)="([^"]*)"')


def plain_html(html):
    """Rewrite visible text and reader-facing attributes; leave markup, URLs and scripts alone."""
    def piece(m):
        tag, text = m.group(1), m.group(2)
        if text is not None:
            return plain(text)
        if tag.startswith(('<script', '<style')):
            return tag
        return _ATTR.sub(lambda a: f'{a.group(1)}="{plain(a.group(2))}"', tag)
    return _TEXT.sub(piece, html)


def plain_data(value):
    """Rewrite strings inside JSON-like data that the page script renders."""
    if isinstance(value, str):
        return plain(value)
    if isinstance(value, list):
        return [plain_data(v) for v in value]
    if isinstance(value, dict):
        return {k: (v if k in ('url', 'id', 'href') else plain_data(v)) for k, v in value.items()}
    return value
