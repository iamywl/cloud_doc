# 이미지 변환기

사진을 **300px × 400px, 100KB 이내의 JPG** 파일로 변환해주는 GUI 프로그램입니다.
`이미지 선택` 버튼으로 이미지를 등록합니다.

> 이 프로젝트는 **conda 격리 환경**에서 동작하도록 구성되어 있습니다.
> 맥 시스템(Homebrew 등)은 전혀 건드리지 않으며, 모든 패키지는 conda 환경 안에만 설치됩니다.

## 사용법

### 1. conda 격리 환경 만들기

```bash
# tkinter + pillow 포함된 격리 환경 생성
conda create -n image_converter -y python=3.12 pillow

# 환경 활성화
conda activate image_converter
```

> 이미 `image_converter` 환경이 만들어져 있다면 생성 단계는 건너뛰고 활성화만 하면 됩니다.

### 2. 프로그램 실행

```bash
# 환경 활성화 상태에서
python image_converter.py
```

또는 활성화 없이 한 번에 실행:

```bash
/opt/anaconda3/envs/image_converter/bin/python image_converter.py
```

### 3. 이미지 변환하기

1. `이미지 선택` 버튼을 눌러 변환할 사진을 고릅니다.
2. 미리보기로 등록된 이미지를 확인합니다.
3. `변환하여 저장` 버튼을 눌러 저장 위치를 지정합니다.
4. **300×400 크기, 100KB 이내의 JPG** 파일이 생성됩니다.

## 지원 입력 형식

`jpg`, `jpeg`, `png`, `bmp`, `gif`, `webp`

## 동작 방식

- 모든 이미지를 정확히 **300×400px**로 리사이즈합니다.
- 투명 배경(PNG 등)은 흰색 배경으로 합성합니다.
- JPG 품질을 95부터 단계적으로 낮춰가며 **100KB 이내**가 되도록 저장합니다.

## 환경 삭제(정리)

더 이상 필요 없으면 격리 환경만 삭제하면 됩니다(시스템 무영향):

```bash
conda remove -n image_converter --all -y
```
