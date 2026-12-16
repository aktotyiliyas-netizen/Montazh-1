# Брекеты — видео для таргета

`out/brekety_target.mp4` — 1080×1920 (9:16), 15 сек, 30 fps, H.264 + AAC. Подходит для Instagram Reels/Stories, TikTok, VK Клипов.

Сцены: 0–3 с — крючок «Стесняетесь улыбаться?»; 3–7 с — анимация: на зубы ставятся брекеты, натягивается дуга, зубы выравниваются (ДО → ПОСЛЕ); 7–11 с — три преимущества; 11–15 с — призыв «Записаться».

Тексты, название клиники и телефон меняются в блоке «НАСТРОЙКИ» в `make_video.py`, затем:

```
python3 make_video.py
```

Шрифт Montserrat, Montserrat Alternates, Rubik и Geologica (лицензия OFL, `fonts/`). Музыка синтезируется скриптом — без авторских прав.

## Цирконий коронка: хук и субтитры

`edit_hook.py` монтирует исходник `.MOV`: переводит HDR в SDR, делает динамичный хук (зумы, зачёркнутая цена 80 000 ₸ → 49 990 ₸, вспышка, тряска, звуковые эффекты), добавляет анимированные субтитры по словам, плашку с ценой и выравнивает громкость голоса.

```
python3 edit_hook.py исходник.MOV            # → out/cirkoniy_hook_subs.mp4
python3 edit_hook.py исходник.MOV preview 3.0 8.5
```

Тексты субтитров и цены лежат в блоке «НАСТРОЙКИ» в `edit_hook.py`.

## Севоран газы — балалар тісін ұйқыда емдеу

`make_sevoran.py` — видео и макеты для таргета на казахском (`kz`) и русском (`ru`):

| Файл | Формат |
|---|---|
| `out/sevoran_kz.mp4`, `out/sevoran_ru.mp4` | 1080×1920 (9:16), 15 сек — Reels / Stories / TikTok |
| `out/sevoran_story_kz.png`, `out/sevoran_story_ru.png` | макет сторис 1080×1920 |
| `out/sevoran_post_kz.png`, `out/sevoran_post_ru.png` | макет поста 1080×1350 (4:5) |
| `out/sevoran_photo_kz.mp4`, `out/sevoran_photo_ru.mp4` | видео целиком на фото ребёнка, 9:16, 15 сек (`python3 make_sevoran.py photo`) |
| `out/sevoran_clinic_kz.mp4`, `out/sevoran_clinic_ru.mp4` | фото-крючок + реальное видео лечения из клиники + CTA, 9:16, ~16,5 сек (`python3 make_sevoran.py clinic`) |
| `out/sevoran_mix_kz.mp4`, `out/sevoran_mix_ru.mp4` | новый текст + кинетическая анимация: фото → мульт → реальное видео лечения → 3 шага → CTA, ~23,5 сек (`python3 make_sevoran.py mix`; только музыка — `python3 make_sevoran.py music`) |
| `out/sevoran_photo_story_*.png`, `out/sevoran_photo_post_*.png` | те же макеты с фото ребёнка |

Сцены: 0–3 с — крючок «Балаңыз тіс емдеуден қорқа ма?» (испуганный зуб); 3–7 с — «Севоран газымен ұйқыда емдейміз» (зуб засыпает, ночь, колпак); 7–11 с — 4 преимущества; 11–15 с — «Кеңеске жазылыңыз» + кнопка. Внизу всё время — обязательная для мед. рекламы строка «Қарсы көрсетілімдері бар. Маман кеңесі қажет.»

Крючок 0–3 с — фото `assets/hook_photo.jpg` с наездом камеры (`HOOK_PHOTO = ""` — вернуть мультяшный вариант).

Тексты, цена (`PRICE`), название, адрес и телефон клиники — в блоке «НАСТРОЙКИ».

```
python3 make_sevoran.py           # всё
python3 make_sevoran.py maket     # только макеты
python3 make_sevoran.py preview kz 1.5 5 9 13
```

### Дополнительные варианты — `make_variants.py`

| Файл | Что это |
|---|---|
| `out/sevoran_mix_{lullaby,lofi,dynamic,dombyra}_kz.mp4` | ролик mix с другой музыкой: колыбельная, lo-fi, динамичная, домбыра + бит |
| `out/sevoran_short_kz.mp4`, `_ru` | короткий 7,5 сек: фото → видео клиники → CTA (для Stories) |
| `out/sevoran_qa_kz.mp4`, `_ru` | «Ата-ана сұрайды — дәрігер жауап береді», 3 вопроса, 22,6 сек |
| `out/sevoran_calm_kz.mp4`, `_ru` | фото спокойной девочки + видео лечения + CTA, 16,9 сек (`make_variants.py calm`) |
| `out/sevoran_slides_kz.mp4`, `_ru` | «сторис-слайды» на фото спокойного ребёнка: 5 слайдов, полоски прогресса, свайп, lo-fi, 14 сек (`make_variants.py slides`) |
| `out/sevoran_calm_post_*.png`, `out/sevoran_calm_story_*.png` | макеты поста 4:5 и сторис с этим фото (`make_variants.py calm_maket`) |
| `out/sevoran_warm_kz.mp4`, `_ru` | тёплая версия в цветах фото (крем, карамель, какао): фото в арке → «Севоран — лёгкий сон» → видео клиники в рамке (тёплая цветокоррекция) → CTA; новая акустическая музыка, 20,7 сек (`make_variants.py warm`) |
| `out/sevoran_smile_kz.mp4`, `_ru` | «страх → улыбка»: стикеры, вспышки, конфетти, цвета фото (голубой, жёлтый, белый), маримба-поп, 21,5 сек (`make_variants.py smile`) |
| `out/sevoran_{smile,warm}_{story,post}_{kz,ru}.png` | макеты сторис 9:16 и поста 4:5 в стилях smile и warm (`make_variants.py makets2`) |
| `out/sevoran_hook{A,B,C,D}_kz.mp4` | ролик mix с 4 разными крючками для A/B-теста |
| `out/sevoran_mix_4x5_*.mp4`, `out/sevoran_mix_1x1_*.mp4` | ролик mix для ленты 4:5 и 1:1 |

```
python3 make_variants.py all        # или: music | short | qa | hooks | formats
```

## Макет с мальчиком — `make_boy.py`

Фото, цвета и композиция — из присланного макета (`assets/boy_template.jpg`), заменены только тексты и иконки преимуществ:
`out/boy_maket_kz.png`, `out/boy_maket_ru.png` (1086×1448). Шрифты: Caveat Bold (рукописный, OFL) + Montserrat.
Старые надписи стёрты: на гладком фоне — построчной заливкой, на нагруднике — OpenCV inpaint (`pip install opencv-python-headless`).

### Макет с мальчиком №2 (`make_boy2.py`)
Шаблон `assets/boy2_template.jpg`: фото, плашки и иконки оригинала, заменены тексты (kz/ru),
добавлена плашка с ASYLBEK DENTAL, адресом и предупреждением.
`python3 make_boy2.py` → `out/boy2_story_{kz,ru}.png` (1080×1920), `out/boy2_post_{kz,ru}.png` (1080×1350).

### Макет «девочка с игрушечным зубом» (`make_girl.py`)
Шаблон `assets/girl_tooth_template.jpg`: фото, стеклянные плашки и иконки оригинала, заменены тексты (kz/ru),
добавлены ASYLBEK DENTAL, адрес, кнопка «Тегін консультацияға жазылыңыз» со стрелкой и предупреждение.
`python3 make_girl.py` → `out/girl_square_*.png` (1080×1080), `out/girl_post_*.png` (1080×1350), `out/girl_story_*.png` (1080×1920).
