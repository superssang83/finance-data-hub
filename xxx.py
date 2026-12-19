from urllib.parse import parse_qs, urlparse

# 경로(/search)와 쿼리 스트링(? 뒤의 값)이 포함된 완전한 URL
url = "https://example.com"

# 1. URL 분리
parsed_url = urlparse(url)

print("도메인(netloc):", parsed_url.netloc)
print("경로(path):", parsed_url.path)
print("쿼리(query):", parsed_url.query)

print("-" * 30)

# 2. 쿼리 스트링 파싱
query_params = parse_qs(parsed_url.query)
print("파싱된 파라미터:", query_params)

# 3. KeyError 방지를 위해 .get() 사용
q_list = query_params.get("q", [])
print("검색어(q):", q_list[0] if q_list else "없음")
print("태그 목록(tag):", query_params.get("tag", []))
