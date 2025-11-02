"""
KOSHA 법령 스크래퍼
법제처 사이트에서 법령 데이터를 장, 조, 항, 호, 목 구조로 수집
"""

import os
import time
from bs4 import BeautifulSoup
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from utils import (
    setup_chrome_driver,
    fetch_law_page,
    is_article,
    is_paragraph,
    is_subparagraph,
    is_item,
    extract_article_info,
    extract_paragraph_info,
    extract_subparagraph_info,
    extract_item_info,
    extract_law_title,
    save_to_json,
    save_to_csv,
)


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
        self.driver = setup_chrome_driver(self.headless)

    def fetch_law_page(self, url):
        """법령 페이지 로드"""
        fetch_law_page(self.driver, url)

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

        print(f"HTML 길이: {len(html)} 문자")

        # 페이지 소스를 파일로 저장 (디버깅용)
        os.makedirs("data/raw", exist_ok=True)
        with open("data/raw/page_source.html", "w", encoding="utf-8") as f:
            f.write(html)
        print("페이지 소스를 data/raw/page_source.html에 저장했습니다.")

        law_data = []
        current_article_id = None
        current_paragraph_id = None
        current_subparagraph_id = None

        # 법령 제목 추출
        law_title = extract_law_title(soup)
        print(f"법령 제목: {law_title}")

        # 법령 본문 찾기
        law_body = soup.find("body") or soup

        # p 태그만 순회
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

            # 법령 참조 추출
            refs = self._extract_references(element, law_title)

            # 조 감지
            if "pty1_p4" in element_class or is_article(text):
                article_info = extract_article_info(text)
                article_number = article_info.get("number", "")
                current_article_id = f"{law_title}-{article_number}"

                # 조와 항이 같은 줄에 있는지 확인
                import re

                paragraph_in_article = re.search(r"[①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳]", text)

                if paragraph_in_article:
                    # 조 부분과 항 부분 분리
                    parts = re.split(r"([①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳])", text, 1)
                    article_text = parts[0].strip()

                    # 조 추가
                    law_data.append(
                        {
                            "id": current_article_id,
                            "law_title": law_title,
                            "level": "조",
                            "number": article_number,
                            "parent_id": None,
                            "children_id": [],
                            "text": article_text,
                            "refs": refs,
                        }
                    )
                    print(f"  조 발견: {current_article_id}")

                    # 항 처리
                    if len(parts) >= 3:
                        from utils.parsers import extract_paragraph_info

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
                        marker = circle_numbers.get(parts[1], parts[1])
                        paragraph_text = parts[1] + parts[2].strip()
                        current_paragraph_id = f"{current_article_id}({marker})"

                        law_data.append(
                            {
                                "id": current_paragraph_id,
                                "law_title": law_title,
                                "level": "항",
                                "number": marker,
                                "parent_id": current_article_id,
                                "children_id": [],
                                "text": paragraph_text,
                                "refs": refs,
                            }
                        )

                        # 조에 항 추가
                        law_data[-2]["children_id"].append(current_paragraph_id)
                        print(f"    항 발견: {current_paragraph_id}")

                    current_subparagraph_id = None
                else:
                    # 조만 있는 경우
                    law_data.append(
                        {
                            "id": current_article_id,
                            "law_title": law_title,
                            "level": "조",
                            "number": article_number,
                            "parent_id": None,
                            "children_id": [],
                            "text": text,
                            "refs": refs,
                        }
                    )

                    current_paragraph_id = None
                    current_subparagraph_id = None
                    print(f"  조 발견: {current_article_id}")

            # 항 감지
            elif is_paragraph(text):
                paragraph_info = extract_paragraph_info(text)
                marker = paragraph_info.get("marker", "")
                current_paragraph_id = f"{current_article_id}({marker})"

                law_data.append(
                    {
                        "id": current_paragraph_id,
                        "law_title": law_title,
                        "level": "항",
                        "number": marker,
                        "parent_id": current_article_id,
                        "children_id": [],
                        "text": text,
                        "refs": refs,
                    }
                )

                # 부모(조)에 자식 추가
                for item in reversed(law_data):
                    if item["id"] == current_article_id:
                        if current_paragraph_id not in item["children_id"]:
                            item["children_id"].append(current_paragraph_id)
                        break

                current_subparagraph_id = None

            # 호 감지
            elif "pty1_de2h" in element_class or is_subparagraph(text):
                subparagraph_info = extract_subparagraph_info(text)
                number = subparagraph_info.get("number", "")
                parent_id = current_paragraph_id or current_article_id
                current_subparagraph_id = f"{parent_id}[{number}]"

                law_data.append(
                    {
                        "id": current_subparagraph_id,
                        "law_title": law_title,
                        "level": "호",
                        "number": number,
                        "parent_id": parent_id,
                        "children_id": [],
                        "text": text,
                        "refs": refs,
                    }
                )

                # 부모에 자식 추가
                for item in reversed(law_data):
                    if item["id"] == parent_id:
                        if current_subparagraph_id not in item["children_id"]:
                            item["children_id"].append(current_subparagraph_id)
                        break

        self.data = law_data
        print(f"\n총 {len(law_data)}개 항목 파싱 완료")
        return law_data

    def _extract_references(self, element, current_law_title):
        """
        법령 참조 추출

        Args:
            element: BeautifulSoup 요소
            current_law_title: 현재 법령 제목

        Returns:
            list: 참조 정보 리스트
        """
        import re
        import time

        refs = []

        # a 태그에서 법령 참조 추출
        links = element.find_all("a", class_="link")

        for link in links:
            link_text = link.get_text(strip=True)
            onclick = link.get("onclick", "")

            # 별표인 경우 처리
            if re.search(r"별표\s*\d+", link_text):
                별표_match = re.search(r"별표\s*(\d+)", link_text)
                if 별표_match:
                    별표_number = 별표_match.group(1)

                    try:
                        # 현재 창 핸들 저장
                        main_window = self.driver.current_window_handle

                        # JavaScript로 링크 클릭
                        self.driver.execute_script(onclick.replace("javascript:", ""))
                        time.sleep(2)

                        # 새 창으로 전환
                        windows = self.driver.window_handles
                        if len(windows) > 1:
                            self.driver.switch_to.window(windows[-1])

                            # iframe 찾기 및 전환
                            try:
                                WebDriverWait(self.driver, 5).until(
                                    EC.frame_to_be_available_and_switch_to_it(
                                        (By.ID, "lawService")
                                    )
                                )
                            except:
                                pass

                            # 페이지 소스 파싱
                            html = self.driver.page_source
                            soup = BeautifulSoup(html, "html.parser")

                            # select 태그에서 option 찾기
                            select_tag = soup.find("select")
                            별표_title = ""
                            if select_tag:
                                # 별표 번호로 시작하는 option 찾기
                                options = select_tag.find_all("option")
                                for option in options:
                                    option_text = option.get_text(strip=True)
                                    if option_text.startswith(
                                        f"별표 {별표_number}"
                                    ) or option_text.startswith(f"[별표 {별표_number}]"):
                                        별표_title = option_text
                                        break

                            refs.append(
                                {
                                    "label": link_text,
                                    "law_title": 별표_title,
                                    "id": 별표_title,
                                    "relation": "APPLICATION_OF_OTHER_LAW",
                                    "entity": current_law_title,
                                }
                            )

                            print(f"    별표 참조 수집: {link_text} -> {별표_title}")

                            # 원래 창으로 돌아가기
                            self.driver.close()
                            self.driver.switch_to.window(main_window)

                            # 원래 iframe으로 돌아가기
                            try:
                                self.driver.switch_to.default_content()
                                WebDriverWait(self.driver, 5).until(
                                    EC.frame_to_be_available_and_switch_to_it(
                                        (By.ID, "lawService")
                                    )
                                )
                            except:
                                pass

                    except Exception as e:
                        print(f"    별표 참조 크롤링 오류 ({link_text}): {e}")
                        try:
                            windows = self.driver.window_handles
                            if len(windows) > 1:
                                self.driver.close()
                            self.driver.switch_to.window(main_window)
                            self.driver.switch_to.default_content()
                            WebDriverWait(self.driver, 5).until(
                                EC.frame_to_be_available_and_switch_to_it(
                                    (By.ID, "lawService")
                                )
                            )
                        except:
                            pass

                continue  # 별표 처리 후 다음 링크로

            # 전체 법령은 제외 (조문이 없는 경우)
            if not re.search(r"제\d+조", link_text):
                print(f"    전체 법령 참조 제외: {link_text}")
                continue

            # onclick에서 법령명 추출
            law_match = re.search(r"fncLawPop\('([^']+)'", onclick)
            if not law_match:
                continue

            ref_law_title = law_match.group(1)

            try:
                # 현재 창 핸들 저장
                main_window = self.driver.current_window_handle

                # JavaScript로 링크 클릭
                self.driver.execute_script(onclick.replace("javascript:", ""))
                time.sleep(2)

                # 새 창으로 전환
                windows = self.driver.window_handles
                if len(windows) > 1:
                    self.driver.switch_to.window(windows[-1])

                    # iframe 찾기 및 전환
                    try:
                        WebDriverWait(self.driver, 5).until(
                            EC.frame_to_be_available_and_switch_to_it(
                                (By.ID, "lawService")
                            )
                        )
                    except:
                        pass

                    # 페이지 소스 파싱
                    html = self.driver.page_source
                    soup = BeautifulSoup(html, "html.parser")

                    # th 태그의 span.ble에서 법령 제목 추출
                    th_tag = soup.find("th")
                    law_title_text = ""
                    if th_tag:
                        ble_span = th_tag.find("span", class_="ble")
                        if ble_span:
                            law_title_text = ble_span.get_text(strip=True)

                    # 조문 내용 추출 (td.cne1의 모든 텍스트)
                    content_td = soup.find("td", class_="cne1")
                    content_text = ""
                    if content_td:
                        content_text = content_td.get_text(strip=True)

                    # ID는 법령명-조번호 형식으로 생성
                    article_match = re.search(r"제(\d+)조", link_text)
                    ref_id = (
                        f"{ref_law_title}-{article_match.group(1)}"
                        if article_match
                        else link_text
                    )

                    refs.append(
                        {
                            "label": link_text,
                            "law_title": law_title_text,
                            "id": ref_id,
                            "content": content_text,
                            "relation": "APPLICATION_OF_OTHER_LAW",
                            "entity": current_law_title,
                        }
                    )

                    print(f"    참조 수집: {link_text}")

                    # 원래 창으로 돌아가기
                    self.driver.close()
                    self.driver.switch_to.window(main_window)

                    # 원래 iframe으로 돌아가기
                    try:
                        self.driver.switch_to.default_content()
                        WebDriverWait(self.driver, 5).until(
                            EC.frame_to_be_available_and_switch_to_it(
                                (By.ID, "lawService")
                            )
                        )
                    except:
                        pass

            except Exception as e:
                print(f"    참조 크롤링 오류 ({link_text}): {e}")
                # 오류 발생 시 원래 창으로 복귀
                try:
                    windows = self.driver.window_handles
                    if len(windows) > 1:
                        self.driver.close()
                    self.driver.switch_to.window(main_window)
                    self.driver.switch_to.default_content()
                    WebDriverWait(self.driver, 5).until(
                        EC.frame_to_be_available_and_switch_to_it((By.ID, "lawService"))
                    )
                except:
                    pass

        return refs

    def save_to_json(self, filename="data/raw/law_data.json"):
        """JSON 파일로 저장"""
        save_to_json(self.data, filename)

    def save_to_csv(self, filename="data/raw/law_data.csv"):
        """CSV 파일로 저장"""
        save_to_csv(self.data, filename)

    def close(self):
        """드라이버 종료"""
        if self.driver:
            self.driver.quit()
            print("브라우저를 종료했습니다.")


def main():
    """메인 실행 함수"""
    # 여러 URL 리스트 - 수집할 법령 URL들을 여기에 추가하세요
    url_list = [
        # "https://www.law.go.kr/행정규칙/화학물질의분류·표시및물질안전보건자료에관한기준/(2025-50,20250806)",
        "https://www.law.go.kr/행정규칙/벌목표준안전작업지침/(2025-48,20250804)"
    ]

    scraper = LawScraper(headless=False)
    all_data = []  # 모든 법령 데이터를 합칠 리스트

    try:
        scraper.setup_driver()

        for idx, url in enumerate(url_list, 1):
            print(f"\n{'='*80}")
            print(f"[{idx}/{len(url_list)}] 처리 중")
            print(f"{'='*80}\n")

            try:
                scraper.fetch_law_page(url)
                law_data = scraper.parse_law_structure()

                # 현재 법령 데이터를 전체 리스트에 추가
                all_data.extend(law_data)

                print(f"\n[{idx}/{len(url_list)}] 완료: {len(law_data)}개 항목 수집")
                print(f"누적 데이터: {len(all_data)}개 항목")

            except Exception as e:
                print(f"\n[{idx}/{len(url_list)}] 오류 발생: {str(e)}")
                import traceback
                traceback.print_exc()
                continue  # 오류가 발생해도 다음 URL 계속 처리

        # 모든 데이터를 scraper.data에 저장
        scraper.data = all_data

        # 하나의 파일로 저장
        if all_data:
            scraper.save_to_json()
            scraper.save_to_csv()

            print(f"\n{'='*80}")
            print(f"전체 스크래핑 완료!")
            print(f"{'='*80}")
            print(f"총 처리 URL: {len(url_list)}개")
            print(f"총 수집 항목: {len(all_data)}개")

            # 법령별 통계
            law_counts = {}
            for item in all_data:
                law_title = item.get("law_title", "알 수 없음")
                law_counts[law_title] = law_counts.get(law_title, 0) + 1

            print(f"\n법령별 통계:")
            for law_title, count in sorted(law_counts.items()):
                print(f"  - {law_title}: {count}개")
        else:
            print("\n수집된 데이터가 없습니다.")

    except Exception as e:
        print(f"전체 오류 발생: {str(e)}")
        import traceback
        traceback.print_exc()

    finally:
        scraper.close()


if __name__ == "__main__":
    main()
