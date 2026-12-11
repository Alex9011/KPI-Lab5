# ЛР5. Архітектура бібліотечної системи

Component Diagram для бібліотеки з ЛР1-ЛР4. UML-нотація PlantUML.

- [Компонентна діаграма](component.puml)
- [SVG](render/component.svg) · [PNG](render/component.png)
- [Специфікація](spec.md)
- [DEFENSE](DEFENSE.md)
- [Аудит](ai/audit.md) · [Запити AI](ai/prompt.md)
- [ADR](adr/0001-component-architecture.md)

## Рендер і перевірка

Офіційний рендер можна відтворити PlantUML 1.2026.10 та Graphviz:

```bash
java -jar plantuml.jar -charset UTF-8 --check-syntax component.puml
java -jar plantuml.jar -charset UTF-8 -tsvg -o render component.puml
java -jar plantuml.jar -charset UTF-8 -tpng -o render component.puml
python ai/check.py --record-render "PlantUML 1.2026.10"
python ai/check.py
```

У робочому комплекті за відсутності PlantUML є локальний рендерер `python ai/render_local.py` (потребує Pillow), який читає component.puml і генерує SVG/PNG з тих самих компонентів та зв'язків. У render/manifest.json записано фактичний рендерер і контрольні суми. GitHub Actions генерує офіційний рендер та перевіряє його.

Розробку моделі звірено з [ЛР1](https://github.com/Alex9011/Lab1_KPI2/blob/7174b53a6251155c336a7539847eaf531be01051/spec.md), [ЛР2](https://github.com/Alex9011/Lab2-KPI2/blob/97745914dc6c10ca61d2aecd0c09ab30a01503fc/spec.md), [ЛР3](https://github.com/Alex9011/KPI2-Lab3/blob/b692d7f9ffcb99e411ebaaf807801031768477cd/spec.md), [ЛР4](https://github.com/Alex9011/KPI2-Lab4/blob/d647fbb6b433023d41ccc7e7776f59400cf1c5ec/spec.md). Пояснення підлягають самостійній перевірці студентом.
