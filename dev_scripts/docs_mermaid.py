"""Render mermaid code blocks to inline SVG at documentation build time.

Registered in zensical.toml as the pymdownx.superfences formatter for
`mermaid` fences, like this:

```toml
pymdownx.superfences.custom_fences = [
    { name = "mermaid", class = "mermaid-diagram", format = "dev_scripts.docs_mermaid.fence" },
]
```
"""

import hashlib
import re

import mermaidx
from pymdownx.superfences import SuperFencesException

# merman defines the labels once, as an <svg> within <defs>, and draws them with
# a <use> at the label position.
LABEL_DEF_RE = re.compile(
    r'<g id="([^"]+-foreignobject-label-\d+)">(<svg\b(?:(?!<g\b).)*?</svg>)</g>',
    re.DOTALL,
)
LABEL_USE_RE = re.compile(r'<use [^>]*\bhref="#([^"]+-foreignobject-label-\d+)"[^>]*/>')


def inline_labels(svg):
    """Replace the <use> of each label with the label itself.

    The content of a <use> lives in a shadow tree that the stylesheets of the
    page cannot reach, so the labels would not follow the dark color scheme
    (see docs/stylesheets/extra.css). Also, the JS bundle of the theme breaks
    on <use> elements, as it tries to rewrite every `href` in the page.
    """
    labels = dict(LABEL_DEF_RE.findall(svg))
    svg = LABEL_DEF_RE.sub("", svg)
    return LABEL_USE_RE.sub(lambda m: labels[m.group(1)], svg)


def fence(source, language, css_class, options, md, **kwargs):
    """pymdownx.superfences custom fence formatter (see extension docs)."""
    try:
        svg = inline_labels(mermaidx.render(source, backend="merman").svg())
    except Exception as e:
        raise SuperFencesException(f"mermaid rendering failed: {e}") from e

    uid = "mermaid-" + hashlib.sha256(source.encode()).hexdigest()[:8]
    svg = svg.replace('id="merman', f'id="{uid}').replace("#merman", f"#{uid}")

    return f'<div class="{css_class}">{svg}</div>'
