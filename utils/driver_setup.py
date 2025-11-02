"""
Selenium WebDriver 설정 및 관리
"""

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
import time


def setup_chrome_driver(headless=False):
    """
    Chrome 드라이버 설정
    
    Args:
        headless (bool): 헤드리스 모드 여부
        
    Returns:
        webdriver.Chrome: 설정된 Chrome 드라이버
    """
    chrome_options = Options()
    if headless:
        chrome_options.add_argument("--headless")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--disable-blink-features=AutomationControlled")
    chrome_options.add_argument(
        "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )

    driver = webdriver.Chrome(options=chrome_options)
    driver.implicitly_wait(10)
    return driver


def fetch_law_page(driver, url):
    """
    법령 페이지 로드 및 iframe 전환
    
    Args:
        driver: Selenium WebDriver
        url (str): 법령 URL
    """
    print(f"법령 페이지 접속 중: {url}")
    driver.get(url)

    # 페이지 로드 대기
    try:
        WebDriverWait(driver, 20).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
        print("페이지 로드 완료 (body 태그 발견)")
    except Exception as e:
        print(f"페이지 로드 대기 중 오류: {e}")

    # iframe으로 전환
    try:
        WebDriverWait(driver, 20).until(
            EC.frame_to_be_available_and_switch_to_it((By.ID, "lawService"))
        )
        print("iframe으로 전환 완료")
    except Exception as e:
        print(f"iframe 전환 중 오류: {e}")

    # JavaScript 실행 완료 대기
    time.sleep(3)
    
    ready_state = driver.execute_script("return document.readyState")
    print(f"페이지 상태: {ready_state}")
