# W&B Metric Export Tool

W&B run history를 metric별 CSV 파일로 나누어 저장하는 로컬 도구입니다.

## 흐름

```text
1. Python 확인
2. wandb 패키지 없으면 설치할지 물어봄
3. W&B 로그인 상태 확인
4. 로그인 안 되어 있으면 로그인 요청
5. 이미 로그인되어 있으면 바로 넘어감
6. 메뉴 표시
7. 사용자가 선택한 기능 수행
```

## 마우스로 실행

가장 쉬운 방법:

```text
wbe.bat 더블클릭
```

## 메뉴:

```text
1. List recent runs
2. Search runs by name
3. Export ALL scalar metrics from a run
4. Export train/* and val/* metrics from a run
5. Export selected metrics from a run
6. Re-login to W&B
7. Help
0. Exit
```

## 짧은 명령어

긴 파일명 대신 `wbe.py`를 쓰면 됩니다.

```powershell
python .\wbe.py --help
```

## 로그인

```powershell
python .\wbe.py login
```

다시 로그인해야 하면:

```powershell
python .\wbe.py login --relogin
```

## 최근 run 확인

```powershell
python .\wbe.py list-runs
```

이름 일부로 찾기:

```powershell
python .\wbe.py list-runs --name oi150k
```

## 모든 scalar chart metric 내보내기

run id 또는 run 이름을 `--run`에 넣습니다.

```powershell
python .\wbe.py export --run hwltcbtm --mode all
```

또는 run 이름:

```powershell
python .\wbe.py export --run 'name' --mode all
```

출력 예:

```text
C:\Users\Ltp\Downloads\myfolder\wandb_exports\
  myProject\
    myModel\
      lr.csv
      loss.csv
      logit_scale.csv
    val\
      I2T_R_at_10.csv
      competition_I2T_text_R_at_10.csv
    _manifest.json
    _columns.txt
    _summary.json
    _config.json
```

## 원하는 metric만 내보내기

정확한 metric 이름:

```powershell
python .\wbe.py export --run hwltcbtm --mode metrics --metrics train/lr train/loss val/competition_I2T_text_R@10
```

쉼표로 한 번에 지정:

```powershell
python .\wbe.py export --run hwltcbtm --mode metrics --metrics "train/lr,train/loss,val/competition_I2T_text_R@10"
```

glob 패턴:

```powershell
python .\wbe.py export --run hwltcbtm --mode metrics --metrics "train/*" "val/*"
```

## 출력 위치 변경

```powershell
python .\wbe.py export --run hwltcbtm --mode all --out-dir C:\Users\Downloads\wandb_exports
```
