"""
법령 구조 파싱 관련 유틸리티 함수
"""

import re


def is_chapter(text):
    """장 여부 판단"""
    return bool(re.match(r"^제\s*\d+\s*장", text))


def is_article(text):
    """조 여부 판단"""
    return bool(re.match(r"^제\s*\d+\s*조", text))


def is_paragraph(text):
    """항 여부 판단"""
    return bool(re.match(r"^[①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳]", text))


def is_subparagraph(text):
    """호 여부 판단"""
    return bool(re.match(r"^\d+\s*[.)]", text))


def is_item(text):
    """목 여부 판단"""
    return bool(re.match(r"^[가-힣]\s*[.)]", text))


def extract_chapter_info(text):
    """장 정보 추출"""
    match = re.match(r"제\s*(\d+)\s*장\s*(.*)", text)
    if match:
        return {"number": match.group(1), "title": match.group(2).strip()}
    return {"number": "", "title": text}


def extract_article_info(text):
    """조 정보 추출"""
    match = re.match(r"제\s*(\d+)\s*조\s*(?:\(([^)]+)\))?\s*(.*)", text)
    if match:
        number = match.group(1)
        title = match.group(2) or ""
        content = match.group(3).strip()

        full_text = (
            f"제{number}조({title}) {content}" if title else f"제{number}조 {content}"
        )

        return {
            "number": number,
            "title": title,
            "content": content,
            "full_text": full_text,
        }
    return {"number": "", "title": "", "content": text}


def extract_paragraph_info(text):
    """항 정보 추출 - 동그라미 숫자를 정수로 변환"""
    # 동그라미 숫자 매핑
    circle_numbers = {
        "①": "1",
        "②": "2",
        "③": "3",
        "④": "4",
        "⑤": "5",
        "⑥": "6",
        "⑦": "7",
        "⑧": "8",
        "⑨": "9",
        "⑩": "10",
        "⑪": "11",
        "⑫": "12",
        "⑬": "13",
        "⑭": "14",
        "⑮": "15",
        "⑯": "16",
        "⑰": "17",
        "⑱": "18",
        "⑲": "19",
        "⑳": "20",
    }

    match = re.match(r"^([①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳])\s*(.*)", text)
    if match:
        circle_marker = match.group(1)
        int_marker = circle_numbers.get(circle_marker, circle_marker)
        return {"marker": int_marker, "content": match.group(2).strip()}
    return {"marker": "", "content": text}


def extract_subparagraph_info(text):
    """호 정보 추출"""
    match = re.match(r"^(\d+)\s*[.)]\s*(.*)", text)
    if match:
        return {"number": match.group(1), "content": match.group(2).strip()}
    return {"number": "", "content": text}


def extract_item_info(text):
    """목 정보 추출"""
    match = re.match(r"^([가-힣])\s*[.)]\s*(.*)", text)
    if match:
        return {"letter": match.group(1), "content": match.group(2).strip()}
    return {"letter": "", "content": text}


def extract_law_title(soup):
    """법령 제목 추출 - conTop div 아래의 h2 태그 우선"""
    # conTop div 아래의 h2 태그 찾기
    con_top = soup.find("div", id="conTop")
    if con_top:
        h2_tag = con_top.find("h2")
        if h2_tag:
            return h2_tag.get_text(strip=True)

    # 대체 선택자들
    title_selectors = [
        ("h2", {}),
        ("h1", {}),
        ("div", {"class": "tit_law"}),
        ("span", {"class": "law_title"}),
    ]

    for tag, attrs in title_selectors:
        if attrs:
            element = soup.find(tag, **attrs)
        else:
            element = soup.find(tag)
        if element:
            return element.get_text(strip=True)

    return "제목 없음"
