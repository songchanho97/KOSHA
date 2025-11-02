"""
법령 참조 추출 및 크롤링
"""

import re
import time
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from bs4 import BeautifulSoup


def extract_and_crawl_references(driver, element, current_law_title, text):
    """
    법령 참조 추출 및 참조된 법령의 상세 내용 크롤링
    
    Args:
        driver: Selenium WebDriver
        element: BeautifulSoup 요소
        current_law_title: 현재 법령 제목
        text: 텍스트 내용
        
    Returns:
        list: 참조 정보 리스트 (상세 내용 포함)
    """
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
                detailed_content = crawl_reference_detail(driver, link)
                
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
                        "detailed_content": None
                    })
    
    return refs


def crawl_reference_detail(driver, link_element):
    """
    참조 링크를 클릭하여 상세 내용 크롤링
    
    Args:
        driver: Selenium WebDriver
        link_element: 클릭할 링크 요소
        
    Returns:
        dict: 상세 법령 내용
    """
    try:
        # 현재 창 핸들 저장
        main_window = driver.current_window_handle
        
        # JavaScript로 링크 클릭
        onclick = link_element.get("onclick", "")
        if not onclick:
            return None
        
        driver.execute_script(onclick.replace("javascript:", ""))
        time.sleep(2)
        
        # 새 창으로 전환
        windows = driver.window_handles
        if len(windows) > 1:
            driver.switch_to.window(windows[-1])
            
            # iframe 찾기 및 전환
            try:
                WebDriverWait(driver, 5).until(
                    EC.frame_to_be_available_and_switch_to_it((By.ID, "lawService"))
                )
            except:
                pass
            
            # 페이지 소스 파싱
            html = driver.page_source
            soup = BeautifulSoup(html, "html.parser")
            
            # 법령 제목 추출
            law_title_elem = soup.find("span", class_="ble")
            law_title = law_title_elem.get_text(strip=True) if law_title_elem else ""
            
            # 조문 내용 추출
            articles_content = []
            law_content_div = soup.find("td", class_="cne1")
            
            if law_content_div:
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
                        articles_content.append({"type": "조", "text": text})
                    # 항 (pty1_de2)
                    elif "pty1_de2" in p_class:
                        articles_content.append({"type": "항", "text": text})
                    # 호 (pty1_de2h)
                    elif "pty1_de2h" in p_class:
                        articles_content.append({"type": "호", "text": text})
            
            # 원래 창으로 돌아가기
            driver.close()
            driver.switch_to.window(main_window)
            
            # 원래 iframe으로 돌아가기
            try:
                driver.switch_to.default_content()
                WebDriverWait(driver, 5).until(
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
        # 오류 발생 시 원래 창으로 복귀
        try:
            if len(driver.window_handles) > 1:
                driver.close()
            driver.switch_to.window(main_window)
            driver.switch_to.default_content()
            WebDriverWait(driver, 5).until(
                EC.frame_to_be_available_and_switch_to_it((By.ID, "lawService"))
            )
        except:
            pass
        return None
