"""
데이터 저장 유틸리티
"""

import os
import json
import pandas as pd


def save_to_json(data, filename="data/raw/law_data.json"):
    """
    JSON 파일로 저장 (기존 데이터에 추가)

    Args:
        data: 저장할 데이터
        filename: 파일 경로
    """
    existing_data = []

    # 기존 파일이 있으면 읽기
    if os.path.exists(filename):
        try:
            with open(filename, "r", encoding="utf-8") as f:
                existing_data = json.load(f)
            print(f"기존 데이터 {len(existing_data)}개 항목 로드")
        except Exception as e:
            print(f"기존 파일 읽기 오류: {e}")
            existing_data = []

    # 기존 데이터 + 새 데이터 합치기
    all_data = existing_data + data

    # 중복 제거 (id 기준)
    seen_ids = set()
    unique_data = []
    for item in all_data:
        item_id = item.get("id")
        if item_id and item_id not in seen_ids:
            unique_data.append(item)
            seen_ids.add(item_id)
        elif not item_id:
            unique_data.append(item)  # id가 없는 경우도 포함

    # 저장
    os.makedirs(os.path.dirname(filename), exist_ok=True)

    with open(filename, "w", encoding="utf-8") as f:
        json.dump(unique_data, f, ensure_ascii=False, indent=2)

    duplicates_removed = len(all_data) - len(unique_data)
    print(f"✓ JSON 저장 완료: {filename}")
    print(f"  - 총 {len(unique_data)}개 항목")
    print(f"  - 새로 추가: {len(data)}개")
    print(f"  - 중복 제거: {duplicates_removed}개")

    # 통계 정보 출력
    level_counts = {}
    for item in unique_data:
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
