"""
데이터 저장 유틸리티
"""

import os
import json
import pandas as pd


def save_to_json(data, filename="data/raw/law_data.json"):
    """
    JSON 파일로 저장
    
    Args:
        data: 저장할 데이터
        filename: 파일 경로
    """
    os.makedirs(os.path.dirname(filename), exist_ok=True)

    with open(filename, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"데이터를 {filename}에 저장했습니다.")
    
    # 통계 정보 출력
    level_counts = {}
    for item in data:
        level = item.get("level", "unknown")
        level_counts[level] = level_counts.get(level, 0) + 1
    
    print("\n데이터 통계:")
    for level, count in level_counts.items():
        print(f"  {level}: {count}개")


def save_to_csv(data, filename="data/raw/law_data.csv"):
    """
    CSV 파일로 저장
    
    Args:
        data: 저장할 데이터
        filename: 파일 경로
    """
    os.makedirs(os.path.dirname(filename), exist_ok=True)

    # CSV용 데이터 변환 (refs와 children_id를 문자열로 변환)
    csv_data = []
    for item in data:
        csv_item = item.copy()
        csv_item["children_id"] = "|".join(csv_item.get("children_id", []))
        csv_item["refs"] = json.dumps(csv_item.get("refs", []), ensure_ascii=False)
        csv_data.append(csv_item)
    
    df = pd.DataFrame(csv_data)
    df.to_csv(filename, index=False, encoding="utf-8-sig")
    print(f"데이터를 {filename}에 저장했습니다.")
