# Голосовий ШІ-асистент Vasya

## Демонстрація роботи
[![VIDEO-DEMO](https://img.youtube.com/vi/fq4jAUJmYOQ/maxresdefault.jpg)](https://youtu.be/fq4jAUJmYOQ)

## Встановлення та запуск

1. Встановлення необхідних бібліотек, перелічені у файлі [requirments.txt](./requirments.txt). Для роботи розпізнавання на відеокарті NVIDIA додатково встановити nvidia-cublas-cu12 та nvidia-cudnn-cu12.
2. Створити файл у кореневій папці **.env** за зразком [.env.example](./.env.example). Додати туди свій API-key Google Studio.
3. За замовчуванням у файлі [main.py](./main.py) `WhisperModel("medium", device="cuda", compute_type="float16")` - працює на відеокартах NVIDIA. Задля роботи на інших відеокартах або використання легшої моделі, змінюємо параметри - `stt_model = WhisperModel("small", device="cpu", compute_type="int8")`
4. Код готовий до запуску.

Додатково рекомендується змінити налаштування пристрою введення. Система > Звук > Властивості. Обрати покращення звуку - Voice Clarity, фокусування на голосі - Автоматично/Увімкнено задля кращого розпізнавання голосу.

![Mic_config](./micconfig.png)
