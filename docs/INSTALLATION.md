# Windows 처음 설치부터 개발 도구 준비까지

대상: 처음 개발하는 팀원, Windows x64 Intel/AMD PC. 확인일 2026-12-07. **이 문서의 설치 절차를 팀원 PC에서 실행한 것은 아니다.** 현재 PC의 성공 기록은 [ENVIRONMENT_CHECK.md](ENVIRONMENT_CHECK.md), 실제 오류 이력/대안은 [TROUBLESHOOTING.md](TROUBLESHOOTING.md)를 참고한다. 이미 목표 버전으로 설치된 도구는 재설치하지 않는다.

순서: PC 확인 → 가상화 → WSL 2 → Docker → Git/VS Code/Python/Node → [SETUP.md](SETUP.md). 관리자 권한 터미널은 WSL/Windows 기능 설치에만 사용한다. 프로젝트 개발은 일반 사용자 PowerShell을 기본으로 한다.

## 1. PC와 기존 설치 확인

**목적:** CPU/OS/권한이 Docker의 전제조건을 만족하는지 먼저 확인한다. 일반 PowerShell을 시작 메뉴에서 열고, 작업 폴더는 어디든 가능하다. 조회만 하므로 관리자·재부팅 불필요다.

```powershell
winver
Get-CimInstance Win32_OperatingSystem | Select-Object Caption, Version, BuildNumber, OSArchitecture
Get-CimInstance Win32_Processor | Select-Object Name, NumberOfCores, NumberOfLogicalProcessors
Get-CimInstance Win32_ComputerSystem | Select-Object Manufacturer, Model, @{Name='MemoryGB';Expression={[math]::Round($_.TotalPhysicalMemory/1GB)}}
Get-CimInstance Win32_BaseBoard | Select-Object Manufacturer, Product, Version
Get-Command git, code, python, py, node, npm, docker -ErrorAction SilentlyContinue | Select-Object Name, Source
```

CIM 조회가 정책으로 막히면 `msinfo32`의 시스템 요약에서 CPU/메모리/시스템 종류/베이스보드 제조사·제품을 확인한다. CPU가 Intel/AMD라고 OS가 반드시 x64인 것은 아니므로 OSArchitecture도 확인한다. ARM64 PC는 이 x64 설치 파일을 그대로 쓰지 말고 도구·이미지의 ARM 지원을 팀과 먼저 확인한다.

### OS와 Docker 요구사항

[Docker Windows 공식 설치 요구사항](https://docs.docker.com/desktop/setup/install/windows-install/)에는 WSL 2.1.5 이상, 64-bit CPU/SLAT, BIOS 가상화, 메모리 8GB 이상 등의 조건이 있다. 현재 표기된 x86 WSL backend 최소 build는 Windows 11 23H2(22631) 이상, Windows 10 22H2(19045)이다. Docker는 Microsoft의 지원 기간 내 OS를 지원한다는 조건도 있으므로 **build 번호만 맞으면 모든 Windows 10/11이 지원된다고 판단하지 않는다**. Linux 컨테이너만 사용하며 Home의 Windows 컨테이너 기능은 요구하지 않는다.

[Microsoft의 Windows 10 일반 지원은 2025-10-14 종료](https://support.microsoft.com/en-gb/windows/deployment/updates-lifecycle/windows-10-support-has-ended-on-october-14-2025)됐다. 2026년 새 설치는 현재 지원되는 Windows 11을 권장한다. 기존 Windows 10은 에디션/ESU·LTSC 상태와 Docker 최신 지원 조건을 따로 확인하고, 실행됐다는 사실을 공식 지원 보장으로 해석하지 않는다. 학교 PC의 OS 업그레이드는 관리자와 상의한다. Docker 설치 화면/요구사항은 이후 버전에 따라 바뀔 수 있다.

프로젝트 권장 사양은 메모리 16GB 이상, 디스크 여유 약 20GB 이상이다(팀 운영 권장치, Docker 공식 최소와 구분). 로컬 대형 임베딩 모델·GPU는 사용하지 않는다. 다음으로 진행할 기준은 지원 OS/아키텍처·메모리·관리자 설치 가능 여부 확인이다.

이미 설치된 도구는 다음 명령으로 버전을 확인한다. 없는 명령의 ‘인식되지 않음’은 아직 설치하지 않았다는 뜻일 수 있다.

```powershell
git --version
code --version
py -3.12 --version
python --version
node --version
npm.cmd --version
docker --version
```

목표는 Python 3.12.10, Node 24.18.0/npm 11.16.0이다. Git/VS Code는 동작하는 유지보수 버전이면 재설치하지 않는다. Python 3.13이 있어도 삭제하지 말고 3.12를 병렬 설치해 `py -3.12`로 선택한다. 다른 패치 버전은 혼자 바꾸지 않고 팀 기준을 확인한다.

## 2. CPU 가상화 활성화

**목적:** WSL 2가 하드웨어 가상화를 사용하게 한다. 먼저 Ctrl+Shift+Esc → 작업 관리자 → 성능 → CPU → **가상화: 사용**인지 본다. 이미 사용이면 BIOS를 바꾸지 않는다.

‘사용 안 함’이면 실행 중 작업을 저장하고 재부팅한다. 제조사 로고 때 Del/F2를 누르거나 Windows 설정 → 시스템/복구 → 고급 시작 → 지금 다시 시작 → 문제 해결 → 고급 옵션 → UEFI 펌웨어 설정으로 진입한다. Windows 10은 설정 → 업데이트 및 보안 → 복구에서 진입할 수 있다. 실제 단축키는 제조사 모델 설명서를 우선한다. 회사/학교 관리 BIOS라면 관리자에게 요청한다.

| 제조사 | 일반적인 메뉴 예(모든 모델 동일 아님) | 공식 근거 |
|---|---|---|
| ASUS | F7 Advanced → Advanced → CPU Configuration → Intel(VMX) Virtualization Technology / SVM Mode | [ASUS VT 안내](https://www.asus.com/np/support/faq/1045141/) |
| MSI | Advanced/OC → CPU Features 또는 Advanced CPU Configuration → Intel Virtualization Tech / SVM Mode | [Click BIOS 안내](https://it.msi.com/Landing/msi-click-bios-intel-amd-motherboard), [공식 SVM 문서](https://storage-asset.msi.com/global/picture/faq/10017910%402020-1217-0659-377092%40kb_01627_en.pdf) |
| GIGABYTE | Tweaker 또는 M.I.T. → Advanced CPU Settings → SVM Mode; Intel은 Virtualization 항목 검색 | [X570 공식 매뉴얼의 SVM 예](https://download.gigabyte.com/FileList/Manual/mb_manual_x570-aorus-master_1102_e.pdf) |
| ASRock | Advanced → CPU Configuration → SVM Mode / Intel Virtualization Technology | [공식 매뉴얼의 CPU Configuration 예](https://download.asrock.com/Manual/TRX40%20Taichi.pdf) |

Intel은 VT-x/Intel Virtualization Technology/VMX, AMD는 SVM Mode를 **Enabled**로 설정한다. VT-d/IOMMU는 다른 기능이며 이 항목만 켠 것으로 CPU 가상화가 완료된 것은 아니다. 가상화와 무관한 Secure Boot/TPM/디스크 모드/오버클럭은 변경하지 않는다. 설정이 안 보이면 모델별 공식 매뉴얼에서 찾고 임의 BIOS 업데이트를 하지 않는다.

F10 또는 Save Changes & Exit로 바꾼 항목만 저장 후 재부팅한다. 다시 작업 관리자에서 ‘가상화: 사용’을 확인하면 다음 단계로 간다. 이 제조사별 메뉴는 공식 예시이며 현재 팀원의 펌웨어에서 직접 확인한 경로는 아니다.

## 3. WSL 2 설치·업데이트

**목적:** Docker가 Linux 컨테이너를 실행할 기반을 만든다. 시작 메뉴에 PowerShell 입력 → 우클릭 → **관리자 권한으로 실행** → UAC 허용. 폴더는 어디든 가능하며 관리자 창의 system32에서 설치해도 된다. 프로젝트 명령은 나중에 프로젝트 폴더에서 실행한다.

현대 WSL의 Docker 전용 설치는 배포판 없이 진행할 수 있다. 아래를 실행한다.

```powershell
wsl --install --no-distribution
```

안내가 나오면 **Windows를 재부팅**한다. 기본 `wsl --install`은 WSL과 기본 Linux 배포판을 함께 설치하므로, Ubuntu에서 개발할 계획이 없다면 위의 `--no-distribution` 방식을 쓴다. [Docker WSL 안내](https://docs.docker.com/desktop/features/wsl/)에 따라 Docker를 쓰기 위해 개인 Ubuntu 배포판을 별도로 설치할 필요는 없다. Docker 내부 배포판은 Docker가 관리한다.

재부팅 후 관리자 PowerShell에서:

```powershell
wsl --update
wsl --set-default-version 2
wsl --version
wsl --status
```

정상 예시는 ‘WSL 버전: 2.x.x’, ‘커널 버전: …’, ‘기본 버전: 2’다. Docker 요구인 WSL 2.1.5 이상을 확인한다. 배포판을 설치하지 않았다면 `wsl -l -v`에 Ubuntu가 없거나 설치된 배포판 없음이 나와도 실패가 아니다. **WSL 애플리케이션 버전(2.x.x)과 각 배포판의 VERSION=2는 다른 값**이다.

### 명령의 목적과 실행 조건

| 명령 | 언제/왜 | 주의 |
|---|---|---|
| wsl --install | 최초 WSL/기능 설치, 기본 배포판도 설치 | 이미 정상인 PC에 반복 불필요 |
| wsl --status | 기본 버전·상태 조회 | 일반 PowerShell도 가능 |
| wsl --version | WSL 패키지·커널 구성 버전 조회 | 인식 안 되면 오래된 inbox WSL 가능 |
| wsl --update | WSL/커널 업데이트 | 관리자 요청 시 허용 |
| wsl --update --web-download | Store 경로가 실패할 때 웹 다운로드 업데이트 | 조직 네트워크 정책 확인 |
| wsl --shutdown | 모든 WSL VM 종료, 업데이트/일시 오류 후 재시작 준비 | 실행 중 Linux 작업 저장, Docker도 잠시 영향 |
| wsl --set-default-version 2 | 새 배포판의 기본 엔진을 WSL 2로 | 기존 VERSION=1 배포판을 자동 변환하지 않음 |

[Microsoft 설치 문서](https://learn.microsoft.com/en-us/windows/wsl/install), [명령별 설명](https://learn.microsoft.com/en-us/windows/wsl/basic-commands)을 기준으로 한다. 설치가 0.0%에 멈췄다고 같은 설치를 여러 창에서 동시에 실행하지 않는다.

### 오류 시 단계별 대안(이번 팀원 PC에서는 미실행)

1. `wsl --status`로 이미 설치된 부분이 있는지 확인하고 Windows Update·네트워크를 점검한다. Store 업데이트가 실패하면 `wsl --update --web-download`를 시도한다. Docker가 켜졌다면 먼저 정상 종료하고 필요 시 `wsl --shutdown` 후 재시도한다.
2. 가상 머신 플랫폼이 비활성이라는 오류가 있을 때만 관리자 PowerShell에서 아래 기능을 켜고 **재부팅**한다. 오래된 수동 설치 경로의 WSL 기능도 포함한다.

```powershell
dism.exe /online /enable-feature /featurename:VirtualMachinePlatform /all /norestart
dism.exe /online /enable-feature /featurename:Microsoft-Windows-Subsystem-Linux /all /norestart
```

3. `wsl --version`이나 `--web-download`가 인식되지 않거나 Store를 사용할 수 없으면 [Microsoft 공식 WSL Releases](https://github.com/microsoft/WSL/releases)에서 최신 **stable** release의 PC 아키텍처에 맞는 `.msi`(x64/arm64)를 선택한다. prerelease·Source code ZIP을 설치 파일로 고르지 않는다. Microsoft 서명/공식 배포인지 확인하고 다운로드한 MSI를 실행해 관리자 요청을 허용한다. 설치 안내에 따라 재부팅한 뒤 version/update/status를 다시 확인한다. 특정 최신 파일명을 이 문서에 고정하지 않는다.
4. ‘WSL 2 커널 파일을 찾을 수 없다’면 최신 WSL 패키지 업데이트를 우선한다. 오래된 inbox WSL을 유지해야 하는 환경만 [Microsoft 수동 설치의 kernel update 단계](https://learn.microsoft.com/en-us/windows/wsl/install-manual)에서 아키텍처가 맞는 커널 MSI를 사용한다. 일반 WSL MSI와 legacy kernel MSI는 서로 다른 설치 파일이다.
5. 0.0% 문제가 **Linux 배포판 다운로드** 단계라면 Microsoft는 `wsl --install --web-download -d <배포판>`을 안내한다. 이 프로젝트는 Ubuntu가 필수가 아니므로 그 명령을 이유 없이 실행하지 말고 WSL 패키지 자체와 배포판 다운로드 중 어느 단계인지 먼저 구분한다.

통과 기준: 재부팅 완료, 가상화 사용, WSL 2.1.5 이상·커널 버전 표시·기본 버전 2. 해결되지 않으면 정확한 오류 코드와 OS/build만 공유하고 환경을 지우거나 `wsl --unregister`로 우회하지 않는다.

## 4. Docker Desktop 설치

**목적:** DB 컨테이너와 Volume을 관리한다. [공식 Windows 설치 페이지](https://docs.docker.com/desktop/setup/install/windows-install/)의 Windows x86_64/AMD64 Installer를 받는다. 일반 사용자로 설치 파일을 실행하고 Windows가 요청할 때만 관리자 승인을 한다. 설치 방식/Windows 기능에 따라 관리자 또는 재부팅이 필요할 수 있다.

설치 화면에서 제공되는 경우 **Per-user installation**, **WSL 2 backend**를 선택한다. Windows Containers·Docker VMM은 이번 구성에 사용하지 않는다. Hyper-V를 별도로 선택할 이유가 없다. 바로가기는 선택이다. 버전에 따라 옵션 이름/배치가 다르며 per-user 방식이 보이지 않으면 공식 설치 모드 안내를 확인한다. per-user 설치라도 WSL/Windows 기능 활성화는 관리자 작업일 수 있다. 재부팅 요청이 있으면 완료한 후 진행한다.

시작 메뉴 → Docker Desktop을 실행한다. 필요한 약관/조직 정책을 확인하고 Settings에서 WSL 2 기반 Linux 컨테이너인지 본다. Engine running 또는 엔진 실행 중 표시를 기다린다. Kubernetes 등 추가 기능은 켜지 않는다.

**일반 PowerShell**, 어느 폴더에서든:

```powershell
docker --version
docker compose version
docker info
docker run --rm hello-world
```

정상 예시: Docker version …, Docker Compose version …, docker info에 Server 정보, 마지막 명령에 **Hello from Docker!**. 최초 ‘Unable to find image locally’ 뒤 다운로드되는 것은 정상이다. `--rm`은 이 일회용 테스트 컨테이너만 제거한다. PostgreSQL 환경을 만들었다는 뜻은 아니며 다음 SETUP 단계에서 별도로 구성한다.

실패 시: `Virtualization is disabled in firmware`는 2절, WSL 관련 오류는 3절로 돌아간다. Engine stopped/daemon 연결 실패는 Desktop 실행·Linux backend·재부팅 상태를 확인한다. 명령 미인식은 모든 터미널/VS Code를 닫았다 다시 열고 설치 경로를 확인한다. 이미지 다운로드 실패는 네트워크/프록시/Docker 상태와 일시 제한을 점검하고 무작정 재설치하지 않는다. 자세한 분기는 TROUBLESHOOTING.md에 있다. info/config 출력은 공유 전 민감 정보를 확인한다.

통과 기준은 hello-world 성공이다. 이후 개발할 때도 Docker Desktop이 실행 중이어야 한다.

## 5. Git 설치

**목적:** 코드 clone·브랜치·변경 관리를 한다. [Git 공식 Windows 다운로드](https://git-scm.com/install/windows)에서 x64 Setup을 받는다. 이미 git --version이 정상이라면 유지한다. 설치 중 VS Code가 아직 없으면 기본 편집기는 우선 설치 기본값을 두고 나중에 바꿀 수 있다.

PATH 선택 화면에서는 ‘Git from the command line and also from 3rd-party software’를 선택해 PowerShell에서도 사용한다. Git Bash·Git Credential Manager는 기본 선택을 유지한다. 그 외 줄바꿈 등은 팀 기존 설정을 따르고 지금 저장소 전체의 line ending을 변환하지 않는다. 일반 설치 파일을 실행하되 all-users 설치의 UAC 요청이 있을 수 있다. 보통 재부팅 대신 새 터미널이면 충분하다.

```powershell
git --version
```

정상은 `git version 2.…windows.…`. 안 되면 새 터미널에서 Get-Command git로 설치 위치를 확인한다. Git Bash는 시작 메뉴에서 열거나 폴더 우클릭의 Open Git Bash here를 사용한다. WSL Ubuntu 터미널과 Git Bash는 다르며 Windows Python/Node로 개발할 때 혼용하지 않는다. Git 설정·clone은 SETUP.md로 이어진다.

## 6. Visual Studio Code 설치

**목적:** 폴더·코드·터미널을 한곳에서 사용한다. [VS Code 공식 다운로드](https://code.visualstudio.com/download)의 Windows x64 User Installer 권장. 일반 사용자 설치, 관리자 불필요(User Installer), 보통 재부팅 불필요다. PATH 추가를 선택하고 폴더 열기 컨텍스트 메뉴는 선택한다. 이미 설치됐다면 유지한다. [공식 Windows 설치 안내](https://code.visualstudio.com/docs/setup/windows) 참고.

새 PowerShell에서 `code --version`이 버전을 보여 주면 통과다. 인식되지 않으면 VS Code와 터미널을 다시 열고, 앱 File → Open Folder로 열어도 된다. Terminal → New Terminal에서 PowerShell을 선택한다. 권장 확장은 Microsoft Python, Pylance, Vue - Official이다. Vetur와 Vue - Official을 동시에 활성화하지 않는다. EditorConfig는 팀 설정이 생길 때 선택한다. 확장 설치를 서비스 의존성 설치와 혼동하지 않는다.

## 7. Python 3.12.10 설치

**목적:** Django/데이터 스크립트를 실행한다. [Python 3.12.10 공식 릴리스](https://www.python.org/downloads/release/python-31210/) Files에서 **Windows installer (64-bit)**를 고른다. embeddable ZIP이나 Python Install Manager 자체를 3.12.10 설치 파일로 혼동하지 않는다. 더 최신 보안 패치가 있지만 이번 팀 재현 기준은 3.12.10이며 업그레이드는 따로 합의한다.

첫 화면에서 **Add python.exe to PATH**를 체크한다. 일반 사용자 Install Now를 사용하고 launcher 옵션이 제공되면 포함한다. 기존 다른 Python을 삭제할 필요는 없다. 관리자 옵션/경로 길이 제한 해제는 시스템 정책에 따라 요청될 수 있으나 Django 개발 자체는 일반 권한으로 한다. 설치 후 새 터미널을 열고:

```powershell
py -3.12 --version
python --version
py -3.12 -m pip --version
```

정상은 `Python 3.12.10` 및 pip …(python 3.12). python이 기존 3.13을 가리켜도 `py -3.12`가 맞으면 프로젝트 가상환경을 정확히 만들 수 있다. py가 없으면 `%LOCALAPPDATA%\Programs\Python\Python312\python.exe` 실제 설치 경로를 확인하고 PowerShell `& "전체경로" --version`으로 실행한다. python이 Store를 열면 Windows 앱 실행 별칭과 Get-Command python의 우선 경로를 확인한다. 다른 프로그램의 Python 폴더를 임의 삭제하지 않는다.

통과 기준은 3.12.10 실행 가능. 가상환경은 clone 후 SETUP.md에서 만든다.

## 8. Node.js/npm 설치

**목적:** Vue/Vite 개발 서버와 빌드를 실행한다. 기준은 저장소 frontend/.nvmrc와 실측 기록의 **Node v24.18.0 / npm 11.16.0**이다. [공식 해당 버전 다운로드](https://nodejs.org/en/download/archive/v24.18.0)에서 Windows x64 `.msi`를 선택한다. 이미 이 버전이면 재설치하지 않는다.

Node runtime/npm/PATH 기본 옵션을 유지한다. optional native build tools 설치는 현재 Vue 최소 구성에 필요하지 않아 선택하지 않아도 된다. MSI는 UAC를 요청할 수 있다. 보통 재부팅 불필요, 새 터미널 필요다. 여러 버전 관리자를 동시에 설치하지 않는다. `.nvmrc`는 버전 문서이지 Windows에서 자동 전환하는 실행 파일이 아니다.

```powershell
node --version
npm.cmd --version
```

정상 출력은 `v24.18.0`, `11.16.0`. npm.ps1 실행 정책 오류는 `npm.cmd`를 사용한다. 버전이 다르면 Get-Command node/npm으로 PATH 중복을 확인하고 팀 기준 버전으로 선택한다. node_modules/lock 파일을 지워서 버전 차이를 숨기지 않는다.

## 9. 설치 단계 완료 기준

가상화 사용·WSL/커널/기본버전 2·Docker hello-world·Git·VS Code·Python 3.12.10·Node/npm 확인까지 끝났으면 [SETUP.md](SETUP.md)로 이동한다. Windows 기능·BIOS·설치 파일 변경은 각 단계에서 필요한 재부팅을 끝낸 뒤 확인한다. 이후 프로젝트 명령을 관리자 system32 창에서 실행하지 않는다. 전체 체크리스트는 SETUP.md 마지막에 있다.
