"""Safe editorial rendering for existing plain text, optional Markdown and HTML."""
import re
from html import escape, unescape
from html.parser import HTMLParser
from math import ceil
from urllib.parse import urlsplit

from django.utils.safestring import mark_safe


def safe_url(value, image=False):
    value = unescape(value).strip()
    if any(ord(char) < 32 for char in value) or value.startswith("//"):
        return ""
    try:
        scheme = urlsplit(value).scheme.lower()
    except ValueError:
        return ""
    return value if scheme in (("", "http", "https") if image else ("", "http", "https", "mailto")) else ""


class EditorialHTML(HTMLParser):
    allowed = {"p", "h2", "h3", "h4", "h5", "h6", "strong", "em", "b", "i", "u", "s", "blockquote", "cite", "ul", "ol", "li", "a", "img", "figure", "figcaption", "table", "caption", "thead", "tbody", "tfoot", "tr", "th", "td", "br", "hr", "pre", "code", "sup", "sub"}
    blocked = {"script", "style", "iframe", "object", "svg", "math", "template"}
    void = {"img", "br", "hr"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.output, self.stack, self.text = [], [], []
        self.suppressed = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.blocked:
            self.suppressed += 1
            return
        if self.suppressed:
            return
        tag = "h2" if tag == "h1" else tag
        if tag not in self.allowed:
            return
        attributes = dict(attrs)
        clean = {}
        if tag in ("a", "img"):
            key = "src" if tag == "img" else "href"
            url = safe_url(attributes.get(key) or "", image=tag == "img")
            if tag == "img" and not url:
                return
            if url:
                clean[key] = url
            if tag == "img":
                clean.update(alt=attributes.get("alt") or "", loading="lazy", decoding="async")
            else:
                clean["rel"] = "noopener noreferrer"
        if tag in ("th", "td"):
            for key in ("colspan", "rowspan"):
                if (attributes.get(key) or "").isdigit() and 0 < int(attributes[key]) <= 100:
                    clean[key] = attributes[key]
            if tag == "th" and attributes.get("scope") in ("row", "col"):
                clean["scope"] = attributes["scope"]
        if tag == "table":
            self.output.append('<div class="journal-table" tabindex="0" role="region" aria-label="Article table">')
        self.output.append("<" + tag + "".join(f' {key}="{escape(value, quote=True)}"' for key, value in clean.items()) + ">")
        if tag not in self.void:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag in self.blocked:
            self.suppressed = max(0, self.suppressed - 1)
            return
        if self.suppressed:
            return
        tag = "h2" if tag == "h1" else tag
        if tag in self.stack:
            while self.stack:
                closing = self.stack.pop()
                self.output.append(f"</{closing}>")
                if closing == "table":
                    self.output.append("</div>")
                if closing == tag:
                    break

    def handle_data(self, data):
        if not self.suppressed:
            self.output.append(escape(data))
            self.text.append(data)

    def rendered(self):
        self.suppressed = 0
        while self.stack:
            self.handle_endtag(self.stack[-1])
        return "".join(self.output)


INLINE = re.compile(r"!\[([^\]]*)\]\(([^\s)]+)\)|\[([^\]]+)\]\(([^\s)]+)\)|`([^`]+)`|\*\*([^*]+)\*\*|\*([^*]+)\*")


def _inline(text):
    result, previous = [], 0
    for match in INLINE.finditer(text):
        result.append(escape(text[previous:match.start()]))
        alt, image, label, link, code, strong, emphasis = match.groups()
        if image:
            url = safe_url(image, image=True)
            result.append(f'<img src="{escape(url, quote=True)}" alt="{escape(alt, quote=True)}" loading="lazy" decoding="async">' if url else escape(alt))
        elif link:
            url = safe_url(link)
            result.append(f'<a href="{escape(url, quote=True)}" rel="noopener noreferrer">{escape(label)}</a>' if url else escape(label))
        elif code:
            result.append(f"<code>{escape(code)}</code>")
        elif strong:
            result.append(f"<strong>{escape(strong)}</strong>")
        else:
            result.append(f"<em>{escape(emphasis)}</em>")
        previous = match.end()
    result.append(escape(text[previous:]))
    return "".join(result)


def render_body(value):
    value = (value or "").replace("\r\n", "\n")
    if re.search(r"</?(?:p|h[1-6]|blockquote|ul|ol|table|figure|img|strong|em|div)\b", value, re.I):
        parser = EditorialHTML()
        parser.feed(value)
        return mark_safe(parser.rendered())
    lines, output, paragraph = value.splitlines(), [], []

    def flush():
        if paragraph:
            output.append("<p>" + _inline(" ".join(paragraph)) + "</p>")
            paragraph.clear()

    index = 0
    while index < len(lines):
        line = lines[index].strip()
        if not line:
            flush()
        elif line.startswith("```"):
            flush()
            code = []
            index += 1
            while index < len(lines) and not lines[index].strip().startswith("```"):
                code.append(lines[index])
                index += 1
            output.append("<pre><code>" + escape("\n".join(code)) + "</code></pre>")
        elif re.match(r"#{1,6}\s", line):
            flush()
            heading, text = line.split(maxsplit=1)
            level = max(2, len(heading))
            output.append(f"<h{level}>" + _inline(text) + f"</h{level}>")
        elif line.startswith(">"):
            flush()
            quote = []
            while index < len(lines) and lines[index].strip().startswith(">"):
                quote.append(lines[index].strip()[1:].lstrip())
                index += 1
            output.append("<blockquote>" + str(render_body("\n".join(quote))) + "</blockquote>")
            continue
        elif re.match(r"(?:[-*+] |\d+\. )", line):
            flush()
            ordered = bool(re.match(r"\d+\.", line))
            tag, pattern = ("ol", r"\d+\.\s+") if ordered else ("ul", r"[-*+]\s+")
            items = []
            while index < len(lines) and re.match(pattern, lines[index].strip()):
                items.append("<li>" + _inline(re.sub(pattern, "", lines[index].strip(), count=1)) + "</li>")
                index += 1
            output.append(f"<{tag}>" + "".join(items) + f"</{tag}>")
            continue
        elif index + 1 < len(lines) and "|" in line and re.fullmatch(r"\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)+\|?\s*", lines[index + 1]):
            flush()
            cells = lambda row: [cell.strip() for cell in row.strip().strip("|").split("|")]
            output.append('<div class="journal-table" tabindex="0" role="region" aria-label="Article table"><table><thead><tr>' + "".join('<th scope="col">' + _inline(cell) + "</th>" for cell in cells(line)) + "</tr></thead><tbody>")
            index += 2
            while index < len(lines) and "|" in lines[index] and lines[index].strip():
                output.append("<tr>" + "".join("<td>" + _inline(cell) + "</td>" for cell in cells(lines[index])) + "</tr>")
                index += 1
            output.append("</tbody></table></div>")
            continue
        else:
            paragraph.append(line)
        index += 1
    flush()
    return mark_safe("\n".join(output))


def reading_minutes(body):
    parser = EditorialHTML()
    parser.feed(str(render_body(body)))
    words = re.findall(r"\b\w+(?:[’'-]\w+)*\b", " ".join(parser.text), re.UNICODE)
    return max(1, ceil(len(words) / 200)) if words else None
