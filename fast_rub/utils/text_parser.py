import re
from typing import Any
from bisect import bisect_left, bisect_right, insort_right


def _build_utf16_prefix_lengths(text: str) -> list[int]:
    """آرایه طول‌های تجمعی UTF-16 برای هر کاراکتر"""
    prefix = [0]
    total = 0
    for char in text:
        total += 2 if ord(char) > 0xFFFF else 1
        prefix.append(total)
    return prefix


def _collect_matches(text: str, patterns: dict[str, list[str]], priority: dict[str, int]) -> list[dict[str, Any]]:
    matches = []
    for style, pats in patterns.items():
        for pat in pats:
            for m in re.finditer(pat, text, flags=re.DOTALL | re.MULTILINE):
                start, end = m.start(), m.end()
                groups = m.groups()
                content = ""
                extra = None

                if style in ["Link", "Mention"] and len(groups) >= 2:
                    content = groups[0]
                    extra = groups[1]
                elif style == "HTMLLink" and len(groups) >= 2:
                    extra = groups[0]
                    content = groups[1]
                elif style == "MentionHTML" and len(groups) >= 2:
                    extra = groups[0]
                    content = groups[1]
                else:
                    if len(groups) >= 1:
                        content = groups[0]
                    else:
                        content = m.group(0)

                if style in ("Pre", "PreHTML"):
                    content = content.strip("\n")
                
                if style == "Quote":
                    lines = content.split("\n")
                    clean_lines = []
                    for line in lines:
                        if line.startswith("> "):
                            clean_lines.append(line[2:])
                        elif line.startswith(">"):
                            clean_lines.append(line[1:])
                        else:
                            clean_lines.append(line)
                    content = "\n".join(clean_lines)

                matches.append({
                    "start": start,
                    "end": end,
                    "style": style,
                    "content": content,
                    "full_match": m.group(0),
                    "extra": extra,
                    "priority": priority.get(style, 50)
                })
    return matches


def _allow_match(chosen: list[dict[str, Any]], candidate: dict[str, Any]) -> bool:
    s, e = candidate["start"], candidate["end"]
    for c in chosen:
        os, oe = c["start"], c["end"]
        if (s >= os and e <= oe) or (os >= s and oe <= e):
            continue
        if not (e <= os or s >= oe):
            return False
    return True


class _MaxEndTree:
    __slots__ = ("n", "size", "tree")

    def __init__(self, n: int):
        self.n = n

        size = 1
        while size < n:
            size <<= 1

        self.size = size
        self.tree = [-1] * (size * 2)

    def update_max(self, index: int, value: int):
        tree = self.tree
        pos = self.size + index

        if value <= tree[pos]:
            return

        tree[pos] = value
        pos >>= 1

        while pos:
            new_value = max(
                tree[pos * 2],
                tree[pos * 2 + 1]
            )

            if new_value == tree[pos]:
                break

            tree[pos] = new_value
            pos >>= 1

    def range_max(self, left: int, right: int) -> int:
        if left >= right:
            return -1

        tree = self.tree
        size = self.size

        left += size
        right += size

        result = -1

        while left < right:
            if left & 1:
                result = max(result, tree[left])
                left += 1

            if right & 1:
                right -= 1
                result = max(result, tree[right])

            left >>= 1
            right >>= 1

        return result

    def rightmost_gt(self, end: int, threshold: int) -> int:
        """آخرین اندیس قبل از end که مقدار آن از threshold بیشتر است"""

        if end <= 0:
            return -1

        tree = self.tree
        size = self.size

        left = size
        right = size + end

        while left < right:
            if right & 1:
                right -= 1

                if tree[right] > threshold:
                    node = right

                    while node < size:
                        right_child = (node << 1) | 1

                        node = (
                            right_child
                            if tree[right_child] > threshold
                            else node << 1
                        )

                    index = node - size
                    return index if index < self.n else -1

            if left & 1:
                if tree[left] > threshold:
                    node = left

                    while node < size:
                        right_child = (node << 1) | 1

                        node = (
                            right_child
                            if tree[right_child] > threshold
                            else node << 1
                        )

                    index = node - size
                    return index if index < self.n else -1

                left += 1

            left >>= 1
            right >>= 1

        return -1


class _MatchOverlapIndex:
    __slots__ = ("starts", "ends_by_start", "tree")

    def __init__(self, matches, chosen=()):
        self.starts = sorted({
            match["start"] for match in matches
        })

        self.ends_by_start = [
            [] for _ in self.starts
        ]

        self.tree = _MaxEndTree(len(self.starts))

        for match in chosen:
            self.add(
                match["start"],
                match["end"]
            )

    def accepts(self, start: int, end: int) -> bool:
        # Find the nearest previous start having an interval
        # that reaches the new interval's start
        prefix_end = bisect_left(self.starts, start)

        index = self.tree.rightmost_gt(
            prefix_end,
            start
        )

        if index != -1:
            ends = self.ends_by_start[index]
            end_index = bisect_right(ends, start)

            if (
                end_index < len(ends)
                and ends[end_index] < end
            ):
                return False

        # Check intervals beginning inside the candidate
        left = bisect_right(self.starts, start)
        right = bisect_left(self.starts, end)

        if self.tree.range_max(left, right) > end:
            return False

        return True

    def add(self, start: int, end: int):
        index = bisect_left(self.starts, start)

        insort_right(
            self.ends_by_start[index],
            end
        )

        self.tree.update_max(index, end)

def _pick_matches_allowing_nested(
    matches: list[dict[str, Any]]
) -> list[dict[str, Any]]:

    if not matches:
        return []

    matches_sorted = sorted(
        matches,
        key=lambda m: (m["priority"], m["start"])
    )

    chosen = []
    overlap_index = None

    # Avoid building an index for small messages
    index_threshold = 48

    for position, match in enumerate(matches_sorted, start=1):

        start = match["start"]
        end = match["end"]

        if overlap_index is None:

            # Keep the original algorithm for small inputs
            if _allow_match(chosen, match):
                chosen.append(match)

                # Switch to the indexed algorithm only when
                # enough intervals have actually been accepted
                if (
                    len(chosen) >= index_threshold
                    and position < len(matches_sorted)
                ):
                    overlap_index = _MatchOverlapIndex(
                        matches_sorted,
                        chosen
                    )

        else:
            if overlap_index.accepts(start, end):
                chosen.append(match)
                overlap_index.add(start, end)

    chosen.sort(key=lambda m: m["start"])

    return chosen


def _exclude_nested_preformatted_matches(
    matches: list[dict[str, Any]],
    pre_styles: tuple[str, ...],
) -> list[dict[str, Any]]:
    """Ignore formatting candidates contained inside preformatted blocks."""
    pre_ranges = [
        (match["start"], match["end"])
        for match in matches
        if match["style"] in pre_styles
    ]
    if not pre_ranges:
        return matches

    return [
        match for match in matches
        if match["style"] in pre_styles
        or not any(
            start <= match["start"] and match["end"] <= end
            for start, end in pre_ranges
        )
    ]


class TextParser:
    @staticmethod
    def markdown(text: str) -> tuple[list[dict[str, Any]], str]:
        if not text:
            return [], ""
        
        if (
            "`" not in text
            and "[" not in text
            and "|" not in text
            and "*" not in text
            and "~" not in text
            and "_" not in text
            and ">" not in text
        ):
            return [], text

        patterns = {
            "Pre": [r"```(?:[^\n]*\n)?([\s\S]*?)```"],
            "Link": [r"\[([^\]]+?)\]\((https?://[^)]+)\)"],
            "Mention": [r"\[([^\]]+?)\]\((u[a-zA-Z0-9]+)\)"],
            "CodeInline": [r"`([^`]+?)`"],
            "Spoiler": [r"\|\|([^|]+?)\|\|"],
            "Bold": [r"\*\*([^\*]+?)\*\*"],
            "Strike": [r"~~([^~]+?)~~"],
            "Underline": [r"__([^_]+?)__"],
            "Italic": [r"(?<!\*)\*([^*\n]+?)\*(?!\*)", r"(?<!_)_([^_\n]+?)_(?!_)"],
            "Quote": [r"((?:^> [^\n]*(?:\n(?=> ))?)+)"]
        }

        priority = {
            "Pre": 0, "Link": 1, "Mention": 1, "CodeInline": 2,
            "Spoiler": 3, "Bold": 4, "Strike": 5, "Underline": 6,
            "Italic": 7, "Quote": 8
        }

        all_matches = _collect_matches(text, patterns, priority)
        all_matches = _exclude_nested_preformatted_matches(all_matches, ("Pre",))

        chosen = _pick_matches_allowing_nested(all_matches)

        if not chosen:
            return [], text

        utf16_prefix = _build_utf16_prefix_lengths(text)

        out_parts = []
        metadata = []
        last = 0
        offset = 0

        for m in chosen:
            if last < m['start']:
                out_parts.append(text[last:m['start']])
            
            content = m['content']
            st = m['style']
            
            from_index = utf16_prefix[m['start']] - offset
            content_end = m['start'] + len(content)
            length = utf16_prefix[content_end] - utf16_prefix[m['start']]
            
            out_parts.append(content)
            
            full_utf16 = utf16_prefix[m['end']] - utf16_prefix[m['start']]
            offset += full_utf16 - length
            
            last = m['end']
            
            if st == "Link":
                metadata.append({"type": "Link", "from_index": from_index, "length": length, "link_url": m['extra']})
            elif st == "Mention":
                metadata.append({"type": "MentionText", "from_index": from_index, "length": length, "mention_text_object_guid": m['extra'], "mention_text_user_id": m['extra'], "mention_text_object_type": "user"})
            elif st == "CodeInline":
                metadata.append({"type": "Mono", "from_index": from_index, "length": length})
            elif st == "Pre":
                metadata.append({"type": "Pre", "from_index": from_index, "length": length})
            elif st == "Quote":
                metadata.append({"type": "Quote", "from_index": from_index, "length": length})
            else:
                map_types = {"Bold": "Bold", "Italic": "Italic", "Underline": "Underline", "Strike": "Strike", "Spoiler": "Spoiler"}
                metadata.append({"type": map_types.get(st, st), "from_index": from_index, "length": length})

        if last < len(text):
            out_parts.append(text[last:])
        result_text = "".join(out_parts)
        return metadata, result_text
    
    checkMarkdown = markdown

    @staticmethod
    def html(text: str) -> tuple[list[dict[str, Any]], str]:
        if text is None:
            return [], ""
        
        if "<" not in text:
            return [], text

        patterns = {
            "PreHTML": [r"<pre>([\s\S]*?)</pre>"],
            "HTMLLink": [r'<a\s+href="([^"]+?)">([^<]+?)</a>'],
            "MentionHTML": [r'<mention\s+objectId="([^"]+?)">([^<]+?)</mention>'],
            "CodeInlineHTML": [r"<code>([^<]+?)</code>"],
            "SpoilerHTML": [r'<span\s+class="tg-spoiler">([^<]+?)</span>'],
            "BoldHTML": [r"<b>([^<]+?)</b>", r"<strong>([^<]+?)</strong>"],
            "ItalicHTML": [r"<i>([^<]+?)</i>", r"<em>([^<]+?)</em>"],
            "StrikeHTML": [r"<s>([^<]+?)</s>", r"<del>([^<]+?)</del>"],
            "UnderlineHTML": [r"<u>([^<]+?)</u>"],
            "QuoteHTML": [r"<blockquote>([\s\S]*?)</blockquote>"]
        }

        priority = {
            "PreHTML": 0,
            "HTMLLink": 1, "MentionHTML": 1,
            "CodeInlineHTML": 2,
            "SpoilerHTML": 3,
            "BoldHTML": 4,
            "ItalicHTML": 5,
            "StrikeHTML": 6,
            "UnderlineHTML": 7,
            "QuoteHTML": 8
        }

        all_matches = _collect_matches(text, patterns, priority)
        all_matches = _exclude_nested_preformatted_matches(all_matches, ("PreHTML",))
        chosen = _pick_matches_allowing_nested(all_matches)

        if not chosen:
            return [], text

        utf16_prefix = _build_utf16_prefix_lengths(text)

        out_parts: list[str] = []
        metadata: list[dict[str, Any]] = []
        last_utf8 = 0
        offset_utf16 = 0

        for m in chosen:
            start_utf8 = m['start']
            end_utf8 = m['end']
            content = m['content']
            st = m['style']

            if last_utf8 < start_utf8:
                out_parts.append(text[last_utf8:start_utf8])

            from_index = utf16_prefix[start_utf8] - offset_utf16
            content_end_utf8 = start_utf8 + len(content)
            length = utf16_prefix[content_end_utf8] - utf16_prefix[start_utf8]

            out_parts.append(content)

            full_len_utf16 = utf16_prefix[end_utf8] - utf16_prefix[start_utf8]
            offset_utf16 += full_len_utf16 - length

            last_utf8 = end_utf8

            if st == "HTMLLink":
                url = m['extra']
                if url and url.startswith("rubika://"):
                    uid = url.replace("rubika://", "")
                    metadata.append({"type": "MentionText", "from_index": from_index, "length": length, "mention_text_object_guid": uid, "mention_text_user_id": uid, "mention_text_object_type": "user"})
                else:
                    metadata.append({"type": "Link", "from_index": from_index, "length": length, "link_url": url})
            elif st == "MentionHTML":
                object_id = m['extra'] or m['content']
                metadata.append({"type": "MentionText", "from_index": from_index, "length": length, "mention_text_object_guid": object_id, "mention_text_user_id": object_id, "mention_text_object_type": "group"})
            elif st == "CodeInlineHTML":
                metadata.append({"type": "Mono", "from_index": from_index, "length": length})
            elif st == "PreHTML":
                metadata.append({"type": "Pre", "from_index": from_index, "length": length})
            elif st == "SpoilerHTML":
                metadata.append({"type": "Spoiler", "from_index": from_index, "length": length})
            elif st == "QuoteHTML":
                metadata.append({
                    "type": "Quote",
                    "from_index": from_index,
                    "length": length
                })
            else:
                map_html = {"BoldHTML": "Bold", "ItalicHTML": "Italic", "UnderlineHTML": "Underline", "StrikeHTML": "Strike"}
                metadata.append({"type": map_html.get(st, st), "from_index": from_index, "length": length})

        if last_utf8 < len(text):
            out_parts.append(text[last_utf8:])

        real_text_final = "".join(out_parts)
        return metadata, real_text_final
    
    checkHTML = html
