# Контрольная работа №3

## Установка
1. Создать виртуальное окружение: `python -m venv venv`
2. Активировать: `source venv/bin/activate` (или `venv\Scripts\activate` на Windows)
3. Установить зависимости: `pip install -r requirements.txt`

## Запуск
Скопируйте `.env.example` в `.env` и настройте переменные при необходимости.
Запустите сервер:
`uvicorn main:app --reload`

