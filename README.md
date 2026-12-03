# LLM Eval Lab

같은 입력으로 프롬프트나 모델을 다시 실행해 결과 변화를 확인하는 로컬 평가 실습입니다. 첫 평가 대상은 [Local iOS Log Analyzer](https://github.com/RaeBaek/local-ios-log-analyzer)입니다. 평가 스크립트가 분석기를 샘플마다 실행하고, 실제 출력을 기대 결과와 비교해 터미널과 JSON 파일에 기록합니다.

## 평가하는 항목

| 항목 | 사례 수 | 채점 기준 |
| --- | ---: | --- |
| 실패 여부 | 5 | 정상 로그와 실패 로그를 구분하는지 확인합니다. |
| 근거 줄 | 3 | 첫 실패의 줄 번호와 원문이 샘플 파일과 일치하는지 확인합니다. |
| 모델 확인 항목 | 2 | 타임아웃과 디코딩 실패에서 각각 기대한 다음 확인 항목을 고르는지 확인합니다. |

실패 여부와 근거 줄은 분석기의 Python 로직을 평가합니다. 모델끼리 비교할 때는 **모델 확인 항목**의 결과를 봅니다. `samples/`에는 정상 빈 결과, 시스템 메시지가 섞인 성공, 오프라인, 타임아웃, 디코딩 실패 로그가 있습니다. 기대 결과는 [eval_cases.json](./eval_cases.json)에 있습니다.

## 준비

Python 3.9 이상과 `openai` 패키지가 필요합니다. 이미 `local-llm-lab`에 가상환경을 만들었다면 그 환경을 재사용할 수 있습니다. 아래 명령은 `llm-eval-lab` 폴더에서 실행합니다.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install openai
```

기본 경로를 사용하려면 `local-ios-log-analyzer`를 이 폴더와 나란히 둡니다. 분석기가 없다면 `git clone https://github.com/RaeBaek/local-ios-log-analyzer.git ../local-ios-log-analyzer`로 내려받을 수 있습니다. 다른 위치에 있다면 `--analyzer` 뒤에 `analyze_log.py`의 경로를 지정하세요.

```text
작업 폴더/
├── llm-eval-lab/
└── local-ios-log-analyzer/
    └── analyze_log.py
```

모델 항목까지 채점하려면 Ollama를 실행하고 사용할 모델을 받습니다. 포함된 샘플을 평가하는 데 Xcode나 시뮬레이터는 필요하지 않습니다.

```bash
ollama pull qwen2.5:7b
ollama pull qwen2.5:3b
```

## 기준 점수와 후보 비교

먼저 분석기의 기본 모델인 `qwen2.5:7b`로 기준 결과를 저장합니다. 같은 샘플로 3B 모델을 실행해 별도 파일에 기록합니다.

```bash
python evaluate.py --output baseline-7b.json
python evaluate.py --model qwen2.5:3b --output candidate-3b.json
```

`--model`을 사용하려면 분석기 쪽 `analyze_log.py`도 `--model`을 지원해야 합니다. 현재 비교에는 이 옵션이 추가된 로컬 분석기를 사용했습니다. GitHub에 게시된 초기 분석기는 기본 모델 평가에 사용할 수 있으며, 3B 비교에는 옵션이 반영된 버전이 필요합니다.

터미널에는 케이스별 통과·실패 이유와 합계가 나옵니다. JSON의 `summary`에는 항목별 통과·실패·미평가 건수가, `cases`에는 각 샘플의 상세 결과가 저장됩니다. Ollama에 접속할 수 없거나 해당 모델을 호출할 수 없으면 Python 항목은 채점하고 모델 항목은 미평가로 표시합니다.

| 종료 코드 | 의미 |
| --- | --- |
| `0` | 전체 통과 |
| `1` | 실패 항목 있음 |
| `2` | 실패 없이 미평가 항목 있음 |

## 첫 실험 결과

| 평가 항목 | `qwen2.5:7b` | `qwen2.5:3b` |
| --- | ---: | ---: |
| 실패 여부 | 5/5 | 5/5 |
| 근거 줄 | 3/3 | 3/3 |
| 모델 확인 항목 | 2/2 | 2/2 |

두 모델 모두 타임아웃과 디코딩 실패에서 기대한 확인 항목을 골랐습니다. 결과는 이 두 모델 판단 사례에 해당합니다. 새 로그에서 오판이 발생하면 해당 로그와 기대 결과를 추가하고 같은 샘플로 다시 실행합니다. 이 실습은 로컬에서 실행하며 GitHub Actions 채점은 포함하지 않습니다.
