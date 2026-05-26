import requests
import json

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL_NAME = "llama3.1:8b"

# OriginPro에서 100% 안전한 심볼 (1~5번)
SAFE_SYMBOLS = [1, 2, 3, 4, 5]

def get_3_publication_variants(plot_pairs):
    if not plot_pairs: return []
    num = len(plot_pairs)
    
    prompt = f"""
    [TASK] Propose 3 professional plot design variants for {num} data series.
    [REQUIREMENT] For each variant, you MUST provide exactly {num} DIFFERENT colors and {num} DIFFERENT symbol integers (choose from {SAFE_SYMBOLS}).
    
    Return ONLY a JSON list of 3 objects:
    [
      {{
        "title": "Style Name",
        "colors": ["#HEX1", "#HEX2", ...],
        "symbols": [int1, int2, ...],
        "analysis": "Brief reason"
      }},
      ...
    ]
    """
    print(f"[DEBUG] AI 시안 생성 요청 중... (모델: {MODEL_NAME})")
    try:
        payload = { "model": MODEL_NAME, "prompt": prompt, "stream": False, "format": "json" }
        response = requests.post(OLLAMA_URL, json=payload, timeout=10)
        if response.status_code == 200:
            print("[DEBUG] AI 시안 수신 성공")
            suggestions = json.loads(response.json().get('response', '[]'))
            return finalize_v38(suggestions, plot_pairs)
    except Exception as e:
        print(f"[DEBUG] AI 시안 생성 실패 (백업 사용): {e}")
        pass

    # 백업 프리셋
    backups = [
        {"title": "Classic Publication", "colors": ["#000000", "#FF0000", "#0000FF", "#008000"], "symbols": [2, 1, 3, 5], "analysis": "High contrast."},
        {"title": "Tech Engineering", "colors": ["#003f5c", "#58508d", "#bc5090", "#ff6361"], "symbols": [1, 2, 5, 3], "analysis": "Modern palette."},
        {"title": "Modern Academic", "colors": ["#2f4b7c", "#665191", "#a05195", "#d45087"], "symbols": [5, 3, 2, 1], "analysis": "Data focused."}
    ]
    return finalize_v38(backups, plot_pairs)

def finalize_v38(suggestions, pairs):
    variants = []
    for sug in suggestions:
        styles = []
        cols = sug.get('colors', ["#000000"] * len(pairs))
        syms = sug.get('symbols', [2] * len(pairs))
        
        while len(cols) < len(pairs): cols.append("#000000")
        while len(syms) < len(pairs): syms.append(2)

        for i in range(len(pairs)):
            # 색상은 리스트에서 하나씩 가져오기
            c = cols[i]
            # 심볼 번호 안전 범위 강제 필터링 및 고유 배정
            try:
                s = int(syms[i])
                if s not in SAFE_SYMBOLS: s = SAFE_SYMBOLS[i % len(SAFE_SYMBOLS)]
            except:
                s = SAFE_SYMBOLS[i % len(SAFE_SYMBOLS)]

            styles.append({
                "color": c,
                "symbol": s
                # plot_type과 line_type은 app.py에서 사용자 설정을 바탕으로 덮어씀
            })
        variants.append({"name": sug.get('title', 'AI 시안'), "reason": sug.get('analysis', '전문가 추천'), "styles": styles})
    return variants
