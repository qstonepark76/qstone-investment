# Q Stone Park Investment

Q Stone Park Stock Analyzer v3.3 DESIGN 05 사이트.

- GitHub Pages: https://qstonepark76.github.io/qstone-investment/
- 원천 분석 저장소: qstonepark76/qstone-stock-analyzer
- 상태: 정식 운영 중. 추천 이력은 2026-12-14 종가 기준부터 쌓이고 있습니다.

## 자료가 올라오는 순서

1. 원천 저장소가 평일 아침 KRX 시세를 확인하고 평가합니다. KRX는 전 거래일 자료를 오전 8시(KST) 이후 공개합니다.
2. 검사를 통과한 결과를 원천 저장소의 `v33-public-site` 브랜치에 저장합니다.
3. 이 저장소의 GitHub Actions(`Q Stone Park investment website`)가 새 결과를 확인해 사이트에 게시합니다. GitHub 사정으로 늦어질 수 있습니다.

휴장일에는 새 자료가 없으므로 직전 거래일 자료가 그대로 표시됩니다.

## 화면을 고칠 때

화면 원본은 이 저장소가 아니라 원천 저장소 `v33-public-site` 브랜치의 `index.html`입니다. 고친 뒤에는 같은 커밋에서 `manifest.json`의 `index.html` SHA-256 값도 바꿔야 합니다. 값이 다르면 게시가 중단됩니다.
