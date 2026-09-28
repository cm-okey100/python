#!/bin/sh
# Запуск игровой карты «Выживание на архипелаге»
# (шаг 11: архипелаг, плот-лодка, костёр и пещеры — отдельные локации с кладом).
#
# Использование:
#     ./run_island_map.sh            # запустить игровой мир
#     ./run_island_map.sh --check    # проверить карту без окна
#
# Зачем нужен этот скрипт: VS Code установлен из snap и подмешивает в
# окружение терминала пути к своим библиотекам (GTK_PATH, GTK_MODULES и др.).
# Из-за них Qt при запуске падает с ошибкой
#     symbol lookup error: /snap/core20/.../libpthread.so.0
# Поэтому лишние snap-переменные здесь отключаются перед запуском Python.

cd "$(dirname "$0")" || exit 1

exec env \
    -u GTK_PATH -u GTK_MODULES -u GTK_EXE_PREFIX -u GTK_IM_MODULE_FILE \
    -u GIO_EXTRA_MODULES -u GIO_MODULE_DIR -u GSETTINGS_SCHEMA_DIR \
    python3 island_survival_map.py "$@"