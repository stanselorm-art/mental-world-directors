"""Publication guard for the distinctive identifiers in the integration brief.

Only the supplied names are fingerprinted. No reference implementation is
needed. The two generic animation diagnostics predate the editorial tools.
"""
import hashlib
from pathlib import Path
import re
import unittest
from repository_guard import repository_files

ROOT=Path(__file__).resolve().parents[1]
FINGERPRINTS={
    '170414a69c4c1438c112c6a4f5a6938e88ae2e73a2e8d39e80e67dcc287e070d',
    '97e4e9daa5981512883db48fbe85b4c8e39532fd8da9905ffad0f573071bf2d3',
    'd800871374267805cbd6ad6ddccc0d7ccd2dd6821e17eda9b06cda9140ab5cc7',
    'b389f0554e38a99b1ead7afc32cd6f77d5c78bbe4b217a6830fdd30c74c3b311',
}
TOKENS=re.compile(rb'(?<![a-zA-Z])[A-Za-z]{9}(?![a-zA-Z])|[a-zA-Z]{4,7}[-_][a-zA-Z]{4,9}')


def violations(data):
    return [token for token in set(TOKENS.findall(data)) if
            hashlib.sha256(token.replace(b'_',b'-')).hexdigest() in FINGERPRINTS]


class Provenance(unittest.TestCase):
    def test_names_and_sources(self):
        bad=[]
        for path in repository_files(ROOT):
            name=path.relative_to(ROOT).as_posix()
            if violations(name.encode()):
                bad.append(name)
            if path.suffix.lower() in {'.py','.js','.mjs','.cjs','.ts','.tsx','.md','.json','.txt','.html','.yml','.yaml'}:
                raw=path.read_bytes()
                if name.endswith('/compositor/renderer.py'):
                    raw=re.sub(rb'(?<=")[A-Z][a-z]{8} must (?:be objects|have strictly increasing global frame times)"',b'',raw)
                if violations(raw):
                    bad.append(name)
        self.assertFalse(bad,bad[:20])

    def test_generic_credit(self):
        notes=(ROOT/'SOURCE_NOTES.md').read_text(encoding='utf8')
        self.assertEqual(notes.count('short-form explainer craft techniques, studied and rewritten'),1)
