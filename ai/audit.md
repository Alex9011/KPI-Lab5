# Аудит ЛР5

Перевірив компонентну діаграму бібліотеки та скрипт `ai/check.py`. Знайшов три помилки саме в перевірках, а не в бізнес-логіці. Кожну виправив окремим комітом.

## 1. Зворотний напрямок залежностей

Якщо стрілка залежності була намальована у зворотний бік, парсер міг її пропустити. Через це неправильний зв'язок не потрапляв до помилок. Уточнив розпізнавання стрілок, щоб такі записи не ігнорувалися.

**Коміт:** `a58c2085217a77b5c46b94d014fcd0341e97157b` - Fix detection of reverse dependency arrows.

## 2. Постачальники інтерфейсів і дублікати

Раніше перевірка таблиці D01-D13 не повністю зіставляла залежність з тим, хто надає інтерфейс. Також повторні номери могли загубитися при читанні таблиці. Додав перевірку пари «залежність - постачальник» і виявлення повторів.

**Коміт:** `fd33460a37772b6f79a16023857d15e1270f2c23` - Validate interface providers and duplicate audit dependencies.

## 3. Застарілий SVG

Наявність SVG ще не означає, що він відповідає актуальному `component.puml`. Додав порівняння збереженого SVG зі свіжим рендером за нормалізованою XML-структурою.

**Коміт:** `09ea6f30014e6006994d51724c59f0c65165d742` - Verify SVG structure against fresh render.

Ці коміти змінювали `ai/check.py`. Саму архітектуру в них не переробляв.

## Компоненти та межі

Читач, бібліотекар і каталогізатор працюють через UI. Усередині системи є UI, API, AccessGuard, CatalogService, MemberService, LoanService, Data Access і LibraryDB. Identity Provider винесений за межу системи. В одному backend з однією БД простіше зберегти атомарність видачі.

## Перевірка залежностей

Звірив кожний номер на схемі з тим, хто використовує інтерфейс, і з компонентом, який його надає.

| ID | Хто потребує інтерфейс | Хто надає |
| --- | --- | --- |
| D01 | Reader → IUserUI | UI |
| D02 | Librarian → IUserUI | UI |
| D03 | Cataloger → IUserUI | UI |
| D04 | UI → ILibraryAPI | API |
| D05 | API → IAuthorization | AccessGuard |
| D06 | API → ICatalog | CatalogService |
| D07 | API → IMembers | MemberService |
| D08 | API → ILoans | LoanService |
| D09 | CatalogService → ILibraryData | DataAccess |
| D10 | MemberService → ILibraryData | DataAccess |
| D11 | LoanService → ILibraryData | DataAccess |
| D12 | DataAccess → IStorage | LibraryDB |
| D13 | AccessGuard → IIdentity | IdentityProvider |

## Узгодження з попередніми роботами

**ЛР1.** У LibraryDB залишилися Book, Author, Copy, Member і Loan. Доступність Copy визначається відсутністю відкритої Loan з `returned_at = NULL`, окремого поля доступності немає.

**ЛР2.** Зіставив усі прецеденти з відповідальними сервісами:

| UC | Компонент |
| --- | --- |
| UC-01 | CatalogService - пошук видань |
| UC-02 | CatalogService - доступність примірників |
| UC-03 | MemberService - пошук читача |
| UC-04 | MemberService - реєстрація читача |
| UC-05 | LoanService - видача |
| UC-06 | LoanService - повторна видача |
| UC-07 | LoanService - повернення |
| UC-08 | LoanService - історія |
| UC-09 | CatalogService - додавання видання |
| UC-10 | CatalogService - додавання примірника |

Для UC-05 перевірив, через які модулі проходять функціональні вимоги:

| Вимоги | Відповідальність |
| --- | --- |
| FR-01, FR-15 | AccessGuard - роль та сесія |
| FR-02, FR-10 | LoanService через Data Access - Member |
| FR-03, FR-11 | LoanService через Data Access - Copy |
| FR-04, FR-12 | LoanService - перевірка відкритої Loan |
| FR-05, FR-16 | LoanService - умова `dueAt > borrowedAt` |
| FR-06, FR-07 | LoanService - створення нової Loan і `returned_at = NULL` |
| FR-08 | API та UI - підтвердження |
| FR-09 | LoanService та Data Access - відмова без змін |
| FR-13 | LoanService - нова видача без зміни історії |
| FR-14 | LoanService та Data Access - атомарність |

**ЛР3.** Учасників діаграм послідовності зіставив із компонентами: форма видачі - UI, LoanController - API, AccessGuard і LoanService залишилися окремими, LibraryDB використовується через Data Access.

| Сценарій | Що має підтримувати архітектура |
| --- | --- |
| S-01 | Перша видача та підтвердження |
| S-02 | Нова Loan після повернення |
| S-03 | Відмова, коли Copy зайнятий |
| S-04 | Відмова за неправильного строку |
| S-05 | Відмова, якщо немає Member |
| S-06 | Відмова, якщо немає Copy |
| S-07 | Блокування Copy при одночасних запитах |
| S-08 | Відмова без потрібної ролі |

**ЛР4.** LoanService керує видачею: після блокування Copy визначає borrowedAt, перевіряє строк, перевіряє відкриті Loan і створює запис у транзакції. За помилки відбувається rollback, а підтвердження надсилається лише після успішного commit. Доступність UI може оновити через API та CatalogService.

## Підсумок

Перевірив межу системи, інтерфейси та зв'язки D01-D13, покриття UC, FR і сценаріїв. Додатково перевіряв сам `ai/check.py`, зокрема розпізнавання неправильних стрілок, постачальників інтерфейсів, дублікатів і застарілого SVG. Це перевірка архітектурної моделі, а не тест готової бібліотечної програми.
