"""Plain-text activity capture and predictable Word paragraph layout."""
import re
from html.parser import HTMLParser


class _ActivityText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in {'p', 'div', 'li', 'br', 'tr', 'h1', 'h2', 'h3'}:
            self.parts.append('\n')

    def handle_endtag(self, tag):
        if tag in {'p', 'div', 'li', 'tr', 'h1', 'h2', 'h3'}:
            self.parts.append('\n')

    def handle_data(self, data):
        self.parts.append(data)


def normalize_activities(value):
    parser = _ActivityText()
    parser.feed(value or '')
    lines = (re.sub(r'[^\S\n]+', ' ', line).strip()
             for line in ''.join(parser.parts).replace('\r', '\n').split('\n'))
    return '\n'.join(line for line in lines if line)


def add_clause_activities(paragraph, text, activities, bold=False):
    """Keep activities out of justified paragraphs and soft line breaks."""
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt
    marker = '@actividadesContrato'
    if marker not in text:
        paragraph.add_run(text, style='CommentsStyle').bold = bold
        return
    before, after = text.split(marker, 1)
    paragraph.add_run(before.rstrip(), style='CommentsStyle').bold = bold
    for line in normalize_activities(activities).splitlines() + ([after.strip()] if after.strip() else []):
        following = paragraph._parent.add_paragraph()
        paragraph._p.addnext(following._p)
        following.add_run(line, style='CommentsStyle').bold = bold
        following.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
        following.paragraph_format.space_before = Pt(0)
        following.paragraph_format.space_after = Pt(3)
        paragraph = following
