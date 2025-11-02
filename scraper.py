"""
KOSHA 법령 스크래퍼
법제처 사이트에서 법령 데이터를 장, 조, 항, 호, 목 구조로 수집
"""

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from bs4 import BeautifulSoup
import time
import json
import pandas as pd


class LawScraper:
    """법령 데이터 스크래퍼"""

    def __init__(self, headless=False):
        """
        Args:
            headless (bool): 헤드리스 모드 여부
        """
        self.headless = headless
        self.driver = None
        self.data = []

    def setup_driver(self):
        """Chrome 드라이버 설정"""
        chrome_options = Options()
        if self.headless:
            chrome_options.add_argument("--headless")
        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--disable-dev-shm-usage")
        chrome_options.add_argument("--disable-blink-features=AutomationControlled")
        chrome_options.add_argument(
            "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )

        self.driver = webdriver.Chrome(options=chrome_options)
        self.driver.implicitly_wait(10)

    def fetch_law_page(self, url):
        """
        법령 페이지 로드

        Args:
            url (str): 법령 URL
        """
        print(f"법령 페이지 접속 중: {url}")
        self.driver.get(url)

        # 페이지 로드 대기 - body 태그가 나타날 때까지 대기
        try:
            WebDriverWait(self.driver, 20).until(
                EC.presence_of_element_located((By.TAG_NAME, "body"))
            )
            print("페이지 로드 완료 (body 태그 발견)")
        except Exception as e:
            print(f"페이지 로드 대기 중 오류: {e}")

        # iframe으로 전환 (법령 내용이 iframe 안에 있음)
        try:
            WebDriverWait(self.driver, 20).until(
                EC.frame_to_be_available_and_switch_to_it((By.ID, "lawService"))
            )
            print("iframe으로 전환 완료")
        except Exception as e:
            print(f"iframe 전환 중 오류: {e}")

        # JavaScript 실행 완료 대기
        time.sleep(3)  # 동적 콘텐츠 로딩 대기

        # 페이지가 완전히 로드되었는지 확인
        ready_state = self.driver.execute_script("return document.readyState")
        print(f"페이지 상태: {ready_state}")

    def parse_law_structure(self):
        """
        법령 구조 파싱 (장, 조, 항, 호, 목)

        Returns:
            list: 파싱된 법령 데이터
        """
        print("법령 구조 파싱 중...")

        # 페이지 소스 가져오기
        html = self.driver.page_source
        soup = BeautifulSoup(html, "html.parser")

        # 디버깅: HTML 일부 출력
        print(f"HTML 길이: {len(html)} 문자")

        # 페이지 소스를 파일로 저장 (디버깅용)
        import os
        os.makedirs("data/raw", exist_ok=True)
        with open("data/raw/page_source.html", "w", encoding="utf-8") as f:
            f.write(html)
        print("페이지 소스를 data/raw/page_source.html에 저장했습니다.")

        law_data = []
        current_chapter_id = None  # 현재 장 ID
        current_article_id = None  # 현재 조 ID
        current_paragraph_id = None  # 현재 항 ID
        current_subparagraph_id = None  # 현재 호 ID

        # 법령 제목 추출
        law_title = self._extract_law_title(soup)
        print(f"법령 제목: {law_title}")

        # 법령 본문 찾기
        law_body = soup.find("body") or soup

        # p 태그만 순회 (장, 조, 항, 호, 목이 모두 p 태그에 담겨있음)
        elements = law_body.find_all("p")
        print(f"총 {len(elements)}개의 p 태그 발견\n")

        for element in elements:
            text = element.get_text(strip=True)
            if not text:
                continue

            # class 속성 가져오기
            element_class = element.get("class", [])
            if isinstance(element_class, list):
                element_class = " ".join(element_class)

            # 법령 참조 추출 (상세 크롤링은 주석 처리)
            refs = []  # 빈 리스트로 초기화
            # refs = self._extract_and_crawl_references(element, law_title, text)

            # 조 (Article) 감지 - class="pty1_p4" 사용
            if "pty1_p4" in element_class or self._is_article(text):
                article_info = self._extract_article_info(text)
                article_number = article_info.get("number", "")
                current_article_id = f"{law_title}-{article_number}"

                law_data.append({
                    "id": current_article_id,
                    "law_title": law_title,
                    "level": "조",
                    "number": article_number,
                    "title": article_info.get("title", ""),
                    "parent_id": current_chapter_id,
                    "children_id": [],
                    "text": text,
                    "refs": refs
                })

                current_paragraph_id = None
                current_subparagraph_id = None
                print(f"  조 발견: {current_article_id}")

            # 항 (Paragraph) 감지
            elif self._is_paragraph(text):
                paragraph_info = self._extract_paragraph_info(text)
                marker = paragraph_info.get("marker", "")
                current_paragraph_id = f"{current_article_id}({marker})"

                law_data.append({
                    "id": current_paragraph_id,
                    "law_title": law_title,
                    "level": "항",
                    "number": marker,
                    "parent_id": current_article_id,
                    "children_id": [],
                    "text": text,
                    "refs": refs
                })

                # 부모(조)에 자식 추가
                for item in reversed(law_data):
                    if item["id"] == current_article_id:
                        if current_paragraph_id not in item["children_id"]:
                            item["children_id"].append(current_paragraph_id)
                        break

                current_subparagraph_id = None

            # 호 (Subparagraph) 감지 - class="pty1_de2h" 사용
            elif "pty1_de2h" in element_class or self._is_subparagraph(text):
                subparagraph_info = self._extract_subparagraph_info(text)
                number = subparagraph_info.get("number", "")
                parent_id = current_paragraph_id or current_article_id
                current_subparagraph_id = f"{parent_id}[{number}]"

                law_data.append({
                    "id": current_subparagraph_id,
                    "law_title": law_title,
                    "level": "호",
                    "number": number,
                    "parent_id": parent_id,
                    "children_id": [],
                    "text": text,
                    "refs": refs
                })

                # 부모에 자식 추가
                for item in reversed(law_data):
                    if item["id"] == parent_id:
                        if current_subparagraph_id not in item["children_id"]:
                            item["children_id"].append(current_subparagraph_id)
                        break

            # 목 (Item) 감지 - class="pty1_de3" 사용
            elif "pty1_de3" in element_class or self._is_item(text):
                item_info = self._extract_item_info(text)
                letter = item_info.get("letter", "")
                parent_id = current_subparagraph_id or current_paragraph_id or current_article_id
                item_id = f"{parent_id}<{letter}>"

                law_data.append({
                    "id": item_id,
                    "law_title": law_title,
                    "level": "목",
                    "number": letter,
                    "parent_id": parent_id,
                    "children_id": [],
                    "text": text,
                  #   "refs": refs
                })

                # 부모에 자식 추가
                for item_data in reversed(law_data):
                    if item_data["id"] == parent_id:
                        if item_id not in item_data["children_id"]:
                            item_data["children_id"].append(item_id)
                        break

        self.data = law_data
        print(f"\n총 {len(law_data)}개 항목 파싱 완료")
        return law_data

    def _extract_and_crawl_references(self, element, current_law_title, text):
        """
        법령 참조 추출 및 참조된 법령의 상세 내용 크롤링

        Args:
            element: BeautifulSoup 요소
            current_law_title: 현재 법령 제목
            text: 텍스트 내용

        Returns:
            list: 참조 정보 리스트 (상세 내용 포함)
        """
        import re
        refs = []

        # a 태그에서 법령 참조 추출
        links = element.find_all("a", class_="link")

        for link in links:
            link_text = link.get_text(strip=True)
            onclick = link.get("onclick", "")

            # onclick에서 법령명과 조 정보 추출
            law_match = re.search(r"fncLawPop\('([^']+)'", onclick)

            if law_match:
                ref_law_title = law_match.group(1)

                # 조 번호 추출
                article_match = re.search(r'제(\d+)조', link_text)
                if article_match:
                    article_num = article_match.group(1)
                    ref_id = f"{ref_law_title}-{article_num}"

                    # 링크 클릭하여 상세 내용 가져오기
                    detailed_content = self._crawl_reference_detail(link)

                    refs.append({
                        "label": link_text,
                        "law_title": ref_law_title,
                        "id": ref_id,
                        "relation": "APPLICATION_OF_OTHER_LAW",
                        "entity": "이 고시" if "고시" in current_law_title else "이 법",
                        "detailed_content": detailed_content
                    })

                # 조 범위 추출
                range_match = re.search(r'제(\d+)조부터\s*제(\d+)조', link_text)
                if range_match:
                    start_num = int(range_match.group(1))
                    end_num = int(range_match.group(2))

                    for num in range(start_num, end_num + 1):
                        ref_id = f"{ref_law_title}-{num}"
                        refs.append({
                            "label": f"제{num}조",
                            "law_title": ref_law_title,
                            "id": ref_id,
                            "relation": "APPLICATION_OF_OTHER_LAW",
                            "entity": "이 고시" if "고시" in current_law_title else "이 법",
                            "detailed_content": None  # 범위는 개별 크롤링 생략
                        })

        return refs

    def _crawl_reference_detail(self, link_element):
        """
        참조 링크를 클릭하여 상세 내용 크롤링

        Args:
            link_element: 클릭할 링크 요소

        Returns:
            dict: 상세 법령 내용
        """
        try:
            # 현재 창 핸들 저장
            main_window = self.driver.current_window_handle

            # Selenium으로 링크 찾기 및 클릭
            onclick = link_element.get("onclick", "")
            if not onclick:
                return None

            # JavaScript로 링크 클릭
            self.driver.execute_script(onclick.replace("javascript:", ""))
            time.sleep(2)  # 팝업 로딩 대기

            # 새 창으로 전환
            windows = self.driver.window_handles
            if len(windows) > 1:
                self.driver.switch_to.window(windows[-1])

                # iframe 찾기 및 전환
                try:
                    WebDriverWait(self.driver, 5).until(
                        EC.frame_to_be_available_and_switch_to_it((By.ID, "lawService"))
                    )
                except:
                    pass  # iframe이 없을 수도 있음

                # 페이지 소스 파싱
                html = self.driver.page_source
                soup = BeautifulSoup(html, "html.parser")

                # 법령 제목 추출
                law_title_elem = soup.find("span", class_="ble")
                law_title = law_title_elem.get_text(strip=True) if law_title_elem else ""

                # 조문 내용 추출
                articles_content = []
                law_content_div = soup.find("td", class_="cne1")

                if law_content_div:
                    # p 태그로 조, 항, 호 파싱
                    p_tags = law_content_div.find_all("p")

                    for p in p_tags:
                        p_class = p.get("class", [])
                        if isinstance(p_class, list):
                            p_class = " ".join(p_class)

                        text = p.get_text(strip=True)
                        if not text:
                            continue

                        # 조 (pty1_p5)
                        if "pty1_p5" in p_class:
                            articles_content.append({
                                "type": "조",
                                "text": text
                            })
                        # 항 (pty1_de2)
                        elif "pty1_de2" in p_class:
                            articles_content.append({
                                "type": "항",
                                "text": text
                            })
                        # 호 (pty1_de2h)
                        elif "pty1_de2h" in p_class:
                            articles_content.append({
                                "type": "호",
                                "text": text
                            })

                # 원래 창으로 돌아가기
                self.driver.close()
                self.driver.switch_to.window(main_window)

                # 원래 iframe으로 돌아가기
                try:
                    self.driver.switch_to.default_content()
                    WebDriverWait(self.driver, 5).until(
                        EC.frame_to_be_available_and_switch_to_it((By.ID, "lawService"))
                    )
                except:
                    pass

                return {
                    "law_title": law_title,
                    "content": articles_content
                }

            return None

        except Exception as e:
            print(f"    참조 크롤링 오류: {e}")
            # 오류 발생 시 원래 창으로 복귀 시도
            try:
                if len(self.driver.window_handles) > 1:
                    self.driver.close()
                self.driver.switch_to.window(main_window)
                self.driver.switch_to.default_content()
                WebDriverWait(self.driver, 5).until(
                    EC.frame_to_be_available_and_switch_to_it((By.ID, "lawService"))
                )
            except:
                pass
            return None

    def _extract_references(self, element, current_law_title, text):
        """
        법령 참조 추출

        Args:
            element: BeautifulSoup 요소
            current_law_title: 현재 법령 제목
            text: 텍스트 내용

        Returns:
            list: 참조 정보 리스트
        """
        import re
        refs = []

        # a 태그에서 법령 참조 추출
        links = element.find_all("a", class_="link")

        for link in links:
            link_text = link.get_text(strip=True)
            onclick = link.get("onclick", "")

            # onclick에서 법령명과 조 정보 추출
            # 예: fncLawPop('산업안전보건법', 'JO', '0104000000', ...)
            law_match = re.search(r"fncLawPop\('([^']+)'", onclick)

            if law_match:
                ref_law_title = law_match.group(1)

                # 조 번호 추출 (제104조 등)
                article_match = re.search(r'제(\d+)조', link_text)
                if article_match:
                    article_num = article_match.group(1)

                    # 항 번호 추출 (있는 경우)
                    paragraph_match = re.findall(r'[①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳]', link_text)

                    # 기본 참조 ID
                    ref_id = f"{ref_law_title}-{article_num}"
                    refs.append({
                        "label": link_text,
                        "law_title": ref_law_title,
                        "id": ref_id,
                        "relation": "APPLICATION_OF_OTHER_LAW",
                        "entity": "이 고시" if "고시" in current_law_title else "이 법"
                    })

                    # 항이 있으면 추가 참조 생성
                    if paragraph_match:
                        for para in paragraph_match:
                            para_ref_id = f"{ref_law_title}-{article_num}({para})"
                            refs.append({
                                "label": link_text,
                                "law_title": ref_law_title,
                                "id": para_ref_id,
                                "relation": "APPLICATION_OF_OTHER_LAW",
                                "entity": "이 고시" if "고시" in current_law_title else "이 법"
                            })

                # 조 범위 추출 (제110조부터 제116조까지 등)
                range_match = re.search(r'제(\d+)조부터\s*제(\d+)조', link_text)
                if range_match:
                    start_num = int(range_match.group(1))
                    end_num = int(range_match.group(2))

                    for num in range(start_num, end_num + 1):
                        ref_id = f"{ref_law_title}-{num}"
                        refs.append({
                            "label": link_text,
                            "law_title": ref_law_title,
                            "id": ref_id,
                            "relation": "APPLICATION_OF_OTHER_LAW",
                            "entity": "이 고시" if "고시" in current_law_title else "이 법"
                        })

        return refs

    def _extract_law_title(self, soup):
        """법령 제목 추출"""
        title_selectors = [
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

    def _is_chapter(self, text):
        """장 여부 판단"""
        import re

        # 제1장, 제2장 등
        return bool(re.match(r"^제\s*\d+\s*장", text))

    def _is_article(self, text):
        """조 여부 판단"""
        import re

        # 제1조, 제2조 등
        return bool(re.match(r"^제\s*\d+\s*조", text))

    def _is_paragraph(self, text):
        """항 여부 판단"""
        import re

        # ①, ②, ③ 등
        return bool(re.match(r"^[①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳]", text))

    def _is_subparagraph(self, text):
        """호 여부 판단"""
        import re

        # 1., 2., 3. 또는 1), 2), 3) 등
        return bool(re.match(r"^\d+\s*[.)]", text))

    def _is_item(self, text):
        """목 여부 판단"""
        import re

        # 가., 나., 다. 또는 가), 나), 다) 등
        return bool(re.match(r"^[가-힣]\s*[.)]", text))

    def _extract_chapter_info(self, text):
        """장 정보 추출"""
        import re

        match = re.match(r"제\s*(\d+)\s*장\s*(.*)", text)
        if match:
            return {"number": match.group(1), "title": match.group(2).strip()}
        return {"number": "", "title": text}

    def _extract_article_info(self, text):
        """조 정보 추출"""
        import re

        # 제1조(목적) 형태 매칭
        match = re.match(r"제\s*(\d+)\s*조\s*(?:\(([^)]+)\))?\s*(.*)", text)
        if match:
            number = match.group(1)
            title = match.group(2) or ""
            content = match.group(3).strip()

            # 전체 텍스트 (제목 포함)
            full_text = f"제{number}조({title}) {content}" if title else f"제{number}조 {content}"

            return {
                "number": number,
                "title": title,
                "content": content,
                "full_text": full_text
            }
        return {"number": "", "title": "", "content": text}

    def _extract_paragraph_info(self, text):
        """항 정보 추출"""
        import re

        match = re.match(r"^([①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳])\s*(.*)", text)
        if match:
            return {"marker": match.group(1), "content": match.group(2).strip()}
        return {"marker": "", "content": text}

    def _extract_subparagraph_info(self, text):
        """호 정보 추출"""
        import re

        match = re.match(r"^(\d+)\s*[.)]\s*(.*)", text)
        if match:
            return {"number": match.group(1), "content": match.group(2).strip()}
        return {"number": "", "content": text}

    def _extract_item_info(self, text):
        """목 정보 추출"""
        import re

        match = re.match(r"^([가-힣])\s*[.)]\s*(.*)", text)
        if match:
            return {"letter": match.group(1), "content": match.group(2).strip()}
        return {"letter": "", "content": text}

    def save_to_json(self, filename="data/raw/law_data.json"):
        """JSON 파일로 저장"""
        import os

        os.makedirs(os.path.dirname(filename), exist_ok=True)

        with open(filename, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2)
        print(f"데이터를 {filename}에 저장했습니다.")

        # 통계 정보 출력
        level_counts = {}
        for item in self.data:
            level = item.get("level", "unknown")
            level_counts[level] = level_counts.get(level, 0) + 1

        print("\n데이터 통계:")
        for level, count in level_counts.items():
            print(f"  {level}: {count}개")

    def save_to_csv(self, filename="data/raw/law_data.csv"):
        """CSV 파일로 저장"""
        import os

        os.makedirs(os.path.dirname(filename), exist_ok=True)

        # CSV용 데이터 변환 (refs와 children_id를 문자열로 변환)
        csv_data = []
        for item in self.data:
            csv_item = item.copy()
            csv_item["children_id"] = "|".join(csv_item.get("children_id", []))
            csv_item["refs"] = json.dumps(csv_item.get("refs", []), ensure_ascii=False)
            csv_data.append(csv_item)

        df = pd.DataFrame(csv_data)
        df.to_csv(filename, index=False, encoding="utf-8-sig")
        print(f"데이터를 {filename}에 저장했습니다.")

    def close(self):
        """드라이버 종료"""
        if self.driver:
            self.driver.quit()
            print("브라우저를 종료했습니다.")


def main():
    """메인 실행 함수"""
    # 스크랩할 법령 URL
    url = "https://www.law.go.kr/행정규칙/화학물질의분류·표시및물질안전보건자료에관한기준/(2025-50,20250806)"

    # 스크래퍼 초기화
    scraper = LawScraper(headless=False)

    try:
        # 드라이버 설정
        scraper.setup_driver()

        # 법령 페이지 로드
        scraper.fetch_law_page(url)

        # 법령 구조 파싱
        law_data = scraper.parse_law_structure()

        # 데이터 저장
        scraper.save_to_json()
        scraper.save_to_csv()

        print(f"\n스크래핑 완료! 총 {len(law_data)}개 항목 수집")

    except Exception as e:
        print(f"오류 발생: {str(e)}")
        import traceback

        traceback.print_exc()

    finally:
        # 드라이버 종료
        scraper.close()


if __name__ == "__main__":
    main()
