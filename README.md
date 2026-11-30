# Student 1 — Thermal Verification

## 1. Структура проекта

```text
S1-work/
├── FIP-1.0/                              # Исходный пакет FIP-1.0
├── cases/
│   ├── 00_adiabatic_cube/                # Case 00
│   │   ├── 0/
│   │   ├── constant/
│   │   ├── system/
│   │   ├── Allrun
│   │   └── Allclean
│   └── 01_flux_1d/                       # Case 01
│       ├── 0/
│       ├── constant/
│       ├── system/
│       ├── logs/
│       ├── Allrun
│       └── Allclean
├── doc/
│   ├── 00_adiabatic_cube.md              # Документация Case 00
│   └── 01_flux_1d.md                     # Документация Case 01
├── env/                                  # Сведения об окружении и проверках
├── results/
│   ├── temperature.csv                   # Температурные данные Case 00
│   ├── T_vs_time.png                     # График Case 00
│   ├── case01_comparison.csv             # Сравнение Case 01
│   ├── case01_summary.csv                # Сводка ошибок Case 01
│   ├── case01_comparison.png             # Общий график сравнения Case 01
│   ├── case01_three_profiles.png         # T(z) аналитика в три момента времени
│   └── case01_full_depth/                # Доп. проверка на глубине 20 мм
├── scripts/
│   ├── extract_temperature.py            # Извлечение температуры Case 00
│   ├── plot_temperature.py               # Построение графика Case 00
│   └── compare_case01.py                 # Сравнение Case 01 с аналитикой
├── Allclean                              # Очистка Case 00
├── Allrun                                # Запуск Case 00
├── meta.json                             # Метаданные Case 00
└── README.md
```

Каталог `FIP-1.0` содержит исходные данные о материале и технологическом режиме. Файлы этого каталога не изменялись.

Расчётные случаи имеют отдельные сценарии запуска и очистки. Корневые `Allrun` и `Allclean` используются для Case 00, а соответствующие скрипты Case 01 находятся в `cases/01_flux_1d/`.

## 2. Работа в WSL2

Основной вариант запуска проекта — WSL2 с Ubuntu и OpenFOAM v2406.

### 2.1. Клонирование репозитория

```bash
git clone https://github.com/vldzmtv/student1-thermal.git S1-work
cd S1-work
```

### 2.2. Загрузка окружения OpenFOAM

```bash
source /usr/lib/openfoam/openfoam2406/etc/bashrc
```

Проверить версию:

```bash
echo "$WM_PROJECT_VERSION"
```

Ожидаемая версия — `v2406`.

### 2.3. Настройка Python

Создать виртуальное окружение:

```bash
python3 -m venv .venv
```

Активировать его:

```bash
source .venv/bin/activate
```

Установить зависимости:

```bash
python -m pip install --upgrade pip
pip install -r env/pip-freeze.txt
```

Проверить установленные пакеты:

```bash
pip freeze
```

## 3. Работа через Docker

Альтернативный вариант запуска — контейнер `opencfd/openfoam-dev:2406`. Он позволяет использовать OpenFOAM v2406 без отдельной установки OpenFOAM в WSL2.

### 3.1. Создание контейнера

Команды выполняются из корневой директории репозитория на хостовой системе:

```bash
docker run -d \
    --name openfoam2406-s1 \
    -v "$PWD:/home/openfoam/S1-work" \
    -w /home/openfoam/S1-work \
    opencfd/openfoam-dev:2406 \
    sleep infinity
```

Параметры:

- `-v` — подключает локальную директорию проекта к контейнеру;
- `-w` — задаёт рабочую директорию внутри контейнера;
- `sleep infinity` — оставляет контейнер запущенным.

Локальные файлы проекта доступны внутри контейнера по пути `/home/openfoam/S1-work`.

### 3.2. Вход в контейнер

```bash
docker exec -it -u ubuntu openfoam2406-s1 bash
```

Загрузить окружение OpenFOAM:

```bash
source /usr/lib/openfoam/openfoam2406/etc/bashrc
```

Перейти в корневую директорию проекта:

```bash
cd /home/openfoam/S1-work
```

Проверить версию OpenFOAM:

```bash
echo "$WM_PROJECT_VERSION"
```

Ожидаемая версия — `v2406`.

### 3.3. Настройка Python

В исходном Docker-образе `opencfd/openfoam-dev:2406` Python может отсутствовать. Перед созданием виртуального окружения необходимо установить системные пакеты `python3` и `python3-venv`.

Установка выполняется от имени `root` на хостовой системе:

```bash
docker exec -u root openfoam2406-s1 bash -c '
apt-get update
apt-get install -y python3 python3-venv
'
```

После установки перейти в контейнер под пользователем `ubuntu` и перейти в корневую директорию проекта.

Создать виртуальное окружение:

```bash
python3 -m venv .venv
```

Установить зависимости:

```bash
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r env/pip-freeze.txt
```

Проверить установленные пакеты:

```bash
.venv/bin/python -m pip check
```

Ожидаемый результат:

```text
No broken requirements found.
```

Виртуальное окружение создаётся отдельно внутри Docker-контейнера и не является общим с окружением WSL2.

Если контейнер уже создан и запущен, повторно выполнять `docker run` не нужно. Для повторного входа используется команда `docker exec`.

## 4. Документация расчётных случаев

Подробное описание постановки задач, математических моделей, аналитических решений, результатов моделирования и дополнительных проверок приведено в документации:

- [Case 00 — Adiabatic Cube](doc/00_adiabatic_cube.md);
- [Case 01 — 1D Flux](doc/01_flux_1d.md).

## 5. Запуск Case 00 — Adiabatic Cube

Для запуска Case 00 необходимо находиться в корневой директории проекта и загрузить окружение OpenFOAM.

```bash
source /usr/lib/openfoam/openfoam2406/etc/bashrc
```

Запуск расчёта:

```bash
./Allrun
```

Сценарий выполняет расчёт Case 00 и обработку полученных результатов.

Результаты сохраняются в:

- `results/temperature.csv` — температурные данные;
- `results/T_vs_time.png` — график изменения температуры.

Очистка результатов Case 00:

```bash
./Allclean
```

Корневые сценарии `Allrun` и `Allclean` не запускают и не очищают Case 01.

## 6. Запуск Case 01 — 1D Flux

Case 01 предназначен для проверки решения уравнения теплопроводности при воздействии постоянного теплового потока на поверхность тела.

Для запуска необходимо загрузить окружение OpenFOAM:

```bash
source /usr/lib/openfoam/openfoam2406/etc/bashrc
```

Запуск расчёта:

```bash
cases/01_flux_1d/Allrun
```

Сценарий выполняет следующие операции:

1. Построение расчётной сетки с помощью `blockMesh`.
2. Проверку сетки с помощью `checkMesh`.
3. Решение уравнения теплопроводности с помощью `laplacianFoam`.
4. Запись центров ячеек для последующего сравнения.
5. Сравнение численного решения с аналитическим с помощью `scripts/compare_case01.py`.

Результаты основной проверки сохраняются в:

- `results/case01_comparison.csv` — подробные данные сравнения;
- `results/case01_summary.csv` — сводные показатели погрешности;
- `results/case01_comparison.png` — общий график сравнения численного и аналитического решений с оценкой ошибки;
- `results/case01_three_profiles.png` — температурные профили OpenFOAM и аналитического решения при t = 0.1, 0.3 и 0.5 с.

Дополнительные результаты проверки по всей глубине расчётной области сохраняются в `results/case01_full_depth/`.

Очистка результатов Case 01:

```bash
cases/01_flux_1d/Allclean
```

Сценарии Case 01 независимы от корневых `Allrun` и `Allclean`, используемых для Case 00.

## 7. Проверка FIP-1.0

Для проверки исходных данных FIP-1.0 используется скрипт:

```bash
python3 FIP-1.0/check/verify_fip.py
```

При использовании виртуального окружения:

```bash
.venv/bin/python FIP-1.0/check/verify_fip.py
```

Результат проверки сохраняется в:

```text
env/fip-verification.log
```

Ожидаемый итог успешной проверки:

```text
FIP RESULT: OK
```

Проверка FIP-1.0 была выполнена успешно.

Каталог `FIP-1.0/` является исходным набором данных и не изменяется в ходе расчётов.

## 8. Метаданные расчёта

Файл `meta.json` содержит информацию о расчётном случае:

```json
{
    "tag": "S1-Case-00",
    "openfoam_version": "v2406",
    "run_date": "2026-11-24",
    "source_commit": "9387c42bd9d36cb8300b6cc63e706596ba5ca9b4",
    "case": "00_adiabatic_cube"
}
```

Поле `source_commit` указывает на исходный коммит репозитория, на основе которого выполнялся расчёт Case 00.

## 9. Воспроизводимость

Для повторения расчётов необходимо:

1. Клонировать репозиторий.
2. Настроить окружение OpenFOAM v2406 одним из описанных способов.
3. Создать Python-окружение в используемой среде и установить зависимости из `env/pip-freeze.txt`.
4. Выполнить `./Allrun` для запуска Case 00.
5. Выполнить `cases/01_flux_1d/Allrun` для запуска Case 01.
6. Проверить полученные CSV-файлы, графики и журналы расчётов.

Каждый расчётный случай имеет отдельный сценарий очистки и повторного запуска. Воспроизводимость Case 00 и Case 01 проверяется независимо.